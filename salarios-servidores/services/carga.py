"""Leitura dos JSON brutos e geração de agregados SEM dados individuais.

Regras de privacidade: Nome e CPF são descartados na leitura (colunas nunca
chegam ao DataFrame) e só agregados saem para data/processed/.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import pandas as pd

from services.indicadores import normalizar_orgao, normalizar_regime

log = logging.getLogger("carga")

# Colunas que realmente usamos; todo o resto (Nome, CPF) é ignorado.
COLUNAS_USADAS = ["Cargo", "OrgaoExercicio", "RegimeTrabalho", "ValorBruto"]
COLUNAS_PII = ["Nome", "CPF"]
MIN_N_CARGO = 10  # k-anonimato simples: cargos com <10 pessoas não saem

# Faixas em R$: (limite inferior inclusivo, rótulo). Ordem importa.
LIMITES_FAIXA = [0, 3000, 5000, 8000, 12000, 20000, float("inf")]
ROTULOS_FAIXA = ["até 3k", "3-5k", "5-8k", "8-12k", "12-20k", "20k+"]

_RE_ARQ = re.compile(r"servidores-(ativos|inativos)-(\d{4})-(\d{2})\.json$")


def extrair_mes_tipo(nome_arquivo: str) -> tuple[pd.Timestamp, str]:
    """Deriva (primeiro dia do mês, tipo) do nome do arquivo."""
    m = _RE_ARQ.search(nome_arquivo)
    if not m:
        raise ValueError(f"Nome de arquivo inesperado: {nome_arquivo}")
    return pd.Timestamp(int(m.group(2)), int(m.group(3)), 1), m.group(1)


def converter_valor(serie: pd.Series) -> pd.Series:
    """Converte ValorBruto em float; inválido vira NaN.

    A fonte mistura dois formatos (descoberto na inspeção):
      - ativos:   '10324,74'   (vírgula decimal)
      - inativos: '5270.2500'  (ponto decimal, 4 casas)
    Regra por valor: se tem vírgula, é formato BR (ponto = milhar, removido);
    senão o ponto é decimal e fica como está.
    """
    s = serie.astype("string").str.strip()
    br = s.str.contains(",", regex=False).fillna(False)
    s = s.where(~br, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce").astype("float64")


def ler_arquivo(caminho: Path) -> tuple[pd.DataFrame, dict]:
    """Lê um JSON bruto e devolve (df sem PII, métricas de qualidade).

    - Nome/CPF são usados SÓ para detectar duplicatas exatas e depois descartados.
    - Duplicata = linha idêntica em TODOS os campos incluindo Nome+CPF mascarado;
      só assim é seguro (homônimos com mesmo cargo/valor não são confundidos).
    - Valor nulo, zero ou negativo é tratado como "sem valor" e excluído.
    """
    mes, tipo = extrair_mes_tipo(caminho.name)
    with open(caminho, encoding="utf-8-sig") as f:
        bruto = pd.DataFrame(json.load(f))
    # Schema drift: falha cedo se faltar coluna necessária.
    faltando = [c for c in COLUNAS_USADAS if c not in bruto.columns]
    if faltando:
        raise ValueError(f"{caminho.name}: colunas ausentes {faltando}")

    lidas = len(bruto)
    pii = [c for c in COLUNAS_PII if c in bruto.columns]
    duplicadas = int(bruto.duplicated().sum())  # compara todas as colunas
    bruto = bruto.drop_duplicates()
    df = bruto[COLUNAS_USADAS].copy()  # PII sai do DataFrame aqui
    del bruto

    df["valor"] = converter_valor(df.pop("ValorBruto"))
    sem_valor = int((~(df["valor"] > 0)).sum())  # NaN, zero ou negativo
    df = df[df["valor"] > 0].copy()
    for c in ["Cargo", "OrgaoExercicio", "RegimeTrabalho"]:
        df[c] = df[c].astype("string").str.strip().fillna("(não informado)")
    df = df.rename(columns={"Cargo": "cargo", "OrgaoExercicio": "orgao",
                            "RegimeTrabalho": "regime"})
    # Normaliza ANTES de agrupar: grafias diferentes do mesmo órgão viram um
    # grupo só, e a máscara de n<10 vale para o órgão real (não por grafia).
    df["orgao"] = df["orgao"].map(normalizar_orgao).astype("string")
    df["regime"] = df["regime"].map(normalizar_regime).astype("string")
    df["mes"] = mes
    df["tipo"] = tipo

    qual = {"arquivo": caminho.name, "mes": mes.strftime("%Y-%m"), "tipo": tipo,
            "linhas_lidas": lidas, "duplicadas": duplicadas,
            "sem_valor": sem_valor, "linhas_validas": len(df),
            "soma_valida": round(float(df["valor"].sum()), 2),
            "pii_presente_na_fonte": bool(pii)}
    log.info("%s: lidas=%d dup=%d sem_valor=%d validas=%d",
             caminho.name, lidas, duplicadas, sem_valor, len(df))
    return df, qual


def grupos_ocultos(d: pd.DataFrame, minimo: int = MIN_N_CARGO) -> pd.Series:
    """Máscara booleana dos grupos a ocultar, por (mes, tipo).

    1. Primária: todo grupo com n < minimo.
    2. Complementar: o total do mês é publicado (agg_mes_tipo), então
       total - soma dos visíveis = soma dos ocultos. Se os ocultos forem um só
       grupo ou somarem menos de `minimo` pessoas, essa diferença revela pouca
       gente; oculta-se também o menor grupo visível, até o conjunto oculto ter
       ao menos 2 grupos e `minimo` pessoas (ou não sobrar visível).
    """
    oculto = d["n_servidores"] < minimo
    for _, idx in d.groupby(["mes", "tipo"]).groups.items():
        o = oculto.loc[idx]
        n = d.loc[idx, "n_servidores"]
        while o.any() and (o.sum() < 2 or n[o].sum() < minimo) and not o.all():
            menor = n[~o].idxmin()
            o.loc[menor] = True
        oculto.loc[idx] = o
    return oculto


def suprimir(d: pd.DataFrame, minimo: int = MIN_N_CARGO) -> pd.DataFrame:
    """Aplica `grupos_ocultos`: soma, média e mediana viram NaN; o n fica."""
    o = grupos_ocultos(d, minimo)
    return d.assign(**{c: d[c].mask(o) for c in ("soma", "media", "mediana")})


def _estat(g) -> pd.DataFrame:
    # g é um SeriesGroupBy: agg recebe nomes de função, não tuplas
    return g.agg(n_servidores="size", soma="sum", media="mean", mediana="median")


def gerar_agregados(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Gera os cinco agregados (a-e). Nenhum contém dado individual."""
    ch = ["mes", "tipo"]
    out: dict[str, pd.DataFrame] = {}

    g = df.groupby(ch)["valor"]
    a = _estat(g)
    a["p10"] = g.quantile(0.10)
    a["p90"] = g.quantile(0.90)
    out["agg_mes_tipo"] = a.reset_index()

    for chave, nome in [("orgao", "agg_orgao"), ("regime", "agg_regime")]:
        out[nome] = _estat(df.groupby(ch + [chave])["valor"]).reset_index()

    faixa = pd.cut(df["valor"], bins=LIMITES_FAIXA, labels=ROTULOS_FAIXA,
                   right=False)
    d = (df.assign(faixa=faixa).groupby(ch + ["faixa"], observed=False)
         .size().rename("n").reset_index())
    out["agg_faixa"] = d

    e = df.groupby(ch + ["cargo"])["valor"].agg(
        n="size", media="mean", mediana="median").reset_index()
    out["agg_cargo"] = e[e["n"] >= MIN_N_CARGO]  # evita identificar pessoas

    # Privacidade: grupos com n < MIN_N_CARGO não publicam soma, média nem
    # mediana, e a supressão complementar impede recuperar o oculto por diferença.
    for nome in ("agg_orgao", "agg_regime"):
        out[nome] = suprimir(out[nome])

    for k, v in out.items():
        num = v.select_dtypes("float").columns
        out[k] = v.assign(**{c: v[c].round(2) for c in num})
    return out


def gravar_saida(aggs: dict, qual: pd.DataFrame, pasta_saida: Path) -> None:
    """Grava os CSVs (sobrescrevendo = idempotente)."""
    pasta_saida.mkdir(parents=True, exist_ok=True)
    for nome, d in aggs.items():
        d.to_csv(pasta_saida / f"{nome}.csv", index=False, encoding="utf-8")
    qual.to_csv(pasta_saida / "qualidade.csv", index=False, encoding="utf-8")


def processar(arquivos: list[Path], pasta_saida: Path,
              gravar: bool = True) -> tuple[dict, pd.DataFrame]:
    """Lê todos os arquivos e gera agregados; grava os CSVs só se gravar=True.

    Com gravar=False o chamador valida e depois chama gravar_saida.
    """
    dfs, quals = [], []
    for a in sorted(arquivos):
        df, q = ler_arquivo(a)
        dfs.append(df)
        quals.append(q)
    todos = pd.concat(dfs, ignore_index=True)
    aggs = gerar_agregados(todos)
    qual = pd.DataFrame(quals)
    if gravar:
        gravar_saida(aggs, qual, pasta_saida)
    return aggs, qual
