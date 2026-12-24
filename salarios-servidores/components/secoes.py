"""Seções do dashboard: cada função desenha UMA parte da página.

Roteiro (ordem de leitura da página, docs/narrativa.md):
  1. Avisos fixos (lacuna de dados, remuneração bruta).
  2. KPIs (4 cards).
  3. Órgãos -> Faixas -> Cargos -> Regime -> Ativos x inativos -> Evolução -> Tabela.
  4. Rodapé e metodologia.

Convenções:
  - As funções recebem dados já carregados e os filtros; os cálculos ficam em
    services/indicadores.py e os gráficos em components/graficos.py.
  - Todo texto com 'R$' passa por `escapar_md` (senão o Markdown trata '$...$' como fórmula).
  - Cada seção diz, em uma legenda, quais filtros a afetam (ou que não a afetam).
  - Máximo de 8 visuais: órgãos, faixas, cargos, regime, ativos x inativos,
    evolução, tabela (7) + os 4 cards de KPI contam como bloco de números.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components import graficos
from services import indicadores as ind

esc = ind.escapar_md
OCULTO = "oculto (n<10)"  # mesmo rótulo em cards e tabela para valor suprimido

TEXTO_BRUTA = ("Valores em **remuneração bruta**: não é salário líquido. "
               "Descontos (impostos, previdência) não estão na base.")
TEXTO_MEDIA_MEDIANA = (
    "A **mediana** é o valor do servidor \"do meio\": metade ganha menos, metade ganha mais. "
    "A **média** é puxada por poucos valores muito altos. Quando a média é maior que a mediana, "
    "há remunerações altas que elevam o resultado. P10/P90: 10% ganham menos que o P10; "
    "10% ganham mais que o P90."
)
TEXTO_PRIVACIDADE = ("Apresentamos somente dados agregados; grupos com menos de 10 servidores "
                     "não exibem massa, média nem mediana.")


def _nota_filtro(texto: str) -> None:
    """Legenda que informa ao gestor quais filtros valem (ou não) para o gráfico."""
    st.caption(esc("Filtros: " + texto))


def _titulo(texto: str) -> None:
    """Título-conclusão da seção (já com valores calculados)."""
    st.subheader(esc(texto), anchor=False)


# ---------------------------------------------------------------------------
# 1. Avisos
# ---------------------------------------------------------------------------

# Fatos da FONTE (portal), não dos agregados: revisar se o portal publicar mais.
ANO_SEM_DADOS = 2025
ULTIMO_MES_ANTES_DA_LACUNA = "jun/2023"


def _periodo(dados: dict) -> str:
    """'ativos de jul a out/2026 e inativos apenas de jul/2026', calculado dos dados."""
    partes = []
    for tipo, g in dados["mes_tipo"].groupby("tipo"):
        ini, fim = g["mes"].min(), g["mes"].max()
        partes.append(f"{tipo} apenas de {ind.formatar_mes(ini)}" if ini == fim
                      else f"{tipo} de {ind.formatar_mes(ini)} a {ind.formatar_mes(fim)}")
    return " e ".join(partes)


def aviso_lacuna(dados: dict) -> None:
    """Faixa âmbar fixa no topo (não recolhível), exigida pelo docs/narrativa.md."""
    meses = dados["mes_tipo"]["mes"]
    primeiro = meses.min()
    texto = f"Dados disponíveis: {_periodo(dados)}. "
    if ANO_SEM_DADOS not in set(meses.dt.year):
        texto += (f"**Não há dados de {ANO_SEM_DADOS} publicados** no portal para este "
                  f"conjunto, por isso não é possível comparar {ANO_SEM_DADOS} com "
                  f"{primeiro.year}. ")
    texto += f"Também não há nada entre {ULTIMO_MES_ANTES_DA_LACUNA} e {ind.formatar_mes(primeiro)}."
    st.warning(texto, icon=":material/warning:")


# ---------------------------------------------------------------------------
# 2. KPIs
# ---------------------------------------------------------------------------

def secao_kpis(serie: pd.DataFrame, escopo: str, f: ind.Filtros,
               qualidade: pd.DataFrame) -> None:
    """Quatro cards: servidores, massa, média e mediana do mês de referência."""
    linha = serie.loc[f.mes]
    n, soma = linha["n_servidores"], linha["soma"]
    # n < 10: média e mediana ocultas (regra global 4).
    # Oculto = n<10 ou escopo que inclui grupo com massa oculta (soma NaN).
    pequeno = n < ind.N_MINIMO or ind._vazio(soma)
    media = float("nan") if pequeno else linha["media"]
    mediana = float("nan") if pequeno else linha["mediana"]

    _titulo(ind.titulo_kpis(n, soma, f.mes, f.tipo))
    st.caption(esc(f"Mês de referência: {ind.formatar_mes(f.mes)} | Escopo: {escopo}"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Servidores (vínculos)", esc(ind.formatar_inteiro(n)), border=True,
              help=esc("Contagem de linhas (vínculos) no mês, situação e filtros. "
                       "Quem tem dois vínculos conta duas vezes."))
    c2.metric("Massa bruta mensal",
              OCULTO if pequeno else esc(ind.formatar_brl_compacto(soma)), border=True,
              help=esc("Soma da remuneração bruta no mês. Não é custo total do Estado: "
                       "sem encargos, sem líquido, só o que o portal publica."))
    c3.metric("Remuneração bruta média", esc(ind.formatar_brl(media)) if not pequeno else OCULTO,
              border=True,
              help=esc("Soma dos valores válidos dividida pela contagem de válidos. "
                       + TEXTO_MEDIA_MEDIANA))
    c4.metric("Remuneração bruta mediana",
              esc(ind.formatar_brl(mediana)) if not pequeno else OCULTO, border=True,
              help=esc("Valor do servidor \"do meio\" (percentil 50). "
                       + TEXTO_MEDIA_MEDIANA))

    # Nota média x mediana (cauda longa) sempre ao lado dos cards.
    nota = None if pequeno else ind.nota_media_mediana(media, mediana)
    if nota:
        st.caption(esc(f"Atenção: {nota} (média {ind.formatar_brl(media, 0)} contra "
                       f"mediana {ind.formatar_brl(mediana, 0)})."))
    if f.orgaos or f.regimes:  # só nesses escopos a mediana pode faltar
        st.caption("Com filtro de órgão/regime a mediana só aparece para um único grupo "
                   "(a mediana de vários grupos não se calcula a partir de agregados).")
    st.caption(esc(TEXTO_BRUTA))

    # KPI 11: qualidade da base (% sem valor informado) do arquivo do mês/tipo.
    q = qualidade[(qualidade["mes"] == f.mes.strftime("%Y-%m")) & (qualidade["tipo"] == f.tipo)]
    if not q.empty:
        r = q.iloc[0]
        pct = ind.pct_sem_valor(r["linhas_lidas"], r["duplicadas"], r["sem_valor"])
        status = ind.classificar_sem_valor(pct)
        st.caption(esc(f"Qualidade da base: {ind.formatar_pct(pct, 3)} das linhas sem valor "
                       f"informado ({status}); {ind.formatar_inteiro(r['duplicadas'])} duplicatas "
                       "exatas removidas."))


# ---------------------------------------------------------------------------
# 3. Seções analíticas
# ---------------------------------------------------------------------------

def _massa_total(dados: dict, f: ind.Filtros) -> float:
    """Massa bruta total do tipo/mês (agg_mes_tipo): base dos percentuais."""
    t = dados["mes_tipo"]
    return float(t.loc[(t["tipo"] == f.tipo) & (t["mes"] == f.mes), "soma"].sum())


def secao_orgaos(dados: dict, f: ind.Filtros) -> None:
    """Onde está o dinheiro: top 10 órgãos por massa + 'Outros'."""
    d = dados["orgao"]
    d = d[(d["tipo"] == f.tipo) & (d["mes"] == f.mes)]
    if d.empty:
        st.info("Sem dados de órgãos para o tipo e mês selecionados.")
        return
    total = _massa_total(dados, f)  # total real (agg_mes_tipo), inclui órgãos com n<10
    d = d.dropna(subset=["soma"])  # órgãos com n<10 têm soma oculta
    d = d.assign(pct=d["soma"] / total * 100)
    top = ind.top_n_com_outros(d, "orgao", "soma", 10)
    # 'Outros' = total real - top 10 (inclui a massa oculta, que só é segura agregada:
    # a supressão complementar garante 2+ grupos e 10+ pessoas no conjunto oculto).
    t = dados["mes_tipo"]
    n_total = int(t.loc[(t["tipo"] == f.tipo) & (t["mes"] == f.mes), "n_servidores"].sum())
    resto = top["orgao"] == "Outros"
    soma_resto = total - top.loc[~resto, "soma"].sum()
    n_resto = n_total - top.loc[~resto, "n_servidores"].sum()
    if resto.any():
        top.loc[resto, ["soma", "n_servidores"]] = [soma_resto, n_resto]
    elif n_resto > 0:
        top = pd.concat([top, pd.DataFrame([{"orgao": "Outros", "soma": soma_resto,
                                             "n_servidores": n_resto}])], ignore_index=True)
    top["pct"] = top["soma"] / total * 100
    top["rotulo"] = [r if r == "Outros" else ind.rotulo_orgao(r) for r in top["orgao"]]
    # Maior órgão (linha 0) e soma dos 10 maiores (todas menos 'Outros').
    pct_top = top.iloc[0]["pct"]
    pct_top10 = top.loc[top["orgao"] != "Outros", "pct"].sum()
    _titulo(ind.titulo_orgaos(top.iloc[0]["rotulo"], pct_top, pct_top10))
    st.plotly_chart(graficos.fig_orgaos(top), width="stretch")
    if pct_top > ind.LIMIAR_CONCENTRACAO_ORGAO:
        st.caption(esc(f"Concentração: um órgão passa de {ind.formatar_pct(ind.LIMIAR_CONCENTRACAO_ORGAO, 0)} "
                       "da massa (limiar proposto, não aprovado)."))
    st.caption(esc("A massa reflete o tamanho do órgão; não indica quem é mais bem ou mal pago. "
                   "Órgãos com massa oculta (menos de 10 servidores) entram só em 'Outros'."))
    _nota_filtro(f"usa tipo ({f.tipo}) e mês ({ind.formatar_mes(f.mes)}); "
                 "NÃO é afetado pelos filtros de órgão e regime (ranking sempre sobre todos os órgãos).")


def secao_faixas(dados: dict, f: ind.Filtros) -> None:
    """Distribuição por faixa, com média, mediana, P10 e P90 do total do tipo/mês."""
    fx = dados["faixa"]
    fx = fx[(fx["tipo"] == f.tipo) & (fx["mes"] == f.mes)].sort_values("faixa")
    t = dados["mes_tipo"]
    t = t[(t["tipo"] == f.tipo) & (t["mes"] == f.mes)]
    if fx.empty or t.empty or fx["n"].sum() == 0:
        st.info("Sem dados de faixas para o tipo e mês selecionados.")
        return
    r = t.iloc[0]
    _, teto, pct_ate = ind.limite_superior_mediana(fx)
    _titulo(ind.titulo_faixas(pct_ate, teto, r["p90"]))
    st.plotly_chart(graficos.fig_faixas(fx, r["media"], r["mediana"], r["p10"], r["p90"]),
                    width="stretch")
    razao = ind.razao_p90_p10(r["p90"], r["p10"])
    razao_txt = "n/d" if razao is None else ind._sep_br(f"{razao:.1f}") + "x"
    texto = (f"P10 {ind.formatar_brl(r['p10'], 0)} | P90 {ind.formatar_brl(r['p90'], 0)} | "
             f"razão P90/P10: {razao_txt}")
    if razao and razao > ind.LIMIAR_RAZAO_P90_P10:
        texto += (f" (acima de {ind._sep_br(f'{ind.LIMIAR_RAZAO_P90_P10:.0f}')}x: "
                  "alta desigualdade entre base e topo; pode refletir o mix de carreiras, limiar proposto)")
    st.caption(esc(texto))
    topo = fx.loc[fx["faixa"] == "20k+", "n"].sum() / fx["n"].sum() * 100
    if topo > ind.LIMIAR_FAIXA_TOPO:
        st.caption(esc(f"A faixa 20k+ reúne {ind.formatar_pct(topo)} dos servidores "
                       "(acima do limiar proposto de 10%, a revisar)."))
    st.caption("Faixas nominais, sem correção de inflação. Valores zerados ou nulos ficam fora.")
    _nota_filtro(f"usa tipo e mês; NÃO é afetado por órgão e regime "
                 "(o agregado de faixas não tem essas dimensões).")


def secao_cargos(dados: dict, f: ind.Filtros) -> None:
    """Cargos com maior mediana (n >= 30) e cargo mais numeroso."""
    c = dados["cargo"]
    c = c[(c["tipo"] == f.tipo) & (c["mes"] == f.mes)]
    elegiveis = c[c["n"] >= ind.N_MINIMO_CARGO_RANKING]
    if c.empty or elegiveis.empty:
        st.info("Sem cargos com base suficiente (n mínimo 30) para o tipo e mês selecionados.")
        return
    top = elegiveis.sort_values("mediana", ascending=False).head(10)
    mais_numeroso = c.sort_values("n", ascending=False).iloc[0]["cargo"]
    _titulo(ind.titulo_cargos(top.iloc[0]["cargo"], top.iloc[0]["mediana"], mais_numeroso))
    st.plotly_chart(graficos.fig_cargos(top), width="stretch")
    st.caption(esc(f"Só cargos com {ind.N_MINIMO_CARGO_RANKING} ou mais servidores entram no ranking; "
                   "o valor mostrado é a mediana da remuneração bruta, sem ajuste por carga horária."))
    _nota_filtro("usa tipo e mês; NÃO é afetado por órgão e regime (agregado só por cargo).")


def secao_regime(dados: dict, f: ind.Filtros) -> None:
    """% dos servidores x % da massa por regime de trabalho."""
    r = dados["regime"]
    r = r[(r["tipo"] == f.tipo) & (r["mes"] == f.mes)]
    if r.empty:
        st.info("Sem dados de regime para o tipo e mês selecionados.")
        return
    total = _massa_total(dados, f)
    r = ind.agrupar_pequenos(r[["regime", "n_servidores", "soma"]], "regime", total_soma=total)
    r["pct_n"] = r["n_servidores"] / r["n_servidores"].sum() * 100
    r["pct_massa"] = r["soma"] / total * 100
    r = r.sort_values("n_servidores", ascending=False)
    topo = r.iloc[0]
    _titulo(ind.titulo_regime(topo["regime"], topo["pct_n"], topo["pct_massa"]))
    st.plotly_chart(graficos.fig_regime(r), width="stretch")
    _nota_filtro("usa tipo e mês; NÃO é afetado por órgão e regime "
                 "(o gráfico sempre mostra todos os regimes para comparar o conjunto).")


def secao_ativos_inativos(dados: dict, f: ind.Filtros) -> None:
    """Compara média e mediana de ativos e inativos no MESMO mês (único disponível)."""
    t = dados["mes_tipo"]
    por_tipo = t.groupby("mes")["tipo"].nunique()
    comuns = por_tipo[por_tipo >= 2].index
    if len(comuns) == 0:
        st.info("Não há mês com ativos e inativos ao mesmo tempo.")
        return
    mes = comuns.max()
    d = t[t["mes"] == mes].set_index("tipo")
    n_in, n_at = d.loc["inativos", "n_servidores"], d.loc["ativos", "n_servidores"]
    _titulo(ind.titulo_ativos_inativos(n_in / (n_in + n_at) * 100,
                                       d.loc["inativos", "soma"], mes))
    st.caption(esc(f"Inativos (aposentados e pensionistas) existem só em {ind.formatar_mes(mes)}; "
                   "a comparação é feita nesse mês, sem série ou variação."))
    st.plotly_chart(graficos.fig_ativos_inativos(d.reset_index()), width="stretch")
    _nota_filtro("sempre mostra os dois tipos no mês comum; NÃO é afetado pelos filtros "
                 "(os tipos são rotulados e nunca somados).")


def secao_evolucao(serie: pd.DataFrame, escopo: str, f: ind.Filtros) -> None:
    """Massa bruta por mês e variação mês a mês (só entre meses contíguos)."""
    s = serie.sort_index()
    if len(s) < 2:
        _titulo(f"Evolução mensal indisponível para {f.tipo}")
        st.info(f"Há apenas {len(s)} mês de dados para {f.tipo} neste escopo: "
                "não há série nem variação mês a mês.")
        if len(s) == 1:
            st.plotly_chart(graficos.fig_evolucao(
                s[["soma", "n_servidores"]],
                graficos.COR_INATIVOS if f.tipo == "inativos" else graficos.COR_DESTAQUE),
                width="stretch")
        _nota_filtro(f"usa tipo, órgão ou regime ({escopo}); ignora o filtro de mês.")
        return
    # Reindexa por todos os meses do intervalo: mês faltante vira barra 'sem dados'.
    todos = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    s_full = s.reindex(todos)
    contiguo = all(ind.meses_contiguos(a, b) for a, b in zip(s.index[:-1], s.index[1:]))
    _titulo(ind.titulo_evolucao(s.index[0], s.index[-1], s["soma"].iloc[0],
                                s["soma"].iloc[-1], contiguo))
    st.plotly_chart(graficos.fig_evolucao(s_full[["soma", "n_servidores"]]), width="stretch")

    # Variação m/m de massa e de n, com status pelos limiares propostos.
    v_massa = ind.variacao_mes_a_mes(s["soma"])
    v_n = ind.variacao_mes_a_mes(s["n_servidores"])
    linhas = []
    for mes in s.index:
        sm = ind.classificar_limiar(v_massa[mes], ind.LIMIAR_VAR_MASSA)
        sn = ind.classificar_limiar(v_n[mes], ind.LIMIAR_VAR_N)
        linhas.append(f"- **{ind.formatar_mes(mes)}**: massa {ind.formatar_pct(v_massa[mes], 2, True)} "
                      f"({sm}); servidores {ind.formatar_pct(v_n[mes], 2, True)} ({sn})")
    st.markdown(esc("Variação sobre o mês anterior (n/d = sem mês anterior contíguo):\n"
                    + "\n".join(linhas)))
    st.caption(f"Descreve só a variação entre meses; {len(s)} meses não definem tendência. "
               "Status segue limiares propostos pelo analista (não aprovados).")
    _nota_filtro(f"usa tipo, órgão ou regime ({escopo}); ignora o filtro de mês "
                 "(a série mostra todos os meses do tipo).")


def _ou_oculto(formatar, valor, casas: int) -> str:
    """Formata o valor; vazio (grupo com n<10 ou mediana não somável) vira 'n<10'/'n/d'."""
    return OCULTO if ind._vazio(valor) else formatar(valor, casas)


def secao_tabela(dados: dict, f: ind.Filtros) -> None:
    """Detalhe por órgão (drill-down) com exportação CSV agregada."""
    d = dados["orgao"]
    d = d[(d["tipo"] == f.tipo) & (d["mes"] == f.mes)]
    if d.empty:
        st.info("Sem dados de órgãos para o tipo e mês selecionados.")
        return
    total = _massa_total(dados, f)
    # soma já vem mascarada (NaN) da carga para n<10; pct_massa herda o NaN.
    d = ind.mascarar_n_minimo(d)
    d = d.assign(pct_massa=d["soma"] / total * 100)
    if f.orgaos:
        d = d[d["orgao"].isin(f.orgaos)]
    d = d.sort_values("soma", ascending=False)
    _titulo(f"Detalhe por órgão: {ind.formatar_inteiro(len(d))} órgãos em {ind.formatar_mes(f.mes)} ({f.tipo})")
    exibir = pd.DataFrame({
        "Órgão": d["orgao"],
        "Servidores": d["n_servidores"],
        "Média (R$)": [_ou_oculto(ind.formatar_brl, v, 2) for v in d["media"]],
        "Mediana (R$)": [_ou_oculto(ind.formatar_brl, v, 2) for v in d["mediana"]],
        "Massa bruta (R$)": [_ou_oculto(ind.formatar_brl, v, 2) for v in d["soma"]],
        "% da massa": [_ou_oculto(ind.formatar_pct, v, 1) for v in d["pct_massa"]],
    })
    st.dataframe(exibir, hide_index=True, width="stretch",
                 column_config={"Servidores": st.column_config.NumberColumn(format="localized")})
    csv = d.rename(columns={"orgao": "orgao", "n_servidores": "servidores",
                            "soma": "massa_bruta"})[["orgao", "servidores", "media", "mediana",
                                                     "massa_bruta", "pct_massa"]]
    st.download_button("Baixar CSV agregado", csv.to_csv(index=False, sep=";", decimal=",")
                       .encode("utf-8-sig"), file_name=f"orgaos_{f.tipo}_{f.mes:%Y-%m}.csv",
                       mime="text/csv", on_click="ignore")
    st.caption(esc("Massa, média e mediana ocultas para órgãos com menos de 10 servidores e, "
                   "quando preciso, para o menor órgão seguinte (impede descobrir o valor oculto "
                   "pela diferença com o total). "
                   "P10/P90 por órgão não existem nos agregados. Mediana de órgãos fundidos pela "
                   "normalização do nome aparece como n/d."))
    _nota_filtro("usa tipo, mês e órgão; o filtro de regime NÃO se aplica (sem cruzamento órgão x regime).")


# ---------------------------------------------------------------------------
# 4. Rodapé
# ---------------------------------------------------------------------------

def rodape(dados: dict, data_carga: str) -> None:
    """Fonte, período, data de carga, definição e metodologia dos indicadores."""
    st.divider()
    t = dados["mes_tipo"]
    periodo = ", ".join(
        f"{tipo}: {ind.formatar_mes(g['mes'].min())} a {ind.formatar_mes(g['mes'].max())}"
        for tipo, g in t.groupby("tipo"))
    st.caption(esc(f"Fonte: dados.sc.gov.br, remuneração de servidores. Período coberto: {periodo}. "
                   f"Dados processados em {data_carga}. Remuneração bruta = campo ValorBruto "
                   f"(sem descontos). {TEXTO_PRIVACIDADE}"))
    with st.expander("Metodologia e limitações"):
        st.markdown(esc(
            "- **Servidores**: contagem de vínculos (quem tem dois vínculos conta duas vezes).\n"
            "- **Massa bruta**: soma de ValorBruto válido no mês. Valores nulos, zero ou negativos ficam fora.\n"
            "- **Média**: soma / contagem de válidos. Nunca é média de médias.\n"
            "- **Mediana, P10, P90**: calculadas sobre os valores individuais na carga; "
            "com filtro de órgão/regime só a mediana de um único grupo é exibida.\n"
            "- **Razão P90/P10**: P90 dividido por P10.\n"
            "- **Variação m/m**: (mês / mês anterior - 1), só entre meses consecutivos.\n"
            "- **Faixas**: fechadas à esquerda e abertas à direita (3.000 entra em 3-5k); valores nominais.\n"
            "- **n mínimo**: grupos com menos de 10 servidores não exibem massa, média nem mediana; "
            "ranking de cargos exige 30.\n"
            "- **Nomes de órgão**: normalizados (prefixo de código padronizado) para unir ativos e inativos.\n"
            "- **Limitações**: sem dados de 2025; sem líquido nem descontos; sem composição por verba; "
            "inativos só em jul/2026; valores nominais, sem correção pela inflação (não há base de "
            "inflação carregada; fonte sugerida: IPCA/IBGE)."))
