"""Dashboard de vendas em Streamlit com dados fictícios.

Roteiro do arquivo (na ordem em que o código executa):
  1. Imports e configuração da página
  2. Constantes e funções auxiliares de formatação
  3. Geração dos dados fictícios (com cache)
  4. Filtros na barra lateral e aplicação dos filtros
  5. Cards de KPI (valor, variação, status contra meta, mini-gráfico)
  6. Gráficos Plotly (tendência, categoria, região, vendedores, heatmap)
  7. Tabela com os dados detalhados
"""

# ======================================================================
# 1. IMPORTS E CONFIGURAÇÃO DA PÁGINA
# ======================================================================
import numpy as np  # geração de números aleatórios
import pandas as pd  # manipulação de tabelas
import plotly.express as px  # gráficos interativos
import streamlit as st  # framework do app

# set_page_config precisa ser o primeiro comando Streamlit do script.
# layout="wide" usa a largura toda da tela, o que favorece dashboards.
st.set_page_config(page_title="Dashboard de Vendas", page_icon=":material/bar_chart:", layout="wide")

# ======================================================================
# 2. CONSTANTES E FUNÇÕES AUXILIARES
# ======================================================================
# Regiões do Brasil usadas na coluna "regiao".
REGIOES = ["Sudeste", "Sul", "Nordeste", "Centro-Oeste", "Norte"]

# Categoria -> (preço mínimo, preço máximo) em R$, usado para sortear preços.
CATEGORIAS = {
    "Eletrônicos": (300, 3000),
    "Móveis": (200, 2500),
    "Vestuário": (40, 400),
    "Esportes": (60, 800),
    "Livros": (20, 120),
}

# Paleta qualitativa do Plotly pensada para ser legível por daltônicos.
PALETA = px.colors.qualitative.Safe


def fmt_brl(v: float) -> str:
    """Formata número como moeda brasileira: 1234.5 -> 'R$ 1.234,50'."""
    # O Python formata no padrão americano (1,234.50). Trocamos as
    # vírgulas e pontos usando "X" como marcador temporário para não
    # um substituir o resultado do outro.
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_int(v: float) -> str:
    """Formata inteiro com ponto de milhar: 12103 -> '12.103'."""
    return f"{v:,.0f}".replace(",", ".")


# ======================================================================
# 3. DADOS FICTÍCIOS
# ======================================================================
# @st.cache_data guarda o resultado: os dados são gerados uma única vez
# e reaproveitados a cada interação do usuário (cada clique reexecuta o script).
@st.cache_data
def gerar_dados(n: int = 4000, seed: int = 42) -> pd.DataFrame:
    """Gera n vendas fictícias ao longo de 2025.

    A seed fixa garante que os mesmos dados saiam sempre (reprodutível).
    """
    rng = np.random.default_rng(seed)

    # Data aleatória: 01/01/2025 somada a um número de dias entre 0 e 364.
    datas = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 365, n), unit="D")

    # Categoria sorteada com pesos (p): Vestuário vende mais, Móveis e Livros menos.
    cat = rng.choice(list(CATEGORIAS), n, p=[0.2, 0.15, 0.3, 0.2, 0.15])

    # Preço unitário sorteado dentro da faixa da categoria de cada venda.
    preco = np.array([rng.uniform(*CATEGORIAS[c]) for c in cat]).round(2)

    # Quantidade de itens por venda (1 a 5).
    qtd = rng.integers(1, 6, n)

    df = pd.DataFrame(
        {
            "data": datas,
            # Sudeste concentra 40% das vendas, conforme os pesos abaixo.
            "regiao": rng.choice(REGIOES, n, p=[0.4, 0.2, 0.2, 0.1, 0.1]),
            "categoria": cat,
            "vendedor": rng.choice([f"Vendedor {i:02d}" for i in range(1, 13)], n),
            "quantidade": qtd,
            "receita": (preco * qtd).round(2),  # receita = preço × quantidade
        }
    )

    # Coluna auxiliar com o primeiro dia do mês, usada no gráfico mensal.
    df["mes"] = df["data"].dt.to_period("M").dt.to_timestamp()

    return df.sort_values("data").reset_index(drop=True)


df = gerar_dados()

# ======================================================================
# 4. FILTROS NA BARRA LATERAL
# ======================================================================
with st.sidebar:
    st.header("Filtros")

    # Limites do seletor de datas = menor e maior data existentes nos dados.
    dmin, dmax = df["data"].min().date(), df["data"].max().date()

    # Passar uma tupla como valor inicial transforma o campo em seletor de intervalo.
    periodo = st.date_input("Período", (dmin, dmax), min_value=dmin, max_value=dmax)

    # Por padrão todas as opções começam selecionadas.
    regioes = st.multiselect("Região", REGIOES, default=REGIOES)
    categorias = st.multiselect("Categoria", list(CATEGORIAS), default=list(CATEGORIAS))

# Enquanto o usuário escolheu só a data inicial, o date_input devolve
# uma tupla de 1 item. Avisamos e interrompemos o script até completar o intervalo.
if not isinstance(periodo, tuple) or len(periodo) != 2:
    st.info("Selecione data inicial e final.")
    st.stop()

# Aplica os três filtros de uma vez. O operador & combina as condições (E lógico).
# f = dados já filtrados; todo o restante do app usa f.
f = df[
    df["data"].between(pd.Timestamp(periodo[0]), pd.Timestamp(periodo[1]))
    & df["regiao"].isin(regioes)
    & df["categoria"].isin(categorias)
]

st.title("Dashboard de Vendas")
st.caption("Dados fictícios gerados aleatoriamente.")

# Se os filtros eliminaram todas as linhas, não há o que calcular: avisa e para.
# Isso também evita divisão por zero no ticket médio mais abaixo.
if f.empty:
    st.warning("Nenhum dado para os filtros selecionados.")
    st.stop()

# ======================================================================
# 5. CARDS DE KPI
# ======================================================================
# --- 5.1 Metas (fictícias) ---
# As metas de volume são diárias e multiplicadas pelo número de dias do
# período filtrado; assim a meta acompanha o filtro de datas.
META_RECEITA_DIA = 24_000
META_PEDIDOS_DIA = 11
META_TICKET = 2_200  # ticket é uma média, então a meta é fixa (não escala com dias)
META_UNIDADES_DIA = 33

# Faixas do semáforo, como fração da meta:
#   >= 90% -> verde | >= 80% -> amarelo | abaixo -> vermelho
AMARELO, VERMELHO = 0.9, 0.8

# --- 5.2 Período anterior (base de comparação) ---
ini, fim = pd.Timestamp(periodo[0]), pd.Timestamp(periodo[1])
dias = (fim - ini).days + 1  # quantidade de dias do período selecionado

# Período anterior = mesmo número de dias, imediatamente antes do início.
# Mantém os filtros de região e categoria para comparar maçã com maçã.
ant = df[
    df["data"].between(ini - pd.Timedelta(days=dias), ini - pd.Timedelta(days=1))
    & df["regiao"].isin(regioes)
    & df["categoria"].isin(categorias)
]

# --- 5.3 Valores atuais dos indicadores ---
receita = f["receita"].sum()
pedidos = len(f)  # cada linha da tabela é um pedido
ticket = receita / pedidos  # ticket médio = receita ÷ pedidos
unidades = f["quantidade"].sum()


def delta(atual: float, anterior: float):
    """Variação percentual vs. período anterior, ex.: '+17,2%'.

    Retorna None quando não há base de comparação (anterior = 0 ou vazio);
    nesse caso o st.metric simplesmente não exibe a seta de variação.
    """
    if not anterior:
        return None
    return f"{(atual / anterior - 1) * 100:+.1f}%".replace(".", ",")


def status(atual: float, meta: float) -> str:
    """Devolve o emoji do semáforo conforme o atingimento da meta."""
    p = atual / meta
    return "🟢" if p >= AMARELO else ("🟡" if p >= VERMELHO else "🔴")


# --- 5.4 Séries semanais para os mini-gráficos dos cards ---
# resample("W") agrupa as vendas por semana; depois somamos/contamos cada grupo.
semanal = f.set_index("data").resample("W")
s_receita = semanal["receita"].sum().tolist()
s_pedidos = semanal["receita"].count().tolist()  # count = nº de pedidos na semana
s_ticket = semanal["receita"].mean().fillna(0).tolist()  # semana sem venda vira 0
s_unid = semanal["quantidade"].sum().tolist()

# --- 5.5 Definição de cada KPI ---
# Cada tupla: (nome, valor formatado, variação, valor atual, meta numérica,
#              meta formatada, série do mini-gráfico, texto do tooltip de ajuda).
kpis = [
    ("Receita", fmt_brl(receita), delta(receita, ant["receita"].sum()), receita,
     META_RECEITA_DIA * dias, fmt_brl(META_RECEITA_DIA * dias), s_receita,
     "Soma de receita (preço × quantidade) no período filtrado."),
    ("Pedidos", fmt_int(pedidos), delta(pedidos, len(ant)), pedidos,
     META_PEDIDOS_DIA * dias, fmt_int(META_PEDIDOS_DIA * dias), s_pedidos,
     "Contagem de linhas de venda no período filtrado."),
    # No ticket médio o anterior é a média do período anterior (0 se estiver vazio).
    ("Ticket médio", fmt_brl(ticket), delta(ticket, ant["receita"].mean() if len(ant) else 0), ticket,
     META_TICKET, fmt_brl(META_TICKET), s_ticket, "Receita ÷ pedidos."),
    ("Unidades", fmt_int(unidades), delta(unidades, ant["quantidade"].sum()), unidades,
     META_UNIDADES_DIA * dias, fmt_int(META_UNIDADES_DIA * dias), s_unid, "Soma de quantidade vendida."),
]

# --- 5.6 Desenho dos cards: 4 colunas, um KPI em cada ---
for col, (nome, txt, d, atual, meta, meta_txt, hist, ajuda) in zip(st.columns(4), kpis):
    with col.container(border=True):  # container com borda = aparência de "card"
        st.metric(
            f"{status(atual, meta)} {nome}",  # rótulo com o semáforo na frente
            txt,  # valor principal
            d,  # variação vs. período anterior
            chart_data=hist,  # mini-gráfico semanal dentro do card
            chart_type="area",
            help=f"{ajuda} Delta vs. período anterior de mesmo tamanho ({dias} dias). "
            f"Verde ≥ {AMARELO:.0%} da meta, amarelo ≥ {VERMELHO:.0%}, vermelho abaixo.",
        )
        # Barra de progresso da meta; min(..., 1.0) evita erro quando passa de 100%
        # (progress só aceita valores entre 0 e 1). O texto mostra o % real.
        st.progress(min(atual / meta, 1.0), text=f"{atual / meta:.0%} da meta · {meta_txt}")

# ======================================================================
# 6. GRÁFICOS PLOTLY
# ======================================================================
# --- 6.1 Tendência: receita mensal (linha) ---
mensal = f.groupby("mes", as_index=False)["receita"].sum()  # soma a receita por mês
fig = px.line(mensal, x="mes", y="receita", markers=True, color_discrete_sequence=PALETA)
fig.update_layout(
    title="Receita mensal", xaxis_title=None, yaxis_title="Receita (R$)", margin=dict(t=50, b=10)
)
with st.container(border=True):
    st.plotly_chart(fig, width="stretch")  # width="stretch" ocupa a largura do container

# --- 6.2 Linha com dois gráficos lado a lado ---
g1, g2 = st.columns(2)

# Receita por categoria (barras horizontais). Ordenar crescente faz a maior
# categoria aparecer no topo, porque o eixo Y horizontal desenha de baixo para cima.
cat = f.groupby("categoria", as_index=False)["receita"].sum().sort_values("receita")
fig = px.bar(cat, x="receita", y="categoria", orientation="h", color_discrete_sequence=PALETA)
fig.update_layout(title="Receita por categoria", xaxis_title="Receita (R$)", yaxis_title=None, margin=dict(t=50, b=10))
with g1.container(border=True):
    st.plotly_chart(fig, width="stretch")

# Receita por região (rosca). hole=0.5 transforma a pizza em rosca.
reg = f.groupby("regiao", as_index=False)["receita"].sum()
fig = px.pie(reg, names="regiao", values="receita", hole=0.5, color_discrete_sequence=PALETA)
fig.update_layout(title="Receita por região", margin=dict(t=50, b=10))
with g2.container(border=True):
    st.plotly_chart(fig, width="stretch")

# --- 6.3 Segunda linha de gráficos ---
g3, g4 = st.columns(2)

# Top 10 vendedores: ordena do maior para o menor e fica só com os 10 primeiros.
vend = (
    f.groupby("vendedor", as_index=False)["receita"].sum().sort_values("receita", ascending=False).head(10)
)
fig = px.bar(vend, x="vendedor", y="receita", color_discrete_sequence=PALETA)
fig.update_layout(title="Top 10 vendedores", xaxis_title=None, yaxis_title="Receita (R$)", margin=dict(t=50, b=10))
with g3.container(border=True):
    st.plotly_chart(fig, width="stretch")

# Mapa de calor: linhas = categoria, colunas = região, célula = receita somada.
# fill_value=0 preenche combinações sem vendas; quanto mais escuro, maior a receita.
heat = f.pivot_table(index="categoria", columns="regiao", values="receita", aggfunc="sum", fill_value=0)
fig = px.imshow(heat, aspect="auto", color_continuous_scale="Blues", labels=dict(color="R$"))
fig.update_layout(title="Categoria × região", margin=dict(t=50, b=10))
with g4.container(border=True):
    st.plotly_chart(fig, width="stretch")

# ======================================================================
# 7. TABELA DETALHADA
# ======================================================================
# O expander mantém a tabela recolhida para não poluir a página.
with st.expander("Dados detalhados"):
    st.dataframe(
        f.drop(columns="mes").sort_values("data", ascending=False),  # mais recentes primeiro; "mes" é só auxiliar
        width="stretch",
        hide_index=True,  # esconde o índice numérico do pandas
        column_config={
            # Formata data no padrão brasileiro e receita como moeda.
            "data": st.column_config.DateColumn("Data", format="DD/MM/YYYY"),
            "receita": st.column_config.NumberColumn("Receita", format="R$ %.2f"),
        },
    )
