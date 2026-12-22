"""Testes dos indicadores contra um cálculo independente direto do CSV cru.

Rodar: .venv\\Scripts\\python.exe tests/test_indicadores.py   (ou pytest, se instalado)
O cálculo independente só usa anos >= 2003 (formato numérico '.' milhar e ',' decimal).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from services import arrecadacao as svc  # noqa: E402
from services import indicadores as ind  # noqa: E402

MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
         "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


def _cru() -> pd.DataFrame:
    """Total por (ano, mês, UF) lido direto do CSV, sem usar services."""
    r = pd.read_csv(svc.CAMINHO_CSV, sep=";", encoding="latin-1", dtype=str)
    r = r[r.iloc[:, 0].astype(int) >= 2003]
    num = r.iloc[:, 3:].apply(lambda c: pd.to_numeric(
        c.str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce"))
    out = pd.DataFrame({"Ano": r.iloc[:, 0].astype(int),
                        "Mes": r.iloc[:, 1].str.lower().map(MESES),
                        "UF": r.iloc[:, 2].str.strip().str.upper(),
                        "Valor": num.sum(axis=1)})
    return out


def _dados() -> pd.DataFrame:
    d = svc.ler_csv()
    return d[d["Ano"] >= 2003]


def test_ytd_e_yoy():
    cru, d = _cru(), _dados()
    ano, mes = d["Ano"].max(), int(d.loc[d["Ano"] == d["Ano"].max(), "Mes"].max())
    esp_a = cru[(cru.Ano == ano) & (cru.Mes <= mes)].Valor.sum()
    esp_b = cru[(cru.Ano == ano - 1) & (cru.Mes <= mes)].Valor.sum()
    assert np.isclose(ind.ytd(d, ano, mes), esp_a)
    assert np.isclose(ind.ytd(d, ano - 1, mes), esp_b)
    k = ind.kpis(d, pd.Timestamp(ano, mes, 1), pd.Timestamp(ano - 1, 1, 1), pd.Timestamp(ano, mes, 1))
    assert np.isclose(k["ytd_var"], (esp_a / esp_b - 1) * 100)
    mes_a = cru[(cru.Ano == ano) & (cru.Mes == mes)].Valor.sum()
    mes_b = cru[(cru.Ano == ano - 1) & (cru.Mes == mes)].Valor.sum()
    assert np.isclose(k["atual"], mes_a)
    assert np.isclose(k["yoy"], (mes_a / mes_b - 1) * 100)


def test_yoy_uf_e_participacao_hhi():
    cru, d = _cru(), _dados()
    ano, mes = d["Ano"].max(), int(d.loc[d["Ano"] == d["Ano"].max(), "Mes"].max())
    ini, fim = pd.Timestamp(ano, 1, 1), pd.Timestamp(ano, mes, 1)
    comp = ind.comparativo_grupos(d, "UF", ini, fim).set_index("UF")
    a = cru[(cru.Ano == ano) & (cru.Mes <= mes)].groupby("UF").Valor.sum()
    b = cru[(cru.Ano == ano - 1) & (cru.Mes <= mes)].groupby("UF").Valor.sum()
    assert np.isclose(comp.loc["SP", "Variação (%)"], (a["SP"] / b["SP"] - 1) * 100)
    assert np.isclose(comp.loc["SP", "Participação (%)"], a["SP"] / a.sum() * 100)
    assert np.isclose(comp["Contribuição (p.p.)"].sum(), (a.sum() / b.sum() - 1) * 100)
    sh = a / a.sum() * 100
    conc = ind.concentracao(d[d["data"].between(ini, fim)], "UF", 5)
    assert np.isclose(conc["hhi"], (sh ** 2).sum())
    assert np.isclose(conc["top_n"], sh.nlargest(5).sum())
    assert hasattr(ind, "hhi") and np.isclose(ind.hhi([50, 50]), 5000)


def test_projecao_e_casos_borda():
    d = _dados()
    assert np.isnan(ind.ytd(d, 1990, 6))
    assert ind.variacao(10, 0) is None and ind.variacao(None, 5) is None
    assert np.isclose(ind.variacao(110, 100), 10)
    p = ind.projecao_ano(d, 2026, 10)
    assert p["baixo"] <= p["projecao"] <= p["alto"] and len(p["anos"]) == 3
    assert ind.projecao_ano(d, 2025, 12)["projecao"] == ind.ytd(d, 2025, 12)  # ano fechado
    assert ind.anomalias(d.iloc[0:0]).empty and ind.serie_mensal(d.iloc[0:0]).empty


def test_pareto_e_cascata():
    d = _dados()
    par = ind.pareto(d[d["Ano"] == 2025])
    assert par["Acumulado"].max() <= 100.0001 and par["Classe"].iloc[0] == "A"
    ini, fim = pd.Timestamp(2025, 1, 1), pd.Timestamp(2025, 6, 1)
    comp = ind.comparativo_grupos(d, "Familia", ini, fim)
    c = ind.cascata(comp, "Familia", top=3)
    assert np.isclose(c.iloc[-1]["Fim"], comp["Atual"].sum())  # cascata fecha no total atual


def test_atipicos_df_2025():
    d = _dados()
    a = ind.uf_ano_atipicos(d)
    assert list(zip(a["UF"], a["Ano"])) == [("DF", 2025)]
    assert "SP" not in set(a["UF"])
    assert a.loc[0, "Múltiplo"] > 3
    assert np.isclose(a.loc[0, "Valor"], d[(d.UF == "DF") & (d.Ano == 2025)].Valor.sum())


def test_insight_ressalva_atipico():
    d = _dados()
    ref = d["data"].max()
    txt = " ".join(ind.gerar_insights(d, ref, atipicas=["DF"]))
    assert "DF" + ind.RESSALVA_ATIPICO in txt
    sem = " ".join(ind.gerar_insights(d, ref))
    assert ind.RESSALVA_ATIPICO not in sem


if __name__ == "__main__":
    for nome, fn in list(globals().items()):
        if nome.startswith("test_"):
            fn()
            print("ok", nome)
