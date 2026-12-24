"""Testes das funções puras de services/indicadores.py."""
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from services import indicadores as ind  # noqa: E402


# --- normalização -----------------------------------------------------------
@pytest.mark.parametrize("entrada,esperado", [
    ("222-SECRETARIA DE X", "222 - SECRETARIA DE X"),
    ("1208 - ORGAO CLT", "1208 - ORGAO CLT"),
    ("  1001-POLICIA   CIVIL ", "1001 - POLICIA CIVIL"),
    ("(não informado)", "Não informado"),
    (None, "Não informado"),
    ("COHAB -CIA", "COHAB -CIA"),  # sem código numérico: não mexe
])
def test_normalizar_orgao(entrada, esperado):
    assert ind.normalizar_orgao(entrada) == esperado


def test_normalizar_regime():
    assert ind.normalizar_regime("(não informado)") == "Não informado"
    assert ind.normalizar_regime(" CLT ") == "CLT"


def test_rotulo_orgao_remove_codigo_e_trunca():
    assert ind.rotulo_orgao("1001 - POLICIA CIVIL") == "POLICIA CIVIL"
    assert len(ind.rotulo_orgao("1 - " + "A" * 100, 20)) == 20


# --- formatação ---------------------------------------------------------------
def test_formatar_brl():
    assert ind.formatar_brl(1234.5) == "R$ 1.234,50"
    assert ind.formatar_brl(0.01) == "R$ 0,01"
    assert ind.formatar_brl(None) == "n/d"
    assert ind.formatar_brl(float("nan")) == "n/d"


def test_formatar_brl_compacto():
    assert ind.formatar_brl_compacto(1_054_513_283) == "R$ 1,05 bi"
    assert ind.formatar_brl_compacto(12_340_000) == "R$ 12,3 mi"
    assert ind.formatar_brl_compacto(950_000) == "R$ 950.000"
    assert ind.formatar_brl_compacto(-2_000_000) == "-R$ 2,0 mi"


def test_formatar_inteiro_pct_mes():
    assert ind.formatar_inteiro(118977) == "118.977"
    assert ind.formatar_pct(12.34) == "12,3%"
    assert ind.formatar_pct(0.4, 2, sinal=True) == "+0,40%"
    assert ind.formatar_pct(None) == "n/d"
    assert ind.formatar_mes(pd.Timestamp(2026, 7, 1)) == "jul/2026"


def test_escapar_md():
    assert ind.escapar_md("R$ 1") == r"R\$ 1"


# --- cálculos ------------------------------------------------------------------
def test_variacao_pct():
    assert ind.variacao_pct(110, 100) == pytest.approx(10)
    assert ind.variacao_pct(90, 100) == pytest.approx(-10)
    assert ind.variacao_pct(5, 0) is None
    assert ind.variacao_pct(None, 5) is None


def test_razao_p90_p10():
    assert ind.razao_p90_p10(18790.01, 1842.38) == pytest.approx(10.2, abs=0.01)
    assert ind.razao_p90_p10(100, 0) is None
    assert ind.razao_p90_p10(None, 10) is None


def test_meses_contiguos():
    assert ind.meses_contiguos("2026-07-01", "2026-08-01")
    assert ind.meses_contiguos("2026-12-01", "2027-01-01")
    assert not ind.meses_contiguos("2023-06-01", "2026-07-01")
    assert not ind.meses_contiguos("2026-07-01", "2026-09-01")


def test_variacao_mes_a_mes_respeita_contiguidade():
    s = pd.Series([100.0, 110.0, 121.0],
                  index=pd.to_datetime(["2026-07-01", "2026-08-01", "2026-10-01"]))
    v = ind.variacao_mes_a_mes(s)
    assert math.isnan(v.iloc[0])
    assert v.iloc[1] == pytest.approx(10)
    assert math.isnan(v.iloc[2])  # ago -> out não é contíguo


def test_classificar_limiar():
    assert ind.classificar_limiar(2, (3, 6)) == "ok"
    assert ind.classificar_limiar(-4, (3, 6)) == "atenção"
    assert ind.classificar_limiar(7, (3, 6)) == "revisar"
    assert ind.classificar_limiar(None, (3, 6)) == "n/d"


def test_pct_sem_valor_e_classificacao():
    assert ind.pct_sem_valor(1000, 100, 9) == pytest.approx(1.0)
    assert ind.classificar_sem_valor(0.5) == "ok"
    assert ind.classificar_sem_valor(3) == "atenção"
    assert ind.classificar_sem_valor(6) == "base incompleta"


def test_nota_media_mediana():
    assert ind.nota_media_mediana(8875, 6537) is not None
    assert ind.nota_media_mediana(100, 99) is None


def test_mascarar_n_minimo():
    df = pd.DataFrame({"n_servidores": [5, 50], "media": [1.0, 2.0], "mediana": [1.0, 2.0]})
    r = ind.mascarar_n_minimo(df)
    assert math.isnan(r.loc[0, "media"]) and r.loc[1, "media"] == 2.0


def test_agregar_grupos_recalcula_media_e_anula_mediana():
    df = pd.DataFrame({"k": ["a", "a", "b"], "n_servidores": [10, 30, 5],
                       "soma": [100.0, 600.0, 50.0], "mediana": [9.0, 20.0, 10.0]})
    r = ind.agregar_grupos(df, ["k"]).set_index("k")
    assert r.loc["a", "media"] == pytest.approx(700 / 40)  # não é média de médias
    assert math.isnan(r.loc["a", "mediana"])
    assert r.loc["b", "mediana"] == 10.0


def test_top_n_com_outros():
    df = pd.DataFrame({"o": list("abcd"), "n_servidores": [1, 1, 1, 1],
                       "soma": [40.0, 30.0, 20.0, 10.0]})
    r = ind.top_n_com_outros(df, "o", "soma", 2)
    assert list(r["o"]) == ["a", "b", "Outros"]
    assert r.loc[2, "soma"] == 30.0


def test_agrupar_pequenos():
    df = pd.DataFrame({"r": ["A", "B", "C"], "n_servidores": [100, 4, 3], "soma": [1.0, 2.0, 3.0]})
    r = ind.agrupar_pequenos(df, "r")
    assert "Outros (ocultos)" in list(r["r"])
    assert r.loc[r["r"] == "Outros (ocultos)", "n_servidores"].iloc[0] == 7


def test_limite_superior_mediana():
    fx = pd.DataFrame({"faixa": list(ind.FAIXAS), "n": [20, 20, 30, 10, 10, 10]})
    faixa, teto, pct = ind.limite_superior_mediana(fx)
    assert (faixa, teto) == ("5-8k", 8000)
    assert pct == pytest.approx(70)


def test_posicao_na_faixa():
    assert ind.posicao_na_faixa(1500) == pytest.approx(0.0)  # meio da primeira faixa = centro da barra 0
    assert ind.posicao_na_faixa(6500) == pytest.approx(2 - 0.5 + 1500 / 3000)
    assert ind.posicao_na_faixa(50000) == 5.0


# --- escopo --------------------------------------------------------------------
def _dados_minimos():
    mt = pd.DataFrame({"mes": pd.to_datetime(["2026-07-01", "2026-08-01"]), "tipo": ["ativos"] * 2,
                       "n_servidores": [10, 20], "soma": [100.0, 300.0], "media": [10.0, 15.0],
                       "mediana": [9.0, 14.0], "p10": [1.0, 1.0], "p90": [20.0, 20.0]})
    org = pd.DataFrame({"mes": pd.to_datetime(["2026-07-01"] * 2), "tipo": ["ativos"] * 2,
                        "orgao": ["1 - A", "2 - B"], "n_servidores": [4, 6],
                        "soma": [40.0, 60.0], "media": [10.0, 10.0], "mediana": [9.0, 8.0]})
    return {"mes_tipo": mt, "orgao": org, "regime": org.rename(columns={"orgao": "regime"})}


def test_serie_escopo_total_e_orgao_e_vazio():
    d = _dados_minimos()
    s, _ = ind.serie_escopo(d, ind.Filtros("ativos", pd.Timestamp(2026, 7, 1)))
    assert s.loc[pd.Timestamp(2026, 8, 1), "soma"] == 300.0
    s, _ = ind.serie_escopo(d, ind.Filtros("ativos", pd.Timestamp(2026, 7, 1), orgaos=["1 - A"]))
    assert s.iloc[0]["n_servidores"] == 4 and s.iloc[0]["mediana"] == 9.0
    s, _ = ind.serie_escopo(d, ind.Filtros("inativos", pd.Timestamp(2026, 7, 1), orgaos=["1 - A"]))
    assert s.empty


def test_preparar_agregados_une_nomes_de_orgao():
    org = pd.DataFrame({"mes": ["2026-07-01"] * 2, "tipo": ["ativos", "inativos"],
                        "orgao": ["222-SEC X", "222 - SEC X"], "n_servidores": [3, 4],
                        "soma": [30.0, 40.0], "media": [10.0, 10.0], "mediana": [9.0, 9.0]})
    vazio = pd.DataFrame({"mes": ["2026-07-01"], "tipo": ["ativos"], "regime": ["(não informado)"],
                          "n_servidores": [1], "soma": [1.0], "media": [1.0], "mediana": [1.0],
                          "faixa": ["3-5k"], "n": [1], "cargo": ["X"]})
    r = ind.preparar_agregados({"mes_tipo": vazio, "orgao": org, "regime": vazio,
                                "faixa": vazio, "cargo": vazio, "qualidade": vazio})
    assert set(r["orgao"]["orgao"]) == {"222 - SEC X"}
    assert r["regime"]["regime"].iloc[0] == "Não informado"


# --- títulos -------------------------------------------------------------------
def test_titulos_trazem_valores():
    t = ind.titulo_kpis(118978, 1_054_513_283, pd.Timestamp(2026, 10, 1), "ativos")
    assert "118.978" in t and "R$ 1,05 bi" in t and "out/2026" in t
    assert "remuneração bruta" in t
    assert "n/d" not in ind.titulo_evolucao(pd.Timestamp(2026, 7, 1), pd.Timestamp(2026, 10, 1),
                                            100.0, 110.0, True)
    assert "não calculada" in ind.titulo_evolucao(pd.Timestamp(2026, 7, 1),
                                                  pd.Timestamp(2026, 10, 1), 1, 2, False)


def test_mascarar_n_minimo_oculta_soma():
    df = pd.DataFrame({"n_servidores": [5, 50], "soma": [10.0, 20.0],
                       "media": [1.0, 2.0], "mediana": [1.0, 2.0]})
    r = ind.mascarar_n_minimo(df)
    assert math.isnan(r.loc[0, "soma"]) and r.loc[1, "soma"] == 20.0


def test_agregar_grupos_soma_oculta_se_componente_oculto():
    df = pd.DataFrame({"k": ["a", "a"], "n_servidores": [30, 5],
                       "soma": [600.0, float("nan")], "mediana": [20.0, float("nan")]})
    r = ind.agregar_grupos(df, ["k"]).set_index("k")
    assert math.isnan(r.loc["a", "soma"])  # nada de total parcial enganoso


def test_titulo_faixas_mediana_em_20k():
    assert "Mais da metade" in ind.titulo_faixas(100.0, None, 30000)
    assert "recebem menos de R$ 5.000" in ind.titulo_faixas(52.0, 5000, 9000)


def test_titulo_kpis_massa_oculta():
    t = ind.titulo_kpis(1, float("nan"), pd.Timestamp("2026-07-01"), "inativos")
    assert "massa oculta" in t


def test_contagem_top_inclui_selecionado_fora_do_top():
    from components.secoes import _contagem_top
    d = pd.DataFrame({"orgao": list("abcdef"), "n_servidores": [60, 50, 40, 30, 20, 10]})
    r = _contagem_top(d, "orgao", ["e"], 2, lambda v: v)
    assert list(r["rotulo"]) == ["a", "b", "5º e", "Outros (3)"]
    assert r["n"].sum() == 210 and r["pct"].sum() == pytest.approx(100)
    assert list(r["destaque"]) == [False, False, True, False]
    assert _contagem_top(d, "orgao", [], 2, lambda v: v)["destaque"].iloc[0]  # sem filtro: maior
