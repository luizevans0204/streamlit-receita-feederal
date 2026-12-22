"""Construtores de gráficos Altair (pt-BR, paleta acessível Okabe-Ito)."""
from __future__ import annotations

import altair as alt
import pandas as pd

from components.format import MESES_ABREV, escala_para, fmt_brl, fmt_pct, fmt_periodo

AZUL, LARANJA, CINZA, VERDE = "#0072B2", "#D55E00", "#8c8c8c", "#009E73"
POSITIVO, NEGATIVO = AZUL, LARANJA
CORES_FAMILIA = {
    "Imposto de Renda": "#0072B2", "Previdência": "#009E73", "PIS/COFINS": "#E69F00",
    "IPI": "#56B4E9", "CSLL": "#CC79A7", "Importação/Exportação": "#D55E00",
    "CIDE": "#F0E442", "Outros": "#999999",
}
_ORDEM_FAMILIAS = list(CORES_FAMILIA)
_COR_FAMILIA = alt.Scale(domain=_ORDEM_FAMILIAS, range=list(CORES_FAMILIA.values()))
_FMT_NUM = "replace(format(datum.value, '.1~f'), '.', ',')"
_FMT_PCT = "replace(format(datum.value, '.0f'), '.', ',') + '%'"


def eixo_valor(titulo: str) -> alt.Axis:
    return alt.Axis(title=titulo, labelExpr=_FMT_NUM)


def eixo_pct(titulo: str = "%") -> alt.Axis:
    return alt.Axis(title=titulo, labelExpr=_FMT_PCT)


def _escalar(valores: pd.Series) -> tuple[float, str]:
    div, un = escala_para(float(valores.abs().max()) if len(valores) else 0)
    return div, f"R$ {un}".strip()


def tendencia(serie: pd.Series, mm12: pd.Series) -> alt.Chart:
    """Série mensal (linha fina) + média móvel 12m (linha grossa)."""
    div, un = _escalar(serie)
    d = pd.DataFrame({"data": serie.index, "Mensal": serie.values / div, "Média móvel 12m": mm12.values / div,
                      "Mês": [fmt_periodo(x) for x in serie.index],
                      "Valor": [fmt_brl(x) if pd.notna(x) else "sem dado" for x in serie.values],
                      "MM": [fmt_brl(x) if pd.notna(x) else "n/d" for x in mm12.values]})
    base = alt.Chart(d).encode(x=alt.X("data:T", title=None, axis=alt.Axis(format="%m/%Y")))
    tip = [alt.Tooltip("Mês:N"), alt.Tooltip("Valor:N", title="Mensal"),
           alt.Tooltip("MM:N", title="Média móvel 12m")]
    mensal = base.mark_line(color=CINZA, strokeWidth=1.5, point=alt.OverlayMarkDef(size=18, color=CINZA)).encode(
        y=alt.Y("Mensal:Q", axis=eixo_valor(un)), tooltip=tip)
    media = base.mark_line(color=AZUL, strokeWidth=3).encode(y="Média móvel 12m:Q")
    return (mensal + media).properties(height=340)


def faixa_yoy(yoy: pd.Series) -> alt.Chart:
    d = pd.DataFrame({"data": yoy.index, "YoY": yoy.values,
                      "Mês": [fmt_periodo(x) for x in yoy.index],
                      "Texto": [fmt_pct(x) if pd.notna(x) else "n/d" for x in yoy.values]}).dropna(subset=["YoY"])
    return alt.Chart(d).mark_bar().encode(
        x=alt.X("data:T", title=None, axis=alt.Axis(format="%m/%Y")),
        y=alt.Y("YoY:Q", axis=eixo_pct("Variação vs. mesmo mês do ano anterior")),
        color=alt.condition(alt.datum.YoY >= 0, alt.value(POSITIVO), alt.value(NEGATIVO)),
        tooltip=[alt.Tooltip("Mês:N"), alt.Tooltip("Texto:N", title="Variação YoY")],
    ).properties(height=160)


def heatmap(matriz: pd.DataFrame, indice: bool) -> alt.Chart:
    """Ano x mês. Índice: escala divergente centrada em 100; R$: sequencial."""
    m = matriz.copy()
    m.columns = [MESES_ABREV[c - 1] for c in m.columns]
    long = m.rename_axis("Ano").reset_index().melt(id_vars="Ano", var_name="Mês", value_name="V").dropna(subset=["V"])
    long["Ano"] = long["Ano"].astype(str)
    if indice:
        long["Texto"] = long["V"].map(lambda v: f"{v:.0f}")
        cor = alt.Color("V:Q", title="Índice", scale=alt.Scale(scheme="blueorange", domainMid=100, reverse=True))
        tip = [alt.Tooltip("Ano:N"), alt.Tooltip("Mês:N"), alt.Tooltip("Texto:N", title="Índice (média do ano = 100)")]
    else:
        div, un = _escalar(long["V"])
        long["Texto"] = long["V"].map(fmt_brl)
        long["V"] = long["V"] / div
        cor = alt.Color("V:Q", title=un, scale=alt.Scale(scheme="blues"))
        tip = [alt.Tooltip("Ano:N"), alt.Tooltip("Mês:N"), alt.Tooltip("Texto:N", title="Valor")]
    base = alt.Chart(long).encode(x=alt.X("Mês:N", sort=MESES_ABREV, title=None),
                                  y=alt.Y("Ano:N", title=None, sort="descending"))
    rect = base.mark_rect().encode(color=cor, tooltip=tip)
    h = max(260, 24 * long["Ano"].nunique())
    if not indice:
        return rect.properties(height=h)
    texto = base.mark_text(fontSize=11).encode(
        text="Texto:N", color=alt.condition("abs(datum.V - 100) > 12", alt.value("white"), alt.value("black")))
    return (rect + texto).properties(height=h)


def barras_h(d: pd.DataFrame, cat: str, val: str, tooltip: list, titulo_eixo: str, cor: str = AZUL,
             altura: int | None = None) -> alt.Chart:
    return alt.Chart(d).mark_bar(color=cor).encode(
        y=alt.Y(f"{cat}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X(f"{val}:Q", axis=eixo_valor(titulo_eixo)), tooltip=tooltip,
    ).properties(height=altura or max(220, 24 * len(d)))


def barras_variacao(d: pd.DataFrame, cat: str, val: str, tooltip: list, titulo_eixo: str,
                    altura: int | None = None) -> alt.Chart:
    """Barras horizontais divergentes (azul = alta, laranja = queda)."""
    return alt.Chart(d).mark_bar().encode(
        y=alt.Y(f"{cat}:N", sort=alt.EncodingSortField(val, order="descending"), title=None),
        x=alt.X(f"{val}:Q", axis=eixo_valor(titulo_eixo)),
        color=alt.condition(alt.datum[val] >= 0, alt.value(POSITIVO), alt.value(NEGATIVO)),
        tooltip=tooltip,
    ).properties(height=altura or max(220, 24 * len(d)))


def composicao_100(d: pd.DataFrame, chave: str = "Familia") -> alt.Chart:
    d = d.copy()
    d["Ano"] = d["Ano"].astype(str)
    d["Total"] = d["Valor"].map(fmt_brl)
    d["Part"] = d["Participação"].map(fmt_pct)
    return alt.Chart(d).mark_bar().encode(
        x=alt.X("Ano:N", title=None),
        y=alt.Y("Participação:Q", stack="normalize", axis=alt.Axis(format="%", title="Composição")),
        color=alt.Color(f"{chave}:N", scale=_COR_FAMILIA, title="Família"),
        order=alt.Order(f"{chave}:N", sort="ascending"),
        tooltip=["Ano:N", alt.Tooltip(f"{chave}:N", title="Família"), "Total:N",
                 alt.Tooltip("Part:N", title="Participação")],
    ).properties(height=340)


def pareto(d: pd.DataFrame, chave: str = "Tributo", limite: int = 25) -> alt.Chart:
    d = d.head(limite).copy()
    d[chave] = d[chave].str.title()
    div, un = _escalar(d["Valor"])
    d["V"] = d["Valor"] / div
    d["Total"] = d["Valor"].map(fmt_brl)
    d["Part"] = d["Participação"].map(fmt_pct)
    d["Acum"] = d["Acumulado"].map(fmt_pct)
    x = alt.X(f"{chave}:N", sort=list(d[chave]), title=None, axis=alt.Axis(labelAngle=-60, labelLimit=180))
    barras = alt.Chart(d).mark_bar().encode(
        x=x, y=alt.Y("V:Q", axis=eixo_valor(un)),
        color=alt.Color("Classe:N", title="Classe", scale=alt.Scale(
            domain=["A", "B", "C"], range=[AZUL, "#56B4E9", CINZA])),
        tooltip=[chave + ":N", "Total:N", alt.Tooltip("Part:N", title="Participação"),
                 alt.Tooltip("Acum:N", title="Acumulado"), "Classe:N"])
    linha = alt.Chart(d).mark_line(color=LARANJA, point=True).encode(
        x=x, y=alt.Y("Acumulado:Q", scale=alt.Scale(domain=[0, 100]),
                     axis=alt.Axis(title="% acumulado", labelExpr=_FMT_PCT)),
        tooltip=[chave + ":N", alt.Tooltip("Acum:N", title="Acumulado")])
    return alt.layer(barras, linha).resolve_scale(y="independent").properties(height=380)


def cascata(d: pd.DataFrame) -> alt.Chart:
    div, un = _escalar(pd.concat([d["Inicio"], d["Fim"]]))
    d = d.copy()
    for c in ("Inicio", "Fim"):
        d[c + "_v"] = d[c] / div
    d["Variação"] = d["Delta"].map(fmt_brl)
    ordem = list(d["Etapa"])
    cor = alt.Color("Tipo:N", title=None, legend=None, scale=alt.Scale(
        domain=["Total", "Aumento", "Queda"], range=[CINZA, POSITIVO, NEGATIVO]))
    return alt.Chart(d).mark_bar().encode(
        x=alt.X("Etapa:N", sort=ordem, title=None, axis=alt.Axis(labelAngle=-40, labelLimit=170)),
        y=alt.Y("Inicio_v:Q", axis=eixo_valor(un)), y2="Fim_v:Q", color=cor,
        tooltip=[alt.Tooltip("Etapa:N"), alt.Tooltip("Variação:N", title="Valor / variação")],
    ).properties(height=380)


def linhas_comparador(d: pd.DataFrame, cor: str, titulo_eixo: str, legenda: str = "Série") -> alt.Chart:
    """d: colunas x (data), y, mes (texto), rotulo (tooltip) e a coluna `cor`."""
    return alt.Chart(d).mark_line(point=True).encode(
        x=alt.X("x:T", title=None, axis=alt.Axis(format="%m/%Y")),
        y=alt.Y("y:Q", axis=eixo_valor(titulo_eixo)),
        color=alt.Color(f"{cor}:N", title=legenda, scale=alt.Scale(range=[AZUL, LARANJA])),
        tooltip=[alt.Tooltip(f"{cor}:N", title=legenda), alt.Tooltip("mes:N", title="Mês"), alt.Tooltip("rotulo:N", title="Valor")],
    ).properties(height=320)
