"""Orquestra: descobre (Jina/CKAN) -> baixa -> agrega -> valida -> publica.

Uso:
    python run.py                    # anos padrão, lê a página online
    python run.py --anos 2026 2027
    python run.py --snapshot data/raw/_pagina_jina.txt   # usa o snapshot, sem rede para a lista
    python run.py --forcar-download  # baixa tudo de novo
    python run.py --dry-run          # baixa brutos se preciso e valida; não grava
                                     # data/processed nem o manifest
    python run.py --aceitar-variacao # publica mesmo com variação > 10% (republicação legítima)
"""
import argparse
import json
import logging
import re
import sys
import time
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

from services import carga, fonte

BASE = Path(__file__).parent
RAW, PROC = BASE / "data" / "raw", BASE / "data" / "processed"
ANOS_PADRAO = [2026]  # 2025 não existe na fonte; 2022/2023 fora do escopo
SNAPSHOT_PADRAO = RAW / "_pagina_jina.txt"

LIMITE_SEM_VALOR = 0.05      # abort se > 5% das linhas únicas sem valor (KPI 11, vermelho)
LIMITE_VARIACAO_N = 0.10     # abort se linhas válidas variam > 10% sobre a carga anterior
LIMITE_FORMATO = 0.01        # abort se > 1% dos valores fogem do formato esperado do tipo
FORMATO_VALOR = {"ativos": re.compile(r"^\d+,\d{2}$"), "inativos": re.compile(r"^\d+\.\d{4}$")}


def _valor_indep(v) -> Decimal | None:
    """Converte ValorBruto com regra própria: vírgula => BR; senão ponto decimal."""
    s = str(v).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    return d if d.is_finite() and d > 0 else None


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anos", type=int, nargs="+", default=ANOS_PADRAO)
    p.add_argument("--snapshot", type=Path, default=None,
                   help="lê a lista de links deste arquivo em vez da página online")
    p.add_argument("--forcar-download", action="store_true")
    p.add_argument("--dry-run", action="store_true",
                   help="não grava data/processed nem o manifest")
    p.add_argument("--aceitar-variacao", action="store_true",
                   help="variação de linhas válidas > 10%% vira aviso em vez de bloqueio")
    args = p.parse_args(argv)
    if args.snapshot and not args.snapshot.exists():
        p.error(f"snapshot não encontrado: {args.snapshot}")
    return args


def _descobrir(snapshot: Path | None) -> dict:
    """Lista os arquivos: página online (ou snapshot pedido) + CKAN, unidos."""
    try:
        rec = fonte.listar_recursos(snapshot)
    except Exception as e:  # sem rede/Jina fora: tenta o snapshot antigo, avisando a idade
        if snapshot is None and SNAPSHOT_PADRAO.exists():
            idade = (time.time() - SNAPSHOT_PADRAO.stat().st_mtime) / 86400
            logging.warning("Leitura online falhou (%s); usando snapshot de %.0f dias atrás", e, idade)
            rec = fonte.listar_recursos(SNAPSHOT_PADRAO)
        else:
            raise
    return rec


def _controle_privacidade(aggs: dict, minimo: int = carga.MIN_N_CARGO) -> list[str]:
    """Reprova se algum valor de grupo pequeno puder ser lido ou deduzido."""
    falhas = []
    for nome in ("agg_orgao", "agg_regime"):
        d = aggs[nome]
        if (d["n_servidores"] < minimo).where(d["soma"].notna(), False).any():
            falhas.append(f"{nome}: grupo com n<{minimo} com soma visível")
        oculto = d["soma"].isna()
        for (mes, tipo), g in d[oculto].groupby(["mes", "tipo"]):
            if len(g) < 2 or g["n_servidores"].sum() < minimo:
                falhas.append(f"{nome} {mes:%Y-%m} {tipo}: conjunto oculto recuperável "
                              f"pela diferença com o total ({len(g)} grupo(s), "
                              f"{int(g['n_servidores'].sum())} pessoas)")
    return falhas


def _controle_qualidade(arquivos: list[Path], aggs: dict, qual: pd.DataFrame,
                        aceitar_variacao: bool = False) -> list[str]:
    """Devolve a lista de falhas do controle (vazia = aprovado)."""
    falhas = []
    soma_raw, n_raw = Decimal(0), 0
    for a in arquivos:
        _, tipo = carga.extrair_mes_tipo(a.name)
        with open(a, encoding="utf-8-sig") as f:
            linhas = json.load(f)
        unicas = {json.dumps(r, sort_keys=True) for r in linhas}
        fora_formato = 0
        for u in unicas:
            bruto = json.loads(u).get("ValorBruto")
            if not FORMATO_VALOR[tipo].match(str(bruto).strip()):
                fora_formato += 1
            v = _valor_indep(bruto)
            if v is not None:
                soma_raw += v
                n_raw += 1
        # Formato por arquivo: um arquivo pequeno não se dilui no total.
        if unicas and fora_formato / len(unicas) > LIMITE_FORMATO:
            falhas.append(f"{a.name}: {fora_formato}/{len(unicas)} valores fora do formato esperado")
    agg = aggs["agg_mes_tipo"]
    soma_agg, n_agg = float(agg["soma"].sum()), int(agg["n_servidores"].sum())
    n_qual = int(qual["linhas_validas"].sum())
    logging.info("Controle: soma raw=%.2f agg=%.2f | n raw=%d agg=%d qual=%d",
                 soma_raw, soma_agg, n_raw, n_agg, n_qual)
    if abs(float(soma_raw) - soma_agg) >= 1.0:
        falhas.append(f"soma bruta {soma_raw} != agregada {soma_agg:.2f}")
    if not n_raw == n_agg == n_qual:
        falhas.append(f"contagens divergem: raw={n_raw} agg={n_agg} qual={n_qual}")

    # Linhas sem valor: acima do limite o arquivo está corrompido ou mudou de formato.
    unicas_tot = qual["linhas_lidas"] - qual["duplicadas"]
    taxa = (qual["sem_valor"] / unicas_tot).max()
    if taxa > LIMITE_SEM_VALOR:
        falhas.append(f"sem_valor chegou a {taxa:.1%} (limite {LIMITE_SEM_VALOR:.0%})")

    # Cruzamento entre agregados: n de órgão/regime/faixa deve fechar com mes_tipo.
    ref = agg.set_index(["mes", "tipo"])["n_servidores"]
    for nome, col in (("agg_orgao", "n_servidores"), ("agg_regime", "n_servidores"), ("agg_faixa", "n")):
        soma_n = aggs[nome].groupby(["mes", "tipo"])[col].sum()
        if not soma_n.reindex(ref.index).eq(ref).all():
            falhas.append(f"{nome}: n não fecha com agg_mes_tipo")

    # Variação das linhas válidas sobre a carga anterior (mesmo arquivo).
    anterior = PROC / "qualidade.csv"
    if anterior.exists():
        antes = pd.read_csv(anterior).set_index("arquivo")["linhas_validas"]
        agora = qual.set_index("arquivo")["linhas_validas"]
        comum = antes.index.intersection(agora.index)
        var = ((agora[comum] - antes[comum]).abs() / antes[comum]).dropna()
        for arq, v in var[var > LIMITE_VARIACAO_N].items():
            msg = f"{arq}: linhas válidas variaram {v:.1%} sobre a carga anterior"
            if aceitar_variacao:
                logging.warning("%s (aceito por --aceitar-variacao)", msg)
            else:
                falhas.append(msg + " (use --aceitar-variacao se for republicação legítima)")
    return falhas + _controle_privacidade(aggs)


def main(argv: list[str] | None = None) -> int:
    args = _argumentos(argv)
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s run=" + uuid.uuid4().hex[:8]
                        + " %(name)s: %(message)s")
    anos = set(args.anos)
    rec = _descobrir(args.snapshot)
    meta, opcionais = None, set()
    try:
        conf = fonte.conferir_com_ckan(rec)
        opcionais = set(conf["ckan"]) - set(rec)
        rec = {**conf["ckan"], **rec}  # união: arquivo novo só no CKAN também é baixado
        meta = conf["meta"]
    except (OSError, KeyError, ValueError) as e:  # conferência é opcional (rede, JSON)
        logging.warning("Conferência CKAN falhou: %s", e)
    arquivos = fonte.baixar_anos(rec, anos, RAW, forcar=args.forcar_download, meta=meta,
                                 opcionais=opcionais)
    if not arquivos:
        logging.error("Nenhum arquivo para os anos %s; confira a página ou o snapshot", sorted(anos))
        return 2
    # Não grava ainda: só publica em data/processed/ se o controle passar.
    aggs, qual = carga.processar(arquivos, PROC, gravar=False)

    falhas = _controle_qualidade(arquivos, aggs, qual, args.aceitar_variacao)
    if falhas:
        for f in falhas:
            logging.error("Controle falhou: %s", f)
        logging.error("%s NÃO foi atualizado", PROC)
        return 1
    if args.dry_run:
        logging.info("Controle ok; --dry-run: nada gravado")
        return 0
    carga.gravar_saida(aggs, qual, PROC)
    fonte.atualizar_manifest(RAW, meta, arquivos)  # só após carga aprovada e publicada
    logging.info("Controle ok; %s atualizado", PROC)
    return 0


if __name__ == "__main__":
    sys.exit(main())
