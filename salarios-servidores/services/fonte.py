"""Descoberta e download dos arquivos JSON de remuneração (Dados Abertos SC).

Fluxo:
  1. A página do dataset é lida pela Jina (ferramenta MCP `read_url` com
     withAllLinks=true, ou o endpoint público r.jina.ai como alternativa).
  2. Extraímos os links `.../download/servidores-(ativos|inativos)-YYYY-MM.json`.
  3. A API CKAN serve só como conferência cruzada.
  4. Baixamos apenas os anos pedidos para data/raw/ (idempotente).
"""
from __future__ import annotations

import json
import logging
import random
import re
import time
from pathlib import Path

import requests

log = logging.getLogger("fonte")

URL_PAGINA = "https://www.dados.sc.gov.br/dataset/remuneracao-servidores"
URL_CKAN = ("https://www.dados.sc.gov.br/api/3/action/package_show"
            "?id=remuneracao-servidores")
URL_JINA_HTTP = "https://r.jina.ai/"

# Captura URL completa + tipo + ano + mês a partir do nome do arquivo.
_RE_LINK = re.compile(
    r"https?://[^\s\"'<>)\]]*?/download/"
    r"servidores-(ativos|inativos)-(\d{4})-(\d{2})\.json"
)

TIMEOUT = 60          # segundos por requisição (evita travar para sempre)
TENTATIVAS = 4        # total de tentativas por arquivo
HEADERS = {"User-Agent": "salarios-servidores/1.0"}


def extrair_recursos(texto: str) -> dict[str, dict]:
    """Extrai recursos do texto devolvido pela Jina.

    Retorna {nome_arquivo: {url, tipo, ano, mes}}. Deduplica por nome de
    arquivo, pois a página repete o mesmo link em várias seções.
    """
    recursos: dict[str, dict] = {}
    for m in _RE_LINK.finditer(texto):
        url = m.group(0)
        nome = url.rsplit("/", 1)[-1]
        recursos[nome] = {"url": url, "tipo": m.group(1),
                          "ano": int(m.group(2)), "mes": int(m.group(3))}
    return recursos


def ler_pagina_via_jina_http(url: str = URL_PAGINA) -> str:
    """Alternativa sem MCP: lê a página pelo endpoint público da Jina."""
    r = requests.get(URL_JINA_HTTP + url, headers={**HEADERS, "X-With-Links-Summary": "true"},
                     timeout=TIMEOUT)
    r.raise_for_status()
    return r.text


def listar_recursos(snapshot: Path | None = None) -> dict[str, dict]:
    """Lista recursos. Usa o snapshot só se for pedido (e existir); senão lê online."""
    if snapshot and snapshot.exists():
        log.info("Lendo lista de links do snapshot Jina: %s", snapshot)
        texto = snapshot.read_text(encoding="utf-8", errors="replace")
    else:
        log.info("Lendo página via Jina HTTP")
        texto = ler_pagina_via_jina_http()
    recursos = extrair_recursos(texto)
    if not recursos:
        raise RuntimeError("Nenhum link .json encontrado na página (layout mudou?)")
    return recursos


def conferir_com_ckan(recursos: dict[str, dict]) -> dict:
    """Confere cruzando com a API CKAN; só avisa, não aborta."""
    r = requests.get(URL_CKAN, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    ckan = extrair_recursos(
        "\n".join(x.get("url", "") for x in r.json()["result"]["resources"])
    )
    so_jina = sorted(set(recursos) - set(ckan))
    so_ckan = sorted(set(ckan) - set(recursos))
    if so_jina or so_ckan:
        log.warning("Divergência Jina x CKAN. só Jina=%s só CKAN=%s", so_jina, so_ckan)
    else:
        log.info("Jina e CKAN concordam: %d arquivos JSON", len(recursos))
    # metadados por arquivo, para detectar republicação (mesmo nome, conteúdo novo)
    meta = {}
    for x in r.json()["result"]["resources"]:
        nome = str(x.get("url", "")).rsplit("/", 1)[-1]
        if nome in ckan:
            meta[nome] = {"size": x.get("size"), "last_modified": x.get("last_modified")}
    return {"so_jina": so_jina, "so_ckan": so_ckan, "ckan": ckan, "meta": meta}


def baixar(url: str, destino: Path, forcar: bool = False) -> bool:
    """Baixa um arquivo. Idempotente: pula se já existe e não está vazio (salvo forcar).

    Grava em arquivo .part e renomeia no fim, para nunca deixar um arquivo
    pela metade com o nome final. Retorna True se baixou, False se pulou.
    """
    if not forcar and destino.exists() and destino.stat().st_size > 0:
        log.info("Já existe, pulando: %s", destino.name)
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".part")
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True) as r:
                r.raise_for_status()  # 4xx (exceto 429) é tratado como permanente no except
                with open(tmp, "wb") as f:
                    for bloco in r.iter_content(1 << 20):
                        f.write(bloco)
            if tmp.stat().st_size == 0:
                raise IOError("arquivo baixado vazio")
            tmp.replace(destino)
            log.info("Baixado %s (%d bytes)", destino.name, destino.stat().st_size)
            return True
        except requests.HTTPError as e:
            if e.response is not None and 400 <= e.response.status_code < 500 \
                    and e.response.status_code != 429:
                raise  # erro permanente
            erro = e
        except (requests.RequestException, IOError) as e:
            erro = e
        if tentativa == TENTATIVAS:
            raise RuntimeError(f"Falha ao baixar {url}: {erro}") from erro
        # backoff exponencial com jitter
        espera = 2 ** tentativa + random.random()
        log.warning("Tentativa %d falhou (%s); nova em %.1fs", tentativa, erro, espera)
        time.sleep(espera)
    return False


def _ler_manifest(caminho: Path) -> dict:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


MANIFEST = "_manifest.json"


def baixar_anos(recursos: dict[str, dict], anos: set[int], pasta_raw: Path,
                forcar: bool = False, meta: dict | None = None,
                opcionais: set[str] | None = None) -> list[Path]:
    """Baixa todos os recursos dos anos pedidos; devolve os caminhos locais.

    `meta` ({nome: {size, last_modified}}, vindo do CKAN) é comparado com o
    _manifest.json da última carga APROVADA: se mudou, o arquivo foi
    republicado e é baixado de novo. Sem entrada no manifest (primeira vez) não
    se baixa de novo. Esta função só LÊ o manifest; quem grava é
    `atualizar_manifest`, chamado depois que o controle de qualidade passa.

    `opcionais`: arquivos vindos só do CKAN; falha ao baixá-los é aviso, não erro.
    """
    pasta_raw.mkdir(parents=True, exist_ok=True)
    manifest = _ler_manifest(pasta_raw / MANIFEST)
    opcionais = opcionais or set()
    caminhos = []
    for nome, info in sorted(recursos.items()):
        if info["ano"] not in anos:
            continue
        destino = pasta_raw / nome
        atual = (meta or {}).get(nome)
        anterior = manifest.get(nome)
        republicado = bool(atual and anterior and atual != anterior)
        if republicado:
            log.warning("Republicado no portal, baixando de novo: %s", nome)
        try:
            baixar(info["url"], destino, forcar=forcar or republicado)
        except (requests.RequestException, RuntimeError) as e:
            if nome not in opcionais:
                raise
            log.warning("Arquivo listado só no CKAN falhou, ignorado: %s (%s)", nome, e)
            continue
        caminhos.append(destino)
    return caminhos


def atualizar_manifest(pasta_raw: Path, meta: dict | None, arquivos: list[Path]) -> None:
    """Registra os metadados CKAN dos arquivos usados numa carga aprovada."""
    if not meta:
        return
    caminho = pasta_raw / MANIFEST
    manifest = _ler_manifest(caminho)
    for a in arquivos:
        if a.name in meta:
            manifest[a.name] = meta[a.name]
    caminho.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
