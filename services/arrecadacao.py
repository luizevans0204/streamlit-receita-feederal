"""Acesso aos dados de arrecadação federal por UF (Receita Federal)."""
from __future__ import annotations

import os
import tempfile
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

# Horário de Brasília (UTC-3). O Brasil não adota horário de verão desde 2019.
BRASILIA = timezone(timedelta(hours=-3), "BRT")

URL_FONTE ="https://www.gov.br/receitafederal/dados/arrecadacao-estado.csv"
CAMINHO_CSV = Path(__file__).resolve().parent.parent / "data" / "arrecadacao-estado.csv"

MESES = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}
NOMES_MES = {v: k.capitalize() if k != "marco" else "Março" for k, v in MESES.items()}

FAMILIAS = [
    "Imposto de Renda", "IPI", "Importação/Exportação", "Previdência",
    "PIS/COFINS", "CSLL", "CIDE", "Outros",
]


def _sem_acento(txt: str) -> str:
    return unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower().strip()


def familia_do_tributo(nome: str) -> str:
    n = _sem_acento(nome)
    if n.startswith(("irpf", "irpj", "irrf")):
        return "Imposto de Renda"
    if n.startswith("ipi"):
        return "IPI"
    if n.startswith(("imposto sobre importacao", "imposto sobre exportacao")):
        return "Importação/Exportação"
    if n.startswith(("receita previdenciaria", "contribuicao plano seg", "cpsss")):
        return "Previdência"
    if n.startswith(("cofins", "contribuicao para o pis")):
        return "PIS/COFINS"
    if n.startswith("csll"):
        return "CSLL"
    if n.startswith("cide"):
        return "CIDE"
    return "Outros"


def baixar(url: str = URL_FONTE, destino: Path | None = None, timeout: int = 120) -> Path:
    """Baixa o CSV (bytes crus) e troca o arquivo local de forma atômica."""
    destino = Path(destino or CAMINHO_CSV)
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Falha ao baixar os dados de {url}: {exc}") from exc
    conteudo = resp.content
    if not conteudo.startswith(b"Ano;") or conteudo.count(b"\n") < 10:
        raise RuntimeError("O arquivo baixado não tem o formato esperado de CSV da Receita Federal.")
    fd, tmp = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
        os.replace(tmp, destino)
    except OSError as exc:
        Path(tmp).unlink(missing_ok=True)
        raise RuntimeError(f"Não foi possível gravar {destino}: {exc}") from exc
    return destino


def data_modificacao(caminho: Path | None = None) -> datetime | None:
    caminho = Path(caminho or CAMINHO_CSV)
    return datetime.fromtimestamp(caminho.stat().st_mtime, tz=BRASILIA) if caminho.exists() else None


def _converter_valor(valor: str, ano: int) -> float | None:
    """Converte textos numéricos de formatos mistos para float.

    - '.' é sempre separador de milhar (ex.: 2023 -> '1.753.289.168' ou '226.708.856,85').
    - ',' é decimal, exceto em 2001-2002, quando valores inteiros usam ',' como
      milhar ('1,685,847,471' ou '124,107': cauda de 3 dígitos ou várias vírgulas).
    """
    if valor is None or pd.isna(valor):
        return None
    v = str(valor).strip()
    if not v:
        return None
    v = v.replace(".", "")
    if "," in v:
        partes = v.split(",")
        if ano <= 2002 and (len(partes) > 2 or len(partes[-1]) == 3):
            v = v.replace(",", "")
        else:
            v = v.replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def ler_csv(caminho: Path | None = None) -> pd.DataFrame:
    """Lê e trata o CSV em formato longo (sem cache)."""
    caminho = Path(caminho or CAMINHO_CSV)
    bruto = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str)
    bruto.columns = ["Ano", "Mes", "UF"] + [c.strip() for c in bruto.columns[3:]]
    longo = bruto.melt(id_vars=["Ano", "Mes", "UF"], var_name="Tributo", value_name="Bruto")
    longo = longo.dropna(subset=["Bruto"])
    longo["Ano"] = longo["Ano"].astype(int)
    longo["Mes"] = longo["Mes"].map(lambda m: MESES[_sem_acento(m)]).astype(int)
    longo["UF"] = longo["UF"].str.strip().str.upper()
    longo["Valor"] = [_converter_valor(v, a) for v, a in zip(longo["Bruto"], longo["Ano"])]
    longo = longo.dropna(subset=["Valor"]).drop(columns="Bruto")
    longo["data"] = pd.to_datetime(dict(year=longo["Ano"], month=longo["Mes"], day=1))
    longo["Familia"] = longo["Tributo"].map(familia_do_tributo)
    return longo[["Ano", "Mes", "data", "UF", "Tributo", "Familia", "Valor"]].reset_index(drop=True)


@st.cache_data(ttl="24h", show_spinner="Carregando dados de arrecadação...")
def carregar(mtime: float | None = None) -> pd.DataFrame:
    """Dados em formato longo. `mtime` invalida o cache quando o arquivo muda."""
    return ler_csv()
