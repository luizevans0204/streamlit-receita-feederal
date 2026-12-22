"""AppTest do dashboard: filtros padrão, filtro vazio e UF única."""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from streamlit.testing.v1 import AppTest  # noqa: E402


def _app() -> AppTest:
    return AppTest.from_file(str(RAIZ / "dashboard.py"), default_timeout=120).run()


def test_padrao():
    at = _app()
    assert not at.exception, at.exception
    assert len(at.tabs) == 9 and len(at.metric) >= 8


def test_filtro_vazio():
    at = _app()
    at.multiselect[0].set_value([]).run()
    assert not at.exception, at.exception
    assert any("Nenhum dado" in i.value for i in at.info)


def test_uf_unica():
    at = _app()
    at.multiselect[0].set_value(["SP"]).run()
    assert not at.exception, at.exception
    assert len(at.metric) >= 8


def _avisos(at) -> list[str]:
    return [w.value for w in at.warning if "Dado atípico" in w.value]


def test_aviso_padrao_e_toggle():
    at = _app()
    assert not at.exception, at.exception
    assert _avisos(at) and "DF" in _avisos(at)[0] and "Causa não confirmada" in _avisos(at)[0]
    at.toggle[0].set_value(True).run()
    assert not at.exception, at.exception
    assert _avisos(at) and "EXCLUÍDAS" in _avisos(at)[0]


def test_aviso_filtro_df_e_sem_df():
    at = _app()
    at.multiselect[0].set_value(["DF"]).run()
    assert not at.exception, at.exception
    assert _avisos(at)
    at.multiselect[0].set_value(["SP", "RJ"]).run()
    assert not at.exception, at.exception
    assert not _avisos(at)


if __name__ == "__main__":
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        for n, f in list(globals().items()):
            if n.startswith("test_"):
                f()
                print("ok", n)
    print("avisos:", [str(x.message)[:150] for x in w if "eprecat" in str(x.message) or "use_container" in str(x.message)])
