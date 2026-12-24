"""Construtores de gráficos Plotly (sem Streamlit): recebem DataFrames prontos.

Roteiro:
  1. Paleta Okabe-Ito e layout comum.
  2. Um construtor por visual: órgãos, faixas, cargos, regime,
     ativos x inativos e evolução mensal.

Regras visuais (docs/narrativa.md): barras com eixo em zero, rótulo direto no
fim da barra, destaque azul em UM elemento, resto em cinza; tooltips com n,
média, mediana e massa; nunca vermelho/verde como único diferencial.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from services import indicadores as ind

# Paleta Okabe-Ito (docs/narrativa.md, seção 3).
COR_DESTAQUE = "#0072B2"   # azul: o elemento que responde à pergunta
COR_CONTEXTO = "#9AA5B1"   # cinza-azulado: demais elementos
COR_CONTEXTO_CLARO = "#CBD2D9"  # "Outros"
COR_INATIVOS = "#D55E00"   # laranja-escuro: inativos
COR_ALERTA = "#E69F00"     # âmbar: só para avisos
COR_TEXTO = "#1F2933"


def _layout(fig: go.Figure, altura: int, titulo_x: str | None = None,
            titulo_y: str | None = None) -> go.Figure:
    """Aplica o layout comum: fundo limpo, fonte legível, margens enxutas."""
    fig.update_layout(
        height=altura, margin=dict(l=10, r=30, t=20, b=10),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(color=COR_TEXTO, size=13), showlegend=False,
        xaxis_title=titulo_x, yaxis_title=titulo_y,
        separators=",.",  # decimal vírgula, milhar ponto (pt-BR)
    )
    # Números e nomes dos eixos em tom escuro (o padrão do Plotly é cinza claro).
    fig.update_xaxes(tickfont=dict(color=COR_TEXTO), title_font=dict(color=COR_TEXTO))
    fig.update_yaxes(tickfont=dict(color=COR_TEXTO), title_font=dict(color=COR_TEXTO))
    return fig


def fig_orgaos(df: pd.DataFrame) -> go.Figure:
    """Barras horizontais por massa (top 10 + Outros).

    Espera colunas: rotulo, soma, n_servidores, pct (% da massa total) e,
    opcional, destaque (bool). Sem destaque, a primeira linha (maior órgão)
    fica em azul; com destaque, só os órgãos marcados ficam em azul.
    'Outros' em cinza claro.
    """
    destaque = (df["destaque"].tolist() if "destaque" in df.columns and df["destaque"].any()
                else [i == 0 for i in range(len(df))])
    cores = [COR_CONTEXTO_CLARO if r == "Outros" else COR_DESTAQUE if dst else COR_CONTEXTO
             for r, dst in zip(df["rotulo"], destaque)]
    fig = go.Figure(go.Bar(
        x=df["soma"], y=df["rotulo"], orientation="h", marker_color=cores,
        text=[f"{ind.formatar_brl_compacto(s)} ({ind.formatar_pct(p)})"
              for s, p in zip(df["soma"], df["pct"])],
        textposition="outside", cliponaxis=False,
        customdata=df[["n_servidores", "pct"]].to_numpy(),
        hovertemplate=("<b>%{y}</b><br>Massa bruta: R$ %{x:,.0f}<br>"
                       "Servidores: %{customdata[0]:,.0f}<br>"
                       "% da massa: %{customdata[1]:.1f}<extra></extra>"),
    ))
    fig.update_yaxes(autorange="reversed")  # maior no topo
    fig.update_xaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(df["soma"].max()) * 1.35])
    return _layout(fig, max(430, 36 * len(df) + 40))


def fig_faixas(df: pd.DataFrame, media: float, mediana: float,
               p10, p90) -> go.Figure:
    """Barras de servidores por faixa (ordem natural) + linhas de média e mediana.

    df: colunas faixa (ordenada), n. A faixa com mais servidores fica em azul.
    As linhas verticais usam `posicao_na_faixa` para cair no ponto certo do eixo.
    """
    total = df["n"].sum()
    pct = df["n"] / total * 100 if total else df["n"] * 0
    cores = [COR_DESTAQUE if n == df["n"].max() else COR_CONTEXTO for n in df["n"]]
    hover_extra = (f"P10: {ind.formatar_brl(p10, 0)}<br>P90: {ind.formatar_brl(p90, 0)}"
                   if not ind._vazio(p10) else "P10/P90 indisponíveis")
    fig = go.Figure(go.Bar(
        x=df["faixa"].astype(str), y=df["n"], marker_color=cores,
        text=[f"{ind.formatar_inteiro(n)}<br>{ind.formatar_pct(p)}" for n, p in zip(df["n"], pct)],
        textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>Servidores: %{y:,.0f}<br>" + hover_extra + "<extra></extra>",
    ))
    # Linhas verticais de mediana (esquerda) e média (direita) com rótulo direto.
    for valor, nome, lado, cor in [(mediana, "Mediana", "right", COR_TEXTO),
                                   (media, "Média", "left", COR_INATIVOS)]:
        if ind._vazio(valor):
            continue
        x = ind.posicao_na_faixa(valor)
        fig.add_shape(type="line", x0=x, x1=x, xref="x", y0=0, y1=1, yref="paper",
                      line=dict(color=cor, width=2, dash="dash"))
        fig.add_annotation(x=x, y=1.0, xref="x", yref="paper", showarrow=False,
                           text=f"{nome}: {ind.formatar_brl(valor, 0)}",
                           xanchor="right" if lado == "right" else "left",
                           font=dict(color=cor, size=12))
    fig.update_yaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(df["n"].max()) * 1.3])
    return _layout(fig, 400, titulo_x="Faixa de remuneração bruta (R$ por mês)")


def fig_cargos(df: pd.DataFrame) -> go.Figure:
    """Barras horizontais por mediana (top 10), com n no rótulo.

    Espera colunas: cargo, n, mediana, media. Top 1 em azul.
    """
    cores = [COR_DESTAQUE if i == 0 else COR_CONTEXTO for i in range(len(df))]
    fig = go.Figure(go.Bar(
        x=df["mediana"], y=[ind.truncar(c, 45) for c in df["cargo"]], orientation="h",
        marker_color=cores,
        text=[f"{ind.formatar_brl(m, 0)} (n={ind.formatar_inteiro(n)})"
              for m, n in zip(df["mediana"], df["n"])],
        textposition="outside", cliponaxis=False,
        customdata=df[["n", "media"]].to_numpy(),
        hovertemplate=("<b>%{y}</b><br>Mediana: R$ %{x:,.0f}<br>Média: R$ %{customdata[1]:,.0f}"
                       "<br>Servidores: %{customdata[0]:,.0f}<extra></extra>"),
    ))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(df["mediana"].max()) * 1.4])
    return _layout(fig, 430)


def fig_regime(df: pd.DataFrame) -> go.Figure:
    """Barras horizontais agrupadas: % dos servidores x % da massa por regime.

    Espera colunas: regime, pct_n, pct_massa. Cinza = servidores, azul = massa.
    A legenda é necessária aqui (duas séries).
    """
    fig = go.Figure()
    fig.add_bar(y=df["regime"], x=df["pct_n"], name="% dos servidores", orientation="h",
                marker_color=COR_CONTEXTO, text=[ind.formatar_pct(v) for v in df["pct_n"]],
                textposition="outside", cliponaxis=False)
    fig.add_bar(y=df["regime"], x=df["pct_massa"], name="% da massa bruta", orientation="h",
                marker_color=COR_DESTAQUE, text=[ind.formatar_pct(v) for v in df["pct_massa"]],
                textposition="outside", cliponaxis=False)
    fig.update_layout(barmode="group")
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(max(df["pct_n"].max(), df["pct_massa"].max())) * 1.25])
    _layout(fig, 360)
    fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.1, x=0))
    return fig


def fig_ativos_inativos(df: pd.DataFrame) -> go.Figure:
    """Duas barras (média e mediana) lado a lado por tipo, no MESMO mês.

    Espera colunas: tipo ('ativos'/'inativos'), media, mediana.
    """
    fig = go.Figure()
    for _, r in df.iterrows():
        cor = COR_DESTAQUE if r["tipo"] == "ativos" else COR_INATIVOS
        fig.add_bar(name=r["tipo"].capitalize(), x=["Média", "Mediana"],
                    y=[r["media"], r["mediana"]], marker_color=cor,
                    text=[ind.formatar_brl(r["media"], 0), ind.formatar_brl(r["mediana"], 0)],
                    textposition="outside", cliponaxis=False)
    fig.update_layout(barmode="group")
    fig.update_yaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(df[["media", "mediana"]].max().max()) * 1.25])
    _layout(fig, 360, titulo_y="Remuneração bruta (R$)")
    fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.1, x=0))
    return fig


def fig_contagem(df: pd.DataFrame, cor: str = COR_INATIVOS) -> go.Figure:
    """Barras horizontais de contagem de pessoas (maior no topo).

    Espera colunas: rotulo, n, pct (% do total de pessoas) e destaque (bool).
    Destacados na cor `cor`; demais em cinza; 'Outros' em cinza claro.
    """
    cores = [COR_CONTEXTO_CLARO if r.startswith("Outros") else cor if dst else COR_CONTEXTO
             for r, dst in zip(df["rotulo"], df["destaque"])]
    fig = go.Figure(go.Bar(
        x=df["n"], y=df["rotulo"], orientation="h", marker_color=cores,
        text=[f"{ind.formatar_inteiro(n)} ({ind.formatar_pct(p)})" for n, p in zip(df["n"], df["pct"])],
        textposition="outside", cliponaxis=False,
        customdata=df[["pct"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>Pessoas: %{x:,.0f}<br>% do total: %{customdata[0]:.1f}<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, float(df["n"].max()) * 1.45])
    return _layout(fig, max(300, 36 * len(df) + 40))


def fig_evolucao(df: pd.DataFrame, cor: str = COR_DESTAQUE) -> go.Figure:
    """Barras de massa bruta por mês, com eixo em zero.

    df: índice = todos os meses do intervalo (inclusive os que faltam), colunas
    soma (NaN = sem dados), n_servidores. Mês sem dados ganha rótulo 'sem dados'
    em vez de barra (não se inventa valor).
    """
    rotulos = [ind.formatar_mes(m) for m in df.index]
    # soma vazia com n presente = massa oculta (n<10); n vazio = mês sem dados.
    textos = [ind.formatar_brl_compacto(v) if not ind._vazio(v)
              else ("oculto (n<10)" if not ind._vazio(n) else "sem dados")
              for v, n in zip(df["soma"], df["n_servidores"])]
    y = [0 if ind._vazio(v) else v for v in df["soma"]]
    fig = go.Figure(go.Bar(
        x=rotulos, y=y, marker_color=cor, text=textos, textposition="outside",
        cliponaxis=False,
        customdata=df[["n_servidores"]].to_numpy(),
        hovertemplate="<b>%{x}</b><br>Massa bruta: R$ %{y:,.0f}<br>Servidores: %{customdata[0]:,.0f}<extra></extra>",
    ))
    topo = float(pd.Series(y).max()) if len(y) else 1.0
    fig.update_yaxes(rangemode="tozero", showticklabels=False, showgrid=False,
                     range=[0, topo * 1.2 if topo else 1])
    return _layout(fig, 340)
