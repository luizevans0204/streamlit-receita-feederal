"""Dashboard: remuneração bruta dos servidores de Santa Catarina.

Roteiro do arquivo (leia de cima para baixo):
  1. Configuração da página (layout largo).
  2. Carga dos dados: lê SOMENTE data/processed/ (agregados sem Nome/CPF), com cache.
  3. Barra lateral com os filtros (tipo, mês, órgão, regime).
  4. Escopo dos filtros e tratamento do caso "sem dados".
  5. Seções na ordem da narrativa (aviso > KPIs > órgãos > faixas > cargos >
     regime > ativos x inativos > evolução > tabela > rodapé).

Como rodar (dentro de salarios-servidores):
    python -m streamlit run dashboard_sc.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# Garante que "services" e "components" sejam importáveis qualquer que seja o
# diretório de onde o app foi iniciado.
RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from components import secoes  # noqa: E402
from services import indicadores as ind  # noqa: E402

# 1. Configuração da página: precisa ser o primeiro comando Streamlit.
st.set_page_config(page_title="Remuneração dos servidores de SC", layout="wide")

# Cores de texto: o Streamlit pinta legendas (st.caption), rótulos de métricas e
# tooltips de cinza claro por padrão, o que cansa a leitura. Este CSS escurece
# esses textos para o mesmo tom usado nos gráficos (#1F2933), mantendo uma
# hierarquia leve: texto de apoio um pouco mais claro (#3E4C59) que o principal.
st.markdown(
    """
    <style>
    /* Texto principal do app */
    .stApp, .stMarkdown, .stMarkdown p, .stMarkdown li { color: #1F2933; }
    /* Legendas e notas (st.caption): antes cinza claro, agora cinza-azulado escuro */
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #3E4C59 !important; opacity: 1 !important; }
    /* Rótulo e valor dos cards de KPI */
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p { color: #3E4C59 !important; font-weight: 600; }
    [data-testid="stMetricValue"] { color: #102A43 !important; }
    /* Títulos e subtítulos */
    h1, h2, h3, h4 { color: #102A43 !important; }
    /* Rótulos dos filtros na barra lateral */
    [data-testid="stSidebar"] label, [data-testid="stSidebar"] p { color: #1F2933 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

PASTA_DADOS = RAIZ / "data" / "processed"  # única pasta lida; data/raw nunca é aberta
ARQUIVOS = {"mes_tipo": "agg_mes_tipo", "orgao": "agg_orgao", "regime": "agg_regime",
            "faixa": "agg_faixa", "cargo": "agg_cargo", "qualidade": "qualidade"}

COLUNAS_OBRIGATORIAS = {
    "mes_tipo": {"mes", "tipo", "n_servidores", "soma", "media", "mediana", "p10", "p90"},
    "orgao": {"mes", "tipo", "orgao", "n_servidores", "soma", "media", "mediana"},
    "regime": {"mes", "tipo", "regime", "n_servidores", "soma", "media", "mediana"},
    "faixa": {"mes", "tipo", "faixa", "n"},
    "cargo": {"mes", "tipo", "cargo", "n", "media", "mediana"},
    "qualidade": {"mes", "tipo", "linhas_lidas", "duplicadas", "sem_valor"},
}


# 2. Carga dos dados ---------------------------------------------------------
@st.cache_data(ttl="1h", max_entries=2, show_spinner="Carregando agregados...")
def carregar_dados(pasta: str, versao: float) -> dict[str, pd.DataFrame]:
    """Lê os CSVs agregados e aplica as normalizações.

    `versao` (data de modificação dos arquivos) entra na chave do cache: se o
    pipeline regenerar os CSVs, o cache é invalidado sozinho. O ttl de 1 hora é
    um limite de segurança adicional.
    """
    bruto = {chave: pd.read_csv(Path(pasta) / f"{nome}.csv", encoding="utf-8")
             for chave, nome in ARQUIVOS.items()}
    for chave, df in bruto.items():  # esquema explícito: coluna ausente vira erro claro
        faltam = COLUNAS_OBRIGATORIAS[chave] - set(df.columns)
        if faltam:
            raise ValueError(f"{ARQUIVOS[chave]}.csv sem as colunas {sorted(faltam)}")
    return ind.preparar_agregados(bruto)


def _versao_dados() -> tuple[float, str]:
    """Maior data de modificação dos CSVs (para o cache) e sua forma legível dd/mm/aaaa."""
    ts = max(p.stat().st_mtime for p in PASTA_DADOS.glob("*.csv"))
    return ts, datetime.fromtimestamp(ts).strftime("%d/%m/%Y")


st.title("Remuneração bruta dos servidores de Santa Catarina")
st.caption("Quanto o Estado gasta com a remuneração bruta dos servidores e onde esse valor se concentra.")

try:
    versao, data_carga = _versao_dados()
    dados = carregar_dados(str(PASTA_DADOS), versao)
except (FileNotFoundError, ValueError) as erro:
    st.error(f"Não foi possível carregar os agregados em data/processed: {erro}")
    st.stop()
secoes.aviso_lacuna(dados)  # faixa âmbar fixa, antes de qualquer outra coisa

# 3. Barra lateral: filtros --------------------------------------------------
with st.sidebar:
    st.header("Filtros")
    # Só oferece tipos que existem nos agregados (evita página quebrada sem meses).
    tipos = [t for t in ("ativos", "inativos") if t in set(dados["mes_tipo"]["tipo"])]
    if not tipos:
        st.error("Os agregados não têm ativos nem inativos.")
        st.stop()
    tipo = st.radio("Tipo de servidor", tipos, index=0,
                    format_func=str.capitalize, key="tipo",
                    help="Ativos e inativos nunca são somados. Padrão: ativos.")
    meses = sorted(dados["mes_tipo"].loc[dados["mes_tipo"]["tipo"] == tipo, "mes"].unique())
    # key por tipo: ao trocar ativos/inativos o mês volta ao mais recente do tipo.
    mes = st.selectbox("Mês de referência", meses, index=len(meses) - 1,
                       format_func=ind.formatar_mes, key=f"mes_{tipo}",
                       help="Vale para KPIs, órgãos, faixas, cargos, regime e tabela. "
                            "A evolução mensal sempre mostra todos os meses do tipo.")
    # As opções usam a união de ativos e inativos: assim um filtro pode não ter
    # dados no tipo escolhido, e o painel avisa em vez de falhar.
    opcoes_orgao = sorted(dados["orgao"]["orgao"].unique())
    opcoes_regime = sorted(dados["regime"]["regime"].unique())
    orgaos = st.multiselect("Órgão (vazio = todos)", opcoes_orgao, key="orgaos",
                            help="Afeta KPIs, evolução mensal e tabela. Não afeta os demais gráficos.")
    # Só aparece com órgão selecionado: ranking com destaque (padrão) ou oculto.
    mostrar_ranking = True
    if orgaos:
        mostrar_ranking = st.toggle("Mostrar ranking de todos os órgãos", value=True,
                                    key="mostrar_ranking",
                                    help="Ligado: o ranking mostra todos os órgãos com o "
                                         "selecionado em destaque. Desligado: o ranking some.")
    regimes = st.multiselect("Regime de trabalho (vazio = todos)", opcoes_regime, key="regimes",
                             help="Afeta KPIs e evolução mensal. Não afeta os demais gráficos. "
                                  "Não é possível cruzar com órgão.")
    st.caption(ind.escapar_md("Cada gráfico informa quais filtros o afetam."))

filtros = ind.Filtros(tipo=tipo, mes=pd.Timestamp(mes), orgaos=orgaos, regimes=regimes)

# 4. Escopo e caso sem dados -------------------------------------------------
serie, escopo = ind.serie_escopo(dados, filtros)
sem_dados = serie.empty or filtros.mes not in serie.index
if sem_dados:
    # Só KPIs e evolução dependem dos filtros de órgão/regime: as demais seções
    # continuam visíveis em vez de a página inteira parar.
    st.warning(f"Sem dados para esta combinação de filtros ({escopo}) em "
               f"{ind.formatar_mes(filtros.mes)} ({tipo}). Ajuste os filtros na barra lateral.")
elif orgaos and regimes:
    st.info("Órgão e regime não podem ser cruzados nos agregados: os KPIs e a evolução "
            "usam apenas o filtro de órgão.")

# 5. Seções na ordem da narrativa --------------------------------------------
if not sem_dados:
    secoes.secao_kpis(serie, escopo, filtros, dados["qualidade"])
    st.divider()
secoes.secao_orgaos(dados, filtros, mostrar_ranking)
st.divider()
secoes.secao_faixas(dados, filtros)
st.divider()
secoes.secao_cargos(dados, filtros)
st.divider()
secoes.secao_regime(dados, filtros)
st.divider()
secoes.secao_ativos_inativos(dados, filtros)
st.divider()
secoes.secao_inativos_composicao(dados, filtros)
st.divider()
if not sem_dados:
    secoes.secao_evolucao(serie, escopo, filtros)
    st.divider()
secoes.secao_tabela(dados, filtros)
secoes.rodape(dados, data_carga)
