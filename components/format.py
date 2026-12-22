"""Formatação pt-BR."""
from __future__ import annotations

import pandas as pd

ESCALAS = [(1e12, "tri"), (1e9, "bi"), (1e6, "mi"), (1e3, "mil")]
MESES_ABREV = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESES_NOME = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
              "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]


def numero_br(valor: float, casas: int = 2) -> str:
    s = f"{valor:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_brl(valor: float) -> str:
    """R$ 1.234,56"""
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {numero_br(abs(valor))}"


def fmt_abrev(valor: float) -> str:
    """R$ 2,61 tri / R$ 12,30 bi / R$ 4,50 mi / R$ 3,20 mil"""
    sinal = "-" if valor < 0 else ""
    v = abs(valor)
    for limite, nome in ESCALAS:
        if v >= limite:
            return f"{sinal}R$ {numero_br(v / limite)} {nome}"
    return f"{sinal}R$ {numero_br(v)}"


def escala_para(maximo: float) -> tuple[float, str]:
    """Divisor e rótulo de unidade adequados para o maior valor de um gráfico."""
    for limite, nome in ESCALAS:
        if abs(maximo) >= limite:
            return limite, nome
    return 1.0, ""


def fmt_data(d: pd.Timestamp) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def fmt_periodo(d: pd.Timestamp) -> str:
    d = pd.Timestamp(d)
    return f"{MESES_NOME[d.month - 1]}/{d.year}"


def fmt_pct(v: float) -> str:
    return f"{numero_br(v, 1)}%"


def fmt_delta(v: float | None) -> str | None:
    """+3,2% / -1,0% para st.metric (None quando não há base de comparação)."""
    if v is None or pd.isna(v):
        return None
    return ("+" if v >= 0 else "") + fmt_pct(v)


def fmt_pp(v: float) -> str:
    """+1,2 p.p."""
    return ("+" if v >= 0 else "") + numero_br(v, 1) + " p.p."


def fmt_inteiro(v: float) -> str:
    return numero_br(v, 0)
