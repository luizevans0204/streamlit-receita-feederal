"""Controle de qualidade do run.py: valida em memória, sem rede e sem gravar."""
import json
from decimal import Decimal

import pytest

import run
from services import carga


def _arquivo(tmp_path, linhas, nome="servidores-ativos-2026-07.json"):
    p = tmp_path / nome
    p.write_text(json.dumps(linhas), encoding="utf-8")
    return p


def _linhas(n, valor="1000,00"):
    return [{"Nome": f"P{i}", "CPF": str(i), "Cargo": "A", "OrgaoExercicio": "O",
             "RegimeTrabalho": "R", "ValorBruto": valor} for i in range(n)]


def _controle(tmp_path, linhas):
    arq = _arquivo(tmp_path, linhas)
    aggs, qual = carga.processar([arq], tmp_path / "out", gravar=False)
    return run._controle_qualidade([arq], aggs, qual)


def test_controle_aprova_dados_validos(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "PROC", tmp_path / "vazio")
    assert _controle(tmp_path, _linhas(50)) == []


def test_controle_reprova_valores_sem_formato(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "PROC", tmp_path / "vazio")
    falhas = _controle(tmp_path, _linhas(50, valor="R$ 1000,00"))
    assert any("sem_valor" in f or "formato" in f for f in falhas)


def test_valor_indep():
    assert run._valor_indep("10324,74") == Decimal("10324.74")
    assert run._valor_indep("1.234,50") == Decimal("1234.50")
    assert run._valor_indep("5270.2500") == Decimal("5270.2500")
    assert run._valor_indep("0,00") is None
    assert run._valor_indep("abc") is None
    assert run._valor_indep(None) is None


def test_main_sem_arquivos_sai_com_2(monkeypatch):
    monkeypatch.setattr(run.fonte, "listar_recursos", lambda s=None: {})
    monkeypatch.setattr(run.fonte, "conferir_com_ckan",
                        lambda r: {"ckan": {}, "meta": None, "so_jina": [], "so_ckan": []})
    monkeypatch.setattr(run.fonte, "baixar_anos", lambda *a, **k: [])
    assert run.main(["--dry-run"]) == 2


def test_controle_privacidade_reprova_oculto_recuperavel():
    import pandas as pd
    d = pd.DataFrame({"mes": [pd.Timestamp("2026-07-01")] * 2, "tipo": ["ativos"] * 2,
                      "orgao": ["A", "B"], "n_servidores": [50, 3],
                      "soma": [5e4, float("nan")], "media": [1e3, float("nan")],
                      "mediana": [1e3, float("nan")]})
    falhas = run._controle_privacidade({"agg_orgao": d, "agg_regime": d.rename(columns={"orgao": "regime"})})
    assert any("recuperável" in f for f in falhas)


def test_controle_privacidade_reprova_pequeno_visivel():
    import pandas as pd
    d = pd.DataFrame({"mes": [pd.Timestamp("2026-07-01")], "tipo": ["ativos"], "orgao": ["A"],
                      "n_servidores": [3], "soma": [9e3], "media": [3e3], "mediana": [3e3]})
    assert any("soma visível" in f for f in run._controle_privacidade({"agg_orgao": d, "agg_regime": d}))


def test_variacao_bloqueia_e_flag_aceita(tmp_path, monkeypatch):
    import pandas as pd
    proc = tmp_path / "proc"; proc.mkdir()
    monkeypatch.setattr(run, "PROC", proc)
    arq = _arquivo(tmp_path, _linhas(50))
    aggs, qual = carga.processar([arq], tmp_path / "o", gravar=False)
    qual.assign(linhas_validas=100).to_csv(proc / "qualidade.csv", index=False)  # carga anterior com 100
    assert any("variaram" in f for f in run._controle_qualidade([arq], aggs, qual))
    assert not any("variaram" in f for f in run._controle_qualidade([arq], aggs, qual, True))


def test_formato_por_arquivo(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "PROC", tmp_path / "vazio")
    grande = _arquivo(tmp_path, _linhas(500))
    pequeno = _arquivo(tmp_path, _linhas(20, valor="5.270"), "servidores-ativos-2026-08.json")
    aggs, qual = carga.processar([grande, pequeno], tmp_path / "o", gravar=False)
    falhas = run._controle_qualidade([grande, pequeno], aggs, qual)
    assert any("2026-08" in f and "formato" in f for f in falhas)


def test_snapshot_inexistente_da_erro(tmp_path):
    with pytest.raises(SystemExit):
        run._argumentos(["--snapshot", str(tmp_path / "nao_existe.txt")])


def test_descobrir_usa_snapshot_se_online_falha(tmp_path, monkeypatch):
    snap = tmp_path / "snap.txt"
    snap.write_text("https://x/download/servidores-ativos-2026-07.json", encoding="utf-8")
    monkeypatch.setattr(run, "SNAPSHOT_PADRAO", snap)
    monkeypatch.setattr(run.fonte, "ler_pagina_via_jina_http",
                        lambda *a: (_ for _ in ()).throw(OSError("sem rede")))
    assert list(run._descobrir(None)) == ["servidores-ativos-2026-07.json"]


def test_manifest_republicacao_e_opcional_404(tmp_path, monkeypatch):
    from services import fonte
    chamadas = []
    def falso_baixar(url, destino, forcar=False):
        chamadas.append((destino.name, forcar))
        if "so-ckan" in url:
            raise RuntimeError("404")
        destino.write_text("[]", encoding="utf-8")
        return True
    monkeypatch.setattr(fonte, "baixar", falso_baixar)
    rec = {"servidores-ativos-2026-07.json": {"url": "u1", "ano": 2026},
           "servidores-ativos-2026-08.json": {"url": "so-ckan", "ano": 2026}}
    meta = {"servidores-ativos-2026-07.json": {"size": 1, "last_modified": "a"}}
    # 404 em arquivo só do CKAN: aviso, não aborta
    arqs = fonte.baixar_anos(rec, {2026}, tmp_path, meta=meta,
                             opcionais={"servidores-ativos-2026-08.json"})
    assert [a.name for a in arqs] == ["servidores-ativos-2026-07.json"]
    assert not (tmp_path / fonte.MANIFEST).exists()  # baixar_anos não grava manifest
    fonte.atualizar_manifest(tmp_path, meta, arqs)
    # republicado: metadado mudou -> força download
    chamadas.clear()
    meta2 = {"servidores-ativos-2026-07.json": {"size": 2, "last_modified": "b"}}
    fonte.baixar_anos({k: v for k, v in rec.items() if "07" in k}, {2026}, tmp_path, meta=meta2)
    assert chamadas == [("servidores-ativos-2026-07.json", True)]
    # 404 em arquivo obrigatório: aborta
    with pytest.raises(RuntimeError):
        fonte.baixar_anos(rec, {2026}, tmp_path, meta=meta)
