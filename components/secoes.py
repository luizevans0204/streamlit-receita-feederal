"""Seções (abas) do dashboard de arrecadação. Cada função desenha uma aba."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from components import graficos as gr
from components.format import (
    fmt_abrev, fmt_brl, fmt_delta, fmt_inteiro, fmt_pct, fmt_periodo,
)
from services import indicadores as ind


def _titulo(texto: str, ajuda: str | None = None) -> None:
    st.markdown(f"**{texto}**", help=ajuda)


def _vazio(msg: str = "Sem dados suficientes para esta análise com os filtros atuais.") -> None:
    st.info(msg)


def _marca_uf(d: pd.DataFrame, atipicas: list[str], col: str = "UF") -> pd.DataFrame:
    """Acrescenta ' *' ao rótulo das UFs com dado atípico (cópia)."""
    d = d.copy()
    d[col] = [f"{u} *" if u in atipicas else u for u in d[col]]
    return d


def _nota_atipicas(atipicas: list[str]) -> None:
    if atipicas:
        st.caption(f"* {', '.join(atipicas)}: dado atípico, ver aviso no resumo executivo e na aba Metodologia.")


def texto_atipico(flag: pd.Series, detalhe: pd.DataFrame) -> str:
    """Texto factual sobre uma UF/ano com salto anormal (sem afirmar causa)."""
    ano = int(flag["Ano"])
    mot = "; ".join(f"{r['Familia']} {fmt_abrev(r['Atual'])} (era {fmt_abrev(r['Anterior'])} em {ano - 1})"
                    for _, r in detalhe.iterrows())
    return (f"**{flag['UF']}, {ano}:** arrecadação de {fmt_brl(flag['Valor'])} "
            f"({str(round(flag['Múltiplo'], 1)).replace('.', ',')}x a média dos 3 anos anteriores, "
            f"{fmt_abrev(flag['Média base'])}). Maiores altas por família: {mot}. "
            f"Esse salto distorce as variações YoY de {ano} (para cima) e de {ano + 1} (para baixo) da UF "
            f"e as participações no total. Causa não confirmada, verifique com a Receita.")


# --- Tendência -------------------------------------------------------------
def tendencia(base: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp) -> None:
    s = ind.serie_mensal(base)
    if s.dropna().empty:
        return _vazio()
    mm, yoy = ind.media_movel(s), ind.yoy_serie(s)
    rec = slice(ini, fim)
    with st.container(border=True):
        _titulo("Arrecadação mensal e média móvel de 12 meses",
                "Linha cinza: valor do mês. Linha azul: média dos últimos 12 meses (suaviza a sazonalidade). Valores nominais.")
        st.altair_chart(gr.tendencia(s.loc[rec], mm.loc[rec]), width="stretch")
    with st.container(border=True):
        _titulo("Variação contra o mesmo mês do ano anterior (YoY)",
                "Azul: crescimento; laranja: queda. Compara sempre meses equivalentes.")
        y = yoy.loc[rec]
        if y.dropna().empty:
            _vazio("O período escolhido não tem mês equivalente no ano anterior.")
        else:
            st.altair_chart(gr.faixa_yoy(y), width="stretch")


# --- Sazonalidade ----------------------------------------------------------
def sazonalidade(base: pd.DataFrame) -> None:
    modo = st.radio("Visão", ["Índice sazonal", "Valores em R$"], horizontal=True,
                    help="Índice: valor do mês dividido pela média mensal do mesmo ano x 100 "
                         "(remove o efeito do crescimento; só anos completos). 100 = mês médio.")
    mat = ind.matriz_sazonal(base, indice=(modo == "Índice sazonal"))
    if mat.dropna(how="all").empty:
        return _vazio()
    with st.container(border=True):
        st.altair_chart(gr.heatmap(mat, indice=(modo == "Índice sazonal")), width="stretch")
        st.caption("Usa todo o histórico disponível (independe do período do filtro). "
                   "Antes de 2013 não há receita previdenciária integral: o padrão sazonal muda.")
    if modo == "Índice sazonal":
        media = mat.loc[mat.index >= ind.QUEBRA_SERIE.year].mean()
        if media.notna().any():
            forte, fraco = media.idxmax(), media.idxmin()
            st.caption(f"Desde 2013, o mês mais forte em média é {fmt_periodo(pd.Timestamp(2000, forte, 1)).split('/')[0].lower()} "
                       f"(índice {media.max():.0f}) e o mais fraco é "
                       f"{fmt_periodo(pd.Timestamp(2000, fraco, 1)).split('/')[0].lower()} (índice {media.min():.0f}).")


# --- Geografia -------------------------------------------------------------
def geografia(base: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp, atipicas: list[str] | None = None) -> None:
    atipicas = [u for u in (atipicas or []) if u in set(base["UF"])]
    comp = ind.comparativo_grupos(base, "UF", ini, fim)
    comp = comp[(comp["Atual"] != 0) | (comp["Anterior"] != 0)]
    if comp.empty:
        return _vazio()
    comp["Região"] = comp["UF"].map(ind.UF_REGIAO)
    tem_base = comp["Anterior"].sum() != 0
    _nota_atipicas(atipicas)
    esq, dir_ = st.columns(2)
    with esq, st.container(border=True):
        _titulo("Ranking por UF", "Arrecadação no período selecionado.")
        d = _marca_uf(comp, atipicas)
        div, un = gr._escalar(d["Atual"])
        d["V"] = d["Atual"] / div
        d["Total"] = d["Atual"].map(fmt_brl)
        d["Part"] = d["Participação (%)"].map(fmt_pct)
        st.altair_chart(gr.barras_h(d, "UF", "V", ["UF:N", alt.Tooltip("Total:N"),
                                                    alt.Tooltip("Part:N", title="Participação")], un),
                        width="stretch")
    with dir_, st.container(border=True):
        _titulo("Crescimento por UF (YoY)", "Variação contra o período equivalente do ano anterior.")
        v = _marca_uf(comp.dropna(subset=["Variação (%)"]), atipicas)
        if v.empty or not tem_base:
            _vazio("Sem período equivalente no ano anterior.")
        else:
            v["Var"] = v["Variação (%)"].map(fmt_delta)
            st.altair_chart(gr.barras_variacao(v, "UF", "Variação (%)",
                                               ["UF:N", alt.Tooltip("Var:N", title="Variação")], "% vs. ano anterior"),
                            width="stretch")
    with st.container(border=True):
        _titulo("Regiões")
        reg = comp.groupby("Região")[["Atual", "Anterior"]].sum().reset_index()
        reg["Participação (%)"] = reg["Atual"] / reg["Atual"].sum() * 100 if reg["Atual"].sum() else float("nan")
        reg["Variação (%)"] = [ind.variacao(a, b) for a, b in zip(reg["Atual"], reg["Anterior"])]
        reg = reg.sort_values("Atual", ascending=False)
        st.dataframe(
            reg, hide_index=True, width="stretch",
            column_config={
                "Atual": st.column_config.NumberColumn("Arrecadação (R$)", format="localized"),
                "Anterior": st.column_config.NumberColumn("Período equivalente anterior (R$)", format="localized"),
                "Participação (%)": st.column_config.ProgressColumn("Participação", format="%.1f%%", min_value=0, max_value=100),
                "Variação (%)": st.column_config.NumberColumn("Variação YoY", format="%.1f%%"),
            })
    with st.container(border=True):
        _titulo("Mapa de calor: crescimento anual por UF",
                "Variação % de cada ano completo contra o ano anterior. Azul = alta, laranja = queda. Anos incompletos ficam de fora.")
        y = ind.yoy_anual(base, "UF")
        if y.empty:
            _vazio()
        else:
            y = _marca_uf(y, atipicas)
            y["Ano"] = y["Ano"].astype(str)
            y["Var"] = y["YoY (%)"].map(fmt_delta)
            lim = float(y["YoY (%)"].abs().quantile(0.95)) or 1.0
            st.altair_chart(alt.Chart(y).mark_rect().encode(
                x=alt.X("Ano:N", title=None), y=alt.Y("UF:N", title=None),
                color=alt.Color("YoY (%):Q", title="YoY %", scale=alt.Scale(
                    scheme="blueorange", domain=[-lim, lim], domainMid=0, clamp=True, reverse=True)),
                tooltip=["UF:N", "Ano:N", alt.Tooltip("Var:N", title="Variação")],
            ).properties(height=max(300, 18 * y["UF"].nunique())), width="stretch")
    with st.expander("Tabela por UF"):
        tab = comp[["UF", "Região", "Atual", "Anterior", "Variação (%)", "Participação (%)", "Contribuição (p.p.)"]]
        st.dataframe(tab, hide_index=True, width="stretch", column_config={
            "Atual": st.column_config.NumberColumn("Atual (R$)", format="localized"),
            "Anterior": st.column_config.NumberColumn("Anterior (R$)", format="localized"),
            "Variação (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Participação (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Contribuição (p.p.)": st.column_config.NumberColumn(format="%.2f"),
        })


# --- Mix de tributos -------------------------------------------------------
def mix(base: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp) -> None:
    janela = base[base["data"].between(ini, fim)]
    if janela.empty:
        return _vazio()
    with st.container(border=True):
        _titulo("Evolução da composição por família (100%)",
                "Participação de cada família no total de cada ano. O ano corrente é parcial, mas a composição continua válida. "
                "Salto em 2013: entrada da receita previdenciária.")
        comp = ind.composicao_anual(base[base["Ano"] >= ind.QUEBRA_SERIE.year - 1])
        st.altair_chart(gr.composicao_100(comp), width="stretch")
    esq, dir_ = st.columns([2, 3])
    with esq, st.container(border=True):
        _titulo("Participação por família no período")
        fam = ind.participacao(janela, "Familia")
        fam["Total"] = fam["Valor"].map(fmt_brl)
        st.dataframe(fam.rename(columns={"Familia": "Família"}), hide_index=True, width="stretch",
                     column_config={
                         "Valor": st.column_config.NumberColumn("Valor (R$)", format="localized"),
                         "Participação": st.column_config.ProgressColumn("Participação", format="%.1f%%", min_value=0, max_value=100),
                         "Total": None})
    with dir_, st.container(border=True):
        _titulo("Curva ABC (Pareto) dos tributos",
                "A: tributos que formam os primeiros 80% da arrecadação; B: até 95%; C: o restante (cauda).")
        par = ind.pareto(janela, "Tributo")
        st.altair_chart(gr.pareto(par), width="stretch")
        n = par["Classe"].value_counts()
        st.caption(f"{n.get('A', 0)} tributos na classe A, {n.get('B', 0)} na B e {n.get('C', 0)} na C "
                   f"(exibidos os 25 maiores).")


# --- Drivers ---------------------------------------------------------------
def drivers(base: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp, atipicas: list[str] | None = None) -> None:
    dim = st.radio("Detalhar por", ["Família", "UF"], horizontal=True)
    chave = "Familia" if dim == "Família" else "UF"
    comp = ind.comparativo_grupos(base, chave, ini, fim)
    if comp["Anterior"].sum() == 0:
        return _vazio("Sem período equivalente no ano anterior para calcular a variação.")
    marcadas = [u for u in (atipicas or []) if u in set(base["UF"])]
    if chave == "UF" and marcadas:
        comp = _marca_uf(comp, marcadas)
        _nota_atipicas(marcadas)
    tot_a, tot_b = comp["Atual"].sum(), comp["Anterior"].sum()
    with st.container(border=True):
        _titulo(f"De {fmt_abrev(tot_b)} para {fmt_abrev(tot_a)} ({fmt_delta(ind.variacao(tot_a, tot_b))})",
                "Cascata: cada barra mostra quanto o grupo adicionou (azul) ou subtraiu (laranja) da arrecadação "
                "em relação ao período equivalente do ano anterior.")
        st.altair_chart(gr.cascata(ind.cascata(comp, chave)), width="stretch")
        st.caption(f"Período: {fmt_periodo(ini)} a {fmt_periodo(fim)} vs. {fmt_periodo(ind.deslocar_ano(ini))} "
                   f"a {fmt_periodo(ind.deslocar_ano(fim))}.")
    with st.container(border=True):
        tab = comp.assign(Delta=comp["Atual"] - comp["Anterior"]).sort_values("Delta", key=abs, ascending=False)
        st.dataframe(tab[[chave, "Atual", "Anterior", "Delta", "Variação (%)", "Contribuição (p.p.)"]],
                     hide_index=True, width="stretch", column_config={
                         "Atual": st.column_config.NumberColumn("Atual (R$)", format="localized"),
                         "Anterior": st.column_config.NumberColumn("Anterior (R$)", format="localized"),
                         "Delta": st.column_config.NumberColumn("Diferença (R$)", format="localized"),
                         "Variação (%)": st.column_config.NumberColumn(format="%.1f%%"),
                         "Contribuição (p.p.)": st.column_config.NumberColumn(
                             "Contribuição (p.p.)", format="%.2f",
                             help="Quanto o grupo adicionou à variação total, em pontos percentuais."),
                     })


# --- Anomalias -------------------------------------------------------------
def anomalias(df_anom: pd.DataFrame, chave: str, limite: float) -> None:
    st.caption("Meses em que a variação YoY do grupo ficou muito distante do seu padrão dos 36 meses anteriores "
               "(z-score). Anomalia não é erro: pode refletir evento extraordinário, mudança legal ou parcelamento. "
               "Análise a partir de 2013 (quebra de série).")
    if df_anom.empty:
        return st.success("Nenhum mês fora do padrão com esta sensibilidade.")
    st.dataframe(
        df_anom.head(300).rename(columns={"Familia": "Família"}), hide_index=True, width="stretch",
        column_config={
            "data": st.column_config.DateColumn("Mês", format="MM/YYYY"),
            "Valor": st.column_config.NumberColumn("Valor (R$)", format="localized"),
            "Base (ano anterior)": st.column_config.NumberColumn("Base ano anterior (R$)", format="localized"),
            "YoY (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "YoY esperado (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "z": st.column_config.NumberColumn("z-score", format="%.1f"),
        })
    st.caption(f"{len(df_anom)} ocorrências" + (" (mostrando as 300 mais extremas)." if len(df_anom) > 300 else "."))


# --- Comparador ------------------------------------------------------------
def comparador(dados: pd.DataFrame, fams: list[str], tribs: list[str],
               ini: pd.Timestamp, fim: pd.Timestamp, periodos: list[pd.Timestamp]) -> None:
    modo = st.radio("Comparar", ["Duas UFs", "Dois períodos"], horizontal=True)
    base = dados[dados["Familia"].isin(fams)]
    if tribs:
        base = base[base["Tributo"].isin(tribs)]
    if modo == "Duas UFs":
        ufs = sorted(base["UF"].unique())
        if len(ufs) < 2:
            return _vazio("São necessárias ao menos duas UFs com dados.")
        c1, c2 = st.columns(2)
        a = c1.selectbox("UF A", ufs, index=ufs.index("SP") if "SP" in ufs else 0)
        b = c2.selectbox("UF B", ufs, index=ufs.index("RJ") if "RJ" in ufs else 1)
        janela = base[base["data"].between(ini, fim)]
        ta, tb = janela.loc[janela["UF"] == a, "Valor"].sum(), janela.loc[janela["UF"] == b, "Valor"].sum()
        k1, k2, k3 = st.columns(3)
        k1.metric(f"{a} no período", fmt_abrev(ta), border=True)
        k2.metric(f"{b} no período", fmt_abrev(tb), border=True)
        k3.metric(f"{a} / {b}", "n/d" if not tb else f"{ta / tb:.2f}x".replace(".", ","), border=True,
                  help="Razão entre as arrecadações das duas UFs no período.")
        d = janela[janela["UF"].isin([a, b])].groupby(["data", "UF"], as_index=False)["Valor"].sum()
        if d.empty:
            return _vazio()
        div, un = gr._escalar(d["Valor"])
        d = d.assign(x=d["data"], y=d["Valor"] / div, mes=d["data"].map(fmt_periodo), rotulo=d["Valor"].map(fmt_brl))
        with st.container(border=True):
            st.altair_chart(gr.linhas_comparador(d, "UF", un, "UF"), width="stretch")
        if a == b:
            st.caption("Escolha UFs diferentes para uma comparação útil.")
    else:
        st.caption("Escolha dois períodos de mesma duração em meses para uma comparação justa.")
        ufs_all = sorted(base["UF"].unique())
        sel = st.multiselect("UFs consideradas", ufs_all, default=ufs_all, key="cmp_ufs")
        if not sel or not periodos:
            return _vazio("Selecione ao menos uma UF.")
        base = base[base["UF"].isin(sel)]
        c1, c2 = st.columns(2)
        pa = c1.select_slider("Período A", options=periodos, value=(max(periodos[0], ind.deslocar_ano(fim)), fim),
                              format_func=fmt_periodo, key="cmp_a")
        pb = c2.select_slider("Período B", options=periodos, value=(max(periodos[0], ind.deslocar_ano(fim, 2)),
                                                                    max(periodos[0], ind.deslocar_ano(fim))),
                              format_func=fmt_periodo, key="cmp_b")
        na = (pa[1].year - pa[0].year) * 12 + pa[1].month - pa[0].month + 1
        nb = (pb[1].year - pb[0].year) * 12 + pb[1].month - pb[0].month + 1
        if na != nb:
            st.warning(f"Os períodos têm durações diferentes ({na} e {nb} meses). Os totais não são comparáveis; "
                       "compare a média mensal.")
        A, B = base[base["data"].between(*pa)], base[base["data"].between(*pb)]
        ta, tb = A["Valor"].sum(), B["Valor"].sum()
        k1, k2, k3 = st.columns(3)
        k1.metric("Período A", fmt_abrev(ta), border=True, help=f"{fmt_periodo(pa[0])} a {fmt_periodo(pa[1])}")
        k2.metric("Período B", fmt_abrev(tb), border=True, help=f"{fmt_periodo(pb[0])} a {fmt_periodo(pb[1])}")
        k3.metric("A vs. B", fmt_delta(ind.variacao(ta, tb)) or "n/d", border=True,
                  help="Variação do período A em relação ao B (totais; só é justa com durações iguais).")
        fa = A.groupby("Familia")["Valor"].sum().rename("Período A")
        fb = B.groupby("Familia")["Valor"].sum().rename("Período B")
        t = pd.concat([fa, fb], axis=1).fillna(0).reset_index().rename(columns={"Familia": "Família"})
        t["Variação (%)"] = [ind.variacao(x, y) if y else float("nan") for x, y in zip(t["Período A"], t["Período B"])]
        st.dataframe(t.sort_values("Período A", ascending=False), hide_index=True, width="stretch",
                     column_config={
                         "Período A": st.column_config.NumberColumn("Período A (R$)", format="localized"),
                         "Período B": st.column_config.NumberColumn("Período B (R$)", format="localized"),
                         "Variação (%)": st.column_config.NumberColumn(format="%.1f%%")})


# --- Dados -----------------------------------------------------------------
def dados_detalhados(janela: pd.DataFrame) -> None:
    tabela = (janela[["data", "UF", "Familia", "Tributo", "Valor"]]
              .rename(columns={"data": "Mês", "Familia": "Família"})
              .sort_values(["Mês", "UF", "Tributo"], ascending=[False, True, True]))
    st.caption(f"{fmt_inteiro(len(tabela))} linhas")
    st.dataframe(tabela, hide_index=True, width="stretch", column_config={
        "Mês": st.column_config.DateColumn("Mês", format="DD/MM/YYYY"),
        "Valor": st.column_config.NumberColumn("Valor (R$)", format="localized"),
    })
    csv = tabela.assign(Mês=tabela["Mês"].dt.strftime("%d/%m/%Y")).rename(columns={"Valor": "Valor (R$)"}) \
        .to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    st.download_button("Baixar CSV", csv, file_name="arrecadacao_filtrada.csv", mime="text/csv",
                       icon=":material/download:")


# --- Metodologia -----------------------------------------------------------
def metodologia(ultima: pd.Timestamp, atualizado_em: str, fonte: str, avisos_qualidade: list[str] | None = None) -> None:
    st.markdown(f"""
**Fonte e atualização.** Arrecadação de receitas federais por UF, Receita Federal do Brasil ({fonte}).
Dados até {fmt_periodo(ultima)}; arquivo local atualizado em {atualizado_em}. O botão "Atualizar dados" baixa novamente o arquivo.

**Valores nominais.** Todos os valores estão em reais correntes, sem correção pela inflação (sem deflação).
Variações YoY e crescimentos incluem, portanto, o efeito da inflação.

**Quebra de série em 2013.** A receita previdenciária só aparece de forma integral a partir de 2013. Comparações
entre antes e depois de 2013 (e o total anual de 2012 vs. 2013) refletem a mudança de cobertura, não crescimento real.
Anomalias e a sazonalidade média usam dados de 2013 em diante.

**Conversão do CSV.** Arquivo em `latin-1`, separador `;`. Os números chegam em formatos mistos: `.` é sempre milhar;
`,` é decimal, exceto em 2001-2002, quando valores inteiros usam `,` como milhar. Colunas são empilhadas
(UF x mês x tributo) e agrupadas em famílias pelo nome do tributo.

**Períodos equivalentes.** Toda comparação usa o mesmo conjunto de meses do ano anterior. O acumulado do ano (YTD)
vai de janeiro até o último mês disponível, nunca mês cheio contra parcial.
""")
    st.markdown("**Qualidade dos dados**")
    if avisos_qualidade:
        for a in avisos_qualidade:
            st.warning(a)
    else:
        st.caption("Nenhum salto anormal por UF detectado nos dados atuais.")
    st.markdown("""
**Critério de detecção.** Uma UF/ano é sinalizada como dado atípico quando o total anual (ano completo, 12 meses,
todas as famílias de tributo) é maior que 2 vezes a média dos 3 anos anteriores, também completos e a partir de 2013
(para não cruzar a quebra de série). A detecção olha o conjunto inteiro, sem os filtros da barra lateral.
A UF sinalizada não é corrigida nem removida por padrão: aparece com asterisco (*) nos gráficos de UF e com a
ressalva "(dado atípico, ver aviso)" nos textos automáticos.

**Excluir UFs com dado atípico.** Opção da barra lateral (desligada por padrão). Ligada, a UF inteira sai de todos os
cálculos e gráficos (KPIs, YoY, participação, projeção), não só do ano afetado. Escolha simples e segura: remover só o ano
afetado deixaria a UF com uma série furada e o efeito do salto também aparece no ano seguinte. O total passa a não incluir a UF.
""")
    st.markdown("**Indicadores**")
    st.table(pd.DataFrame([
        ("Último mês, YoY", "valor do mês / valor do mesmo mês do ano anterior - 1"),
        ("MoM", "valor do mês / valor do mês anterior - 1 (afetado pela sazonalidade)"),
        ("Acumulado do ano (YTD)", "soma de janeiro ao último mês; comparado ao mesmo intervalo do ano anterior"),
        ("Média móvel 12m", "média dos 12 meses até o mês de referência; delta vs. a mesma média 12 meses antes"),
        ("Total no período", "soma do período do filtro; delta vs. mesmo período do ano anterior"),
        ("Melhor / pior mês", "maior e menor arrecadação mensal dentro do período do filtro"),
        ("Participação", "valor do grupo / soma de todos os grupos x 100"),
        ("Top 5 UFs", "soma da participação das 5 maiores UFs no período"),
        ("HHI", "soma dos quadrados das participações (%) das UFs; 0 a 10.000. Faixas usuais: < 1.500 baixa, "
                "1.500 a 2.500 moderada, > 2.500 alta concentração (convenção de defesa da concorrência, usada aqui só como referência)"),
        ("Contribuição (p.p.)", "(atual - anterior do grupo) / total anterior x 100; a soma dos grupos é a variação total"),
        ("Projeção do ano", "YTD x (1 + razão média), com razão = soma dos meses restantes / YTD do mesmo intervalo, "
                            "média dos 3 últimos anos completos. Cenário baixo/alto usam a menor/maior razão. "
                            "É uma extrapolação sazonal: não considera mudanças de política, câmbio, atividade ou receitas extraordinárias."),
        ("Atingimento da meta", "YTD / meta anual informada e projeção / meta (a meta é informada pelo usuário)"),
        ("Índice sazonal", "valor do mês / média mensal do ano x 100 (anos completos)"),
        ("Curva ABC", "tributos ordenados por valor; A até 80% do acumulado, B até 95%, C o restante"),
        ("Anomalia", "z = (YoY do mês - média do YoY nos 36 meses anteriores) / desvio-padrão; listados |z| >= limite"),
    ], columns=["Indicador", "Fórmula"]), width="stretch")
