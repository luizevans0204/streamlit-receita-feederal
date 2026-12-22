"""Dashboard executivo de arrecadação federal por UF (Receita Federal)."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from components import graficos as gr
from components import secoes
from components.format import (
    fmt_abrev, fmt_brl, fmt_data, fmt_delta, fmt_inteiro, fmt_pct, fmt_periodo,
)
from services import arrecadacao as svc
from services import indicadores as ind

st.set_page_config(page_title="Arrecadação Federal", page_icon=":bar_chart:", layout="wide")
st.title("Arrecadação federal por UF")


def atualizar() -> None:
    try:
        with st.spinner("Baixando dados da Receita Federal..."):
            svc.baixar()
    except Exception as exc:  # erro de rede, HTTP ou gravação
        st.error(f"Não foi possível atualizar os dados: {exc}")
        return
    st.cache_data.clear()
    st.rerun()


@st.cache_data(ttl="24h", show_spinner=False)
def base_filtrada(ufs: tuple, fams: tuple, tribs: tuple, mtime: float) -> pd.DataFrame:
    """Dados com os filtros de UF, família e tributo (sem período)."""
    df = svc.carregar(mtime)
    m = df["UF"].isin(ufs) & df["Familia"].isin(fams)
    if tribs:
        m &= df["Tributo"].isin(tribs)
    return df[m]


@st.cache_data(ttl="24h", show_spinner="Calculando anomalias...")
def anomalias_cache(ufs: tuple, fams: tuple, tribs: tuple, mtime: float, chave: str, limite: float) -> pd.DataFrame:
    return ind.anomalias(base_filtrada(ufs, fams, tribs, mtime), chave=chave, limite=limite)


@st.cache_data(ttl="24h", show_spinner=False)
def atipicos_cache(mtime: float) -> tuple[pd.DataFrame, list[str]]:
    """UF/ano com salto anormal (base completa, sem filtros) e o texto factual de cada uma."""
    df = svc.carregar(mtime)
    flags = ind.uf_ano_atipicos(df)
    avisos = [secoes.texto_atipico(r, ind.detalhe_atipico(df, r["UF"], int(r["Ano"]))) for _, r in flags.iterrows()]
    return flags, avisos


@st.cache_data(ttl="24h", show_spinner=False)
def projecao_cache(ufs: tuple, fams: tuple, tribs: tuple, mtime: float, ano: int, mes: int) -> dict:
    return ind.projecao_ano(base_filtrada(ufs, fams, tribs, mtime), ano, mes)


# --- dados ---------------------------------------------------------------
if not svc.CAMINHO_CSV.exists():
    try:
        with st.spinner("Arquivo local não encontrado. Baixando dados..."):
            svc.baixar()
    except Exception as exc:
        st.error(f"Não foi possível baixar os dados: {exc}")
        st.stop()

@st.cache_resource(ttl="12h", show_spinner="Verificando atualização na Receita Federal...")
def atualizacao_automatica() -> str | None:
    """Tenta baixar a versão mais recente da fonte oficial (no máximo a cada 12h por servidor).

    Se falhar, mantém o arquivo local e devolve a mensagem de erro.
    """
    try:
        svc.baixar(timeout=60)
    except Exception as exc:
        return str(exc)
    return None


erro_atualizacao = atualizacao_automatica()

mtime = svc.data_modificacao()
try:
    dados = svc.carregar(mtime.timestamp())
except Exception as exc:
    st.error(f"Erro ao ler os dados: {exc}")
    st.stop()

periodos = [pd.Timestamp(p) for p in sorted(dados["data"].unique())]
ref = periodos[-1]

# --- sidebar -------------------------------------------------------------
with st.sidebar:
    st.header("Filtros")
    ini, fim = st.select_slider(
        "Período",
        options=periodos,
        value=(periodos[max(0, len(periodos) - 36)], periodos[-1]),
        format_func=fmt_periodo,
        help="Vale para os KPIs de período e para as abas de análise. O resumo do último mês e o acumulado do ano "
             "sempre usam o mês mais recente disponível.",
    )
    ufs_todas = sorted(dados["UF"].unique())
    ufs = st.multiselect("UF", ufs_todas, default=ufs_todas, placeholder="Escolha as UFs")
    flags, avisos_qualidade = atipicos_cache(mtime.timestamp())
    ufs_atipicas = sorted(set(flags["UF"]))
    excluir_atip = st.toggle(
        "Excluir UFs com dado atípico", value=False, disabled=not ufs_atipicas,
        help="Remove a UF inteira de todos os cálculos e gráficos. "
             + (f"UFs sinalizadas: {', '.join(ufs_atipicas)}." if ufs_atipicas else "Nenhuma UF sinalizada."))
    fams_todas = [f for f in svc.FAMILIAS if f in set(dados["Familia"])]
    fams = st.multiselect("Família de tributos", fams_todas, default=fams_todas,
                          placeholder="Escolha as famílias")
    trib_opcoes = sorted(dados.loc[dados["Familia"].isin(fams), "Tributo"].unique())
    tribs = st.multiselect("Tributo (opcional)", trib_opcoes, placeholder="Todos os tributos")
    st.divider()
    meta_bi = st.number_input(
        f"Meta de arrecadação {ref.year} (R$ bilhões, opcional)", min_value=0.0, value=0.0, step=100.0,
        format="%.1f", help="Deixe em zero para não usar meta. Compara com o acumulado e com a projeção do ano, "
                            "considerando os filtros de UF, família e tributo.")
    st.divider()
    if st.button("Atualizar dados", icon=":material/refresh:", width="stretch"):
        atualizar()
    st.caption(f"Dados até {fmt_periodo(periodos[-1])}")
    st.caption(f"Arquivo atualizado em {mtime.strftime('%d/%m/%Y %H:%M')}")
    if erro_atualizacao:
        st.warning("Não foi possível consultar a fonte oficial agora. Exibindo a última versão salva.")
    st.caption("Fonte: Receita Federal do Brasil")

atipicas_filtro = [u for u in ufs_atipicas if u in ufs]  # sinalizadas e selecionadas
ufs_calc = [u for u in ufs if not (excluir_atip and u in ufs_atipicas)]
atipicas = [u for u in atipicas_filtro if u in ufs_calc]  # sinalizadas ainda presentes nos cálculos
chave_filtros = (tuple(ufs_calc), tuple(fams), tuple(tribs), mtime.timestamp())
base = base_filtrada(*chave_filtros) if ufs_calc and fams else dados.iloc[0:0]
janela = base[base["data"].between(ini, fim)]
if janela.empty:
    st.info("Nenhum dado para os filtros selecionados. Ajuste o período, as UFs ou os tributos.")
    st.stop()

# --- resumo executivo ----------------------------------------------------
k = ind.kpis(base, ref, ini, fim)
proj = projecao_cache(*chave_filtros, ref.year, ref.month)
conc = ind.concentracao(janela, "UF", 5)
meta = meta_bi * 1e9

st.subheader("Resumo executivo")
st.caption(f"Mês de referência: {fmt_periodo(ref)} | período selecionado: {fmt_data(ini)} a "
           f"{fmt_data(fim + pd.offsets.MonthEnd(0))} | valores nominais em R$")

if atipicas_filtro:
    avisos_sel = [a for a, (_, r) in zip(avisos_qualidade, flags.iterrows()) if r["UF"] in atipicas_filtro]
    estado = ("As UFs sinalizadas estão EXCLUÍDAS de todos os cálculos (opção da barra lateral)." if excluir_atip
              else "Os números abaixo INCLUEM a UF; use \"Excluir UFs com dado atípico\" na barra lateral para removê-la.")
    st.warning("**Dado atípico na base.** " + " ".join(avisos_sel) + "\n\n" + estado, icon=":material/warning:")

linha1 = st.columns(4)
linha1[0].metric(f"Arrecadação em {fmt_periodo(ref)}", fmt_abrev(k["atual"]) if pd.notna(k["atual"]) else "n/d",
                 fmt_delta(k["yoy"]), border=True,
                 help=f"{fmt_brl(k['atual'])}. Variação contra {fmt_periodo(ind.deslocar_ano(ref))} (YoY)."
                 if pd.notna(k["atual"]) else None)
linha1[1].metric("Variação vs. mês anterior (MoM)", fmt_delta(k["mom"]) or "n/d", border=True,
                 help="Último mês contra o mês imediatamente anterior. Sofre efeito de sazonalidade; "
                      "prefira o YoY para tendência.")
linha1[2].metric(f"Acumulado {ref.year} (jan a {fmt_periodo(ref).split('/')[0].lower()})",
                 fmt_abrev(k["ytd"]) if pd.notna(k["ytd"]) else "n/d", fmt_delta(k["ytd_var"]), border=True,
                 help=f"Contra o mesmo intervalo de {ref.year - 1}: {fmt_abrev(k['ytd_base'])}."
                 if pd.notna(k["ytd_base"]) else "Sem base de comparação.")
linha1[3].metric("Média móvel 12 meses", fmt_abrev(k["mm12"]) if pd.notna(k["mm12"]) else "n/d",
                 fmt_delta(k["mm12_var"]), border=True,
                 help="Média mensal dos últimos 12 meses; delta contra a mesma média 12 meses antes.")

linha2 = st.columns(5)
linha2[0].metric("Total no período", fmt_abrev(k["total"]), fmt_delta(k["total_var"]), border=True,
                 help=f"{fmt_brl(k['total'])}. Delta contra o período equivalente do ano anterior.")
if k["melhor"]:
    linha2[1].metric("Melhor mês do período", fmt_abrev(k["melhor"][1]), fmt_periodo(k["melhor"][0]),
                     delta_color="off", delta_arrow="off", border=True)
    linha2[2].metric("Pior mês do período", fmt_abrev(k["pior"][1]), fmt_periodo(k["pior"][0]),
                     delta_color="off", delta_arrow="off", border=True)
linha2[3].metric("Top 5 UFs (participação)", fmt_pct(conc["top_n"]) if pd.notna(conc["top_n"]) else "n/d",
                 f"HHI {fmt_inteiro(conc['hhi'])} ({ind.classe_hhi(conc['hhi'])})" if pd.notna(conc["hhi"]) else None,
                 delta_color="off", delta_arrow="off", border=True,
                 help=f"Líderes: {', '.join(conc['lideres'])}. HHI: soma dos quadrados das participações (0 a 10.000); "
                      "quanto maior, mais concentrado.")
if pd.notna(proj["projecao"]):
    delta_meta = None
    if meta > 0:
        delta_meta = f"{fmt_pct(proj['projecao'] / meta * 100)} da meta"
    linha2[4].metric(f"Projeção {ref.year}", fmt_abrev(proj["projecao"]), delta_meta,
                     delta_color="off", delta_arrow="off", border=True,
                     help="Estimativa: acumulado do ano + restante projetado pela sazonalidade dos últimos "
                          f"{len(proj['anos'])} anos completos. Faixa: {fmt_abrev(proj['baixo'])} a "
                          f"{fmt_abrev(proj['alto'])}. Não é garantia: não prevê mudanças de política, "
                          "atividade econômica ou receitas extraordinárias.")
else:
    linha2[4].metric(f"Projeção {ref.year}", "n/d", border=True, help="Sem histórico completo para projetar.")

if meta > 0 and pd.notna(k["ytd"]):
    st.progress(min(max(k["ytd"] / meta, 0.0), 1.0),
                text=f"Meta {ref.year}: {fmt_abrev(meta)}. Acumulado atinge {fmt_pct(k['ytd'] / meta * 100)}"
                     + (f"; projeção chega a {fmt_pct(proj['projecao'] / meta * 100)}."
                        if pd.notna(proj["projecao"]) else "."))

esq, dir_ = st.columns([3, 2])
with esq, st.container(border=True):
    st.markdown("**Principais pontos**")
    pontos = ind.gerar_insights(base, ref, proj, atipicas=atipicas)
    if pontos:
        for p in pontos:
            st.markdown(f"- {p}")
    else:
        st.caption("Sem dados suficientes para gerar o resumo.")
with dir_, st.container(border=True):
    st.markdown(f"**Participação por família, acumulado {ref.year}**")
    fam_ytd = ind.participacao(base[(base["Ano"] == ref.year) & (base["Mes"] <= ref.month)], "Familia")
    if fam_ytd.empty or not fam_ytd["Valor"].sum():
        st.caption("Sem dados.")
    else:
        fam_ytd["Part"] = fam_ytd["Participação"].map(fmt_pct)
        fam_ytd["Total"] = fam_ytd["Valor"].map(fmt_brl)
        st.altair_chart(
            alt.Chart(fam_ytd).mark_bar().encode(
                y=alt.Y("Familia:N", sort="-x", title=None),
                x=alt.X("Participação:Q", axis=gr.eixo_pct("% do total")),
                color=alt.Color("Familia:N", scale=gr._COR_FAMILIA, legend=None),
                tooltip=[alt.Tooltip("Familia:N", title="Família"), "Total:N",
                         alt.Tooltip("Part:N", title="Participação")],
            ).properties(height=230),
            width="stretch")

# --- análises --------------------------------------------------------------
abas = st.tabs(["Tendência", "Sazonalidade", "Geografia", "Mix de tributos", "Drivers da variação",
                "Anomalias", "Comparador", "Dados", "Metodologia"])

with abas[0]:
    secoes.tendencia(base, ini, fim)
with abas[1]:
    secoes.sazonalidade(base)
with abas[2]:
    secoes.geografia(base, ini, fim, atipicas)
with abas[3]:
    secoes.mix(base, ini, fim)
with abas[4]:
    secoes.drivers(base, ini, fim, atipicas)
with abas[5]:
    c1, c2 = st.columns(2)
    chave_an = c1.radio("Analisar por", ["UF", "Família"], horizontal=True)
    limite = c2.slider("Sensibilidade (|z| mínimo)", 2.0, 4.0, 3.0, 0.5,
                       help="Quanto maior, menos ocorrências e mais extremas.")
    secoes.anomalias(anomalias_cache(*chave_filtros, "UF" if chave_an == "UF" else "Familia", limite),
                     chave_an, limite)
with abas[6]:
    secoes.comparador(dados, fams, tribs, ini, fim, periodos)
with abas[7]:
    secoes.dados_detalhados(janela)
with abas[8]:
    secoes.metodologia(ref, mtime.strftime("%d/%m/%Y %H:%M"), svc.URL_FONTE, avisos_qualidade)
