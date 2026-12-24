"""Testes de services.carga com fixture mínima."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from services import carga  # noqa: E402

LINHAS = [
    {"Nome": "ANA", "CPF": "***.111.111-**", "Cargo": "A", "OrgaoExercicio": "X",
     "RegimeTrabalho": "R", "ValorBruto": "10324,74"},
    {"Nome": "BIA", "CPF": "***.222.222-**", "Cargo": "A", "OrgaoExercicio": "X",
     "RegimeTrabalho": "R", "ValorBruto": "0,00"},
    {"Nome": "CAI", "CPF": "***.333.333-**", "Cargo": "B", "OrgaoExercicio": "Y",
     "RegimeTrabalho": "R", "ValorBruto": None},
    {"Nome": "DAN", "CPF": "***.444.444-**", "Cargo": "B", "OrgaoExercicio": "Y",
     "RegimeTrabalho": "R", "ValorBruto": "2000,00"},
]


@pytest.fixture
def arquivo(tmp_path):
    p = tmp_path / "servidores-ativos-2026-07.json"
    # linha duplicada exata no fim para testar deduplicação
    p.write_text(json.dumps(LINHAS + [LINHAS[3]]), encoding="utf-8")
    return p


def test_converte_valor():
    s = carga.converter_valor(pd.Series(["10324,74", "1.234,56", "x", None]))
    assert s.iloc[0] == 10324.74 and s.iloc[1] == 1234.56
    assert s.iloc[2:].isna().all()
    # formato dos inativos: ponto decimal
    assert carga.converter_valor(pd.Series(["5270.2500"])).iloc[0] == 5270.25


def test_mes_tipo_do_nome():
    assert carga.extrair_mes_tipo("servidores-inativos-2026-07.json") == (
        pd.Timestamp(2026, 7, 1), "inativos")


def test_descarta_pii_e_conta(arquivo):
    df, q = carga.ler_arquivo(arquivo)
    assert "Nome" not in df.columns and "CPF" not in df.columns
    assert q["linhas_lidas"] == 5 and q["duplicadas"] == 1
    assert q["sem_valor"] == 2 and q["linhas_validas"] == 2
    assert sorted(df["valor"]) == [2000.0, 10324.74]
    assert (df["tipo"] == "ativos").all()


def test_agregados_sem_pii_e_idempotentes(arquivo, tmp_path):
    a1, _ = carga.processar([arquivo], tmp_path / "o")
    a2, _ = carga.processar([arquivo], tmp_path / "o")
    pd.testing.assert_frame_equal(a1["agg_mes_tipo"], a2["agg_mes_tipo"])
    assert a1["agg_cargo"].empty  # n<10 não é publicado
    for d in a1.values():
        assert not {"Nome", "CPF"} & set(d.columns)


def _df_grupos(grupos):
    """grupos: {nome: n}; cada pessoa recebe um valor distinto."""
    import pandas as pd
    linhas = [{"cargo": "A", "orgao": g, "regime": g, "valor": 1000.0 + 37 * i + k}
              for k, (g, n) in enumerate(grupos.items()) for i in range(n)]
    return pd.DataFrame(linhas).assign(mes=pd.Timestamp("2026-07-01"), tipo="ativos")


def test_supressao_primaria_e_complementar():
    """Grupo único com n<10: o menor visível também é oculto (total - visíveis)."""
    aggs = carga.gerar_agregados(_df_grupos({"1 - GRANDE": 50, "2 - MEDIO": 15, "3 - SOZINHO": 1}))
    for nome, chave in (("agg_orgao", "orgao"), ("agg_regime", "regime")):
        d = aggs[nome].set_index(chave)
        assert d.loc["3 - SOZINHO", ["soma", "media", "mediana"]].isna().all()
        assert d.loc["2 - MEDIO", ["soma", "media", "mediana"]].isna().all()  # complementar
        assert d.loc["1 - GRANDE", ["soma", "media", "mediana"]].notna().all()
        assert d["n_servidores"].notna().all()  # n sempre publicado


def test_supressao_sem_complementar_quando_ja_seguro():
    """Dois pequenos somando 10+: nada além deles é oculto."""
    aggs = carga.gerar_agregados(_df_grupos({"1 - A": 50, "2 - B": 15, "3 - C": 6, "4 - D": 5}))
    d = aggs["agg_orgao"].set_index("orgao")
    assert d["soma"].isna().sum() == 2 and d.loc["2 - B", "soma"] == d.loc["2 - B", "soma"]


def test_total_menos_visiveis_nao_revela_pessoa():
    import pandas as pd
    aggs = carga.gerar_agregados(_df_grupos({"1 - GRANDE": 20, "2 - X": 12, "3 - SOZINHO": 1}))
    d = aggs["agg_orgao"]
    oculto = d[d["soma"].isna()]
    assert len(oculto) >= 2 and oculto["n_servidores"].sum() >= 10


def test_normaliza_orgao_antes_de_agrupar(tmp_path):
    """'1208 - X' e '1208-X' viram um órgão só já na carga."""
    import json
    linhas = ([{"Nome": "a", "CPF": str(i), "Cargo": "C", "OrgaoExercicio": "1208 - X",
                "RegimeTrabalho": "R", "ValorBruto": "1000,00"} for i in range(20)]
              + [{"Nome": "b", "CPF": str(i), "Cargo": "C", "OrgaoExercicio": "1208-X",
                  "RegimeTrabalho": "R", "ValorBruto": "2000,00"} for i in range(3)])
    arq = tmp_path / "servidores-ativos-2026-07.json"
    arq.write_text(json.dumps(linhas), encoding="utf-8")
    aggs, _ = carga.processar([arq], tmp_path, gravar=False)
    d = aggs["agg_orgao"]
    assert list(d["orgao"]) == ["1208 - X"] and d["n_servidores"].iloc[0] == 23
