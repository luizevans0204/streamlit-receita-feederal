"""Indicadores de arrecadação: funções puras (sem Streamlit), testáveis.

Entrada padrão: DataFrame longo de `services.arrecadacao.ler_csv` com as colunas
Ano, Mes, data (1º dia do mês), UF, Tributo, Familia e Valor (R$ nominais).
Comparações são sempre entre períodos equivalentes (nunca mês cheio vs. parcial).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from components.format import fmt_abrev, fmt_pct, fmt_periodo

QUEBRA_SERIE = pd.Timestamp("2013-01-01")  # receita previdenciária só entra de 2013 em diante

REGIOES = {
    "Norte": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MS", "MT"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}
UF_REGIAO = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs}


# --- básicos --------------------------------------------------------------
def variacao(atual: float | None, base: float | None) -> float | None:
    """Variação percentual (atual - base) / |base|. None se base ausente ou zero."""
    if atual is None or base is None or pd.isna(atual) or pd.isna(base) or base == 0:
        return None
    return float((atual - base) / abs(base) * 100)


def serie_mensal(df: pd.DataFrame) -> pd.Series:
    """Soma mensal indexada por data, com todos os meses do intervalo (NaN = sem dado)."""
    if df.empty:
        return pd.Series(dtype=float)
    s = df.groupby("data")["Valor"].sum()
    return s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="MS"))


def valor_mes(serie: pd.Series, data: pd.Timestamp) -> float:
    v = serie.get(pd.Timestamp(data), np.nan)
    return float(v) if pd.notna(v) else np.nan


def media_movel(serie: pd.Series, janela: int = 12) -> pd.Series:
    """Média móvel de `janela` meses; exige a janela completa."""
    return serie.rolling(janela, min_periods=janela).mean()


def yoy_serie(serie: pd.Series) -> pd.Series:
    """Variação % contra o mesmo mês do ano anterior (base <= 0 vira NaN)."""
    base = serie.shift(12)
    return (serie / base.where(base > 0) - 1) * 100


def ytd(df: pd.DataFrame, ano: int, mes: int) -> float:
    """Acumulado de janeiro até `mes` de `ano` (NaN se não houver linhas)."""
    m = (df["Ano"] == ano) & (df["Mes"] <= mes)
    return float(df.loc[m, "Valor"].sum()) if m.any() else np.nan


def soma_periodo(df: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp) -> float:
    m = df["data"].between(pd.Timestamp(ini), pd.Timestamp(fim))
    return float(df.loc[m, "Valor"].sum()) if m.any() else np.nan


def deslocar_ano(d: pd.Timestamp, anos: int = 1) -> pd.Timestamp:
    return pd.Timestamp(d) - pd.DateOffset(years=anos)


# --- concentração e participação ------------------------------------------
def participacao(df: pd.DataFrame, chave: str) -> pd.DataFrame:
    """Valor e participação (%) por `chave`, em ordem decrescente."""
    g = df.groupby(chave)["Valor"].sum().sort_values(ascending=False).rename("Valor").reset_index()
    total = g["Valor"].sum()
    g["Participação"] = g["Valor"] / total * 100 if total else np.nan
    return g


def hhi(valores: pd.Series | list[float]) -> float:
    """Índice Herfindahl-Hirschman (0 a 10.000): soma dos quadrados das participações (%)."""
    v = pd.Series(valores, dtype=float).clip(lower=0)
    total = v.sum()
    if total <= 0:
        return np.nan
    return float(((v / total * 100) ** 2).sum())


def concentracao(df: pd.DataFrame, chave: str = "UF", n: int = 5) -> dict:
    """Participação (%) das `n` maiores e HHI sobre `chave`."""
    p = participacao(df, chave)
    if p.empty or not p["Valor"].sum():
        return {"top_n": np.nan, "hhi": np.nan, "lideres": []}
    return {
        "top_n": float(p["Participação"].head(n).sum()),
        "hhi": hhi(p["Valor"]),
        "lideres": list(p[chave].head(n)),
    }


def classe_hhi(valor: float) -> str:
    if pd.isna(valor):
        return "n/d"
    return "baixa" if valor < 1500 else "moderada" if valor <= 2500 else "alta"


# --- comparativos e drivers -----------------------------------------------
def comparativo_grupos(df: pd.DataFrame, chave: str, ini: pd.Timestamp, fim: pd.Timestamp) -> pd.DataFrame:
    """Atual (ini..fim) vs. período equivalente do ano anterior, por `chave`.

    Colunas: chave, Atual, Anterior, Variação (%), Participação (%), Contribuição (p.p.).
    Contribuição = (Atual - Anterior) / total anterior geral * 100.
    """
    a = df[df["data"].between(ini, fim)].groupby(chave)["Valor"].sum()
    b = df[df["data"].between(deslocar_ano(ini), deslocar_ano(fim))].groupby(chave)["Valor"].sum()
    t = pd.concat([a.rename("Atual"), b.rename("Anterior")], axis=1).fillna(0.0)
    tot_a, tot_b = t["Atual"].sum(), t["Anterior"].sum()
    t["Variação (%)"] = [variacao(x, y) if y != 0 else np.nan for x, y in zip(t["Atual"], t["Anterior"])]
    t["Participação (%)"] = t["Atual"] / tot_a * 100 if tot_a else np.nan
    t["Contribuição (p.p.)"] = (t["Atual"] - t["Anterior"]) / abs(tot_b) * 100 if tot_b else np.nan
    return t.sort_values("Atual", ascending=False).rename_axis(chave).reset_index()


def cascata(comp: pd.DataFrame, chave: str, top: int = 8) -> pd.DataFrame:
    """Dados de waterfall: anterior -> contribuições (top por |delta| + 'Demais') -> atual."""
    c = comp.assign(Delta=comp["Atual"] - comp["Anterior"])
    c = c.reindex(c["Delta"].abs().sort_values(ascending=False).index)
    destaque, resto = c.head(top), c.iloc[top:]
    passos = [(str(r[chave]), float(r["Delta"])) for _, r in destaque.iterrows()]
    if len(resto):
        passos.append(("Demais", float(resto["Delta"].sum())))
    ini_total = float(comp["Anterior"].sum())
    linhas = [{"Etapa": "Período anterior", "Inicio": 0.0, "Fim": ini_total, "Delta": ini_total,
               "Tipo": "Total", "Ordem": 0}]
    acc = ini_total
    for i, (nome, d) in enumerate(passos, start=1):
        linhas.append({"Etapa": nome, "Inicio": acc, "Fim": acc + d, "Delta": d,
                       "Tipo": "Aumento" if d >= 0 else "Queda", "Ordem": i})
        acc += d
    linhas.append({"Etapa": "Período atual", "Inicio": 0.0, "Fim": acc, "Delta": acc,
                   "Tipo": "Total", "Ordem": len(passos) + 1})
    return pd.DataFrame(linhas)


def composicao_anual(df: pd.DataFrame, chave: str = "Familia") -> pd.DataFrame:
    """Participação (%) de cada `chave` por ano (formato longo: Ano, chave, Valor, Participação)."""
    g = df.groupby(["Ano", chave], as_index=False)["Valor"].sum()
    tot = g.groupby("Ano")["Valor"].transform("sum")
    g["Participação"] = np.where(tot != 0, g["Valor"] / tot * 100, np.nan)
    return g


def pareto(df: pd.DataFrame, chave: str = "Tributo", corte_a: float = 80, corte_b: float = 95) -> pd.DataFrame:
    """Curva ABC: acumulado (%) sobre o total positivo; classe A <= 80%, B <= 95%, C o restante."""
    g = df.groupby(chave)["Valor"].sum().sort_values(ascending=False).rename("Valor").reset_index()
    base = g.loc[g["Valor"] > 0, "Valor"].sum()
    if not base:
        return g.assign(**{"Participação": np.nan, "Acumulado": np.nan, "Classe": "C"})
    g["Participação"] = g["Valor"] / base * 100
    g["Acumulado"] = g["Participação"].cumsum()
    antes = g["Acumulado"] - g["Participação"]  # classe pelo acumulado ANTES do item: o item que cruza o corte entra na classe
    g["Classe"] = np.where(antes < corte_a, "A", np.where(antes < corte_b, "B", "C"))
    g.loc[g["Valor"] <= 0, "Classe"] = "C"
    return g


# --- sazonalidade ---------------------------------------------------------
def matriz_sazonal(df: pd.DataFrame, indice: bool = False) -> pd.DataFrame:
    """Ano x mês. indice=True: valor do mês / média mensal do ano x 100 (só anos completos)."""
    p = df.pivot_table(index="Ano", columns="Mes", values="Valor", aggfunc="sum")
    p = p.reindex(columns=range(1, 13))
    if not indice:
        return p
    completo = p.notna().all(axis=1)
    media = p.mean(axis=1)
    idx = p.div(media.where(media > 0), axis=0) * 100
    return idx[completo]


# --- projeção -------------------------------------------------------------
def projecao_ano(df: pd.DataFrame, ano: int, mes: int, n_anos: int = 3) -> dict:
    """Projeção do ano por run-rate sazonal.

    razão(Y) = soma(meses mes+1..12 de Y) / YTD(Y até `mes`), para os últimos `n_anos`
    anos completos. Projeção = YTD(ano) x (1 + razão média). Cenários: menor e maior razão.
    """
    ytd_a = ytd(df, ano, mes)
    saida = {"ytd": ytd_a, "projecao": np.nan, "baixo": np.nan, "alto": np.nan,
             "razoes": {}, "anos": []}
    if pd.isna(ytd_a):
        return saida
    if mes >= 12:
        return {**saida, "projecao": ytd_a, "baixo": ytd_a, "alto": ytd_a}
    razoes: dict[int, float] = {}
    for y in range(ano - 1, df["Ano"].min() - 1, -1):
        dy = df[df["Ano"] == y]
        if dy["Mes"].nunique() < 12:
            continue
        ytd_y = ytd(df, y, mes)
        if not ytd_y or ytd_y <= 0:
            continue
        resto = dy.loc[dy["Mes"] > mes, "Valor"].sum()
        razoes[y] = float(resto / ytd_y)
        if len(razoes) == n_anos:
            break
    if not razoes:
        return saida
    r = pd.Series(razoes)
    return {**saida, "projecao": ytd_a * (1 + r.mean()), "baixo": ytd_a * (1 + r.min()),
            "alto": ytd_a * (1 + r.max()), "razoes": razoes, "anos": sorted(razoes)}


# --- anomalias ------------------------------------------------------------
def anomalias(df: pd.DataFrame, chave: str = "UF", limite: float = 2.5, janela: int = 36,
              inicio: pd.Timestamp = QUEBRA_SERIE) -> pd.DataFrame:
    """Meses cuja variação YoY foge do padrão recente do próprio grupo.

    z = (YoY do mês - média do YoY nos `janela` meses anteriores) / desvio-padrão desses meses.
    Usa dados a partir de `inicio` (evita a quebra de série de 2013). Retorna |z| >= limite.
    """
    colunas = ["data", chave, "Valor", "Base (ano anterior)", "YoY (%)", "YoY esperado (%)", "z"]
    d = df[df["data"] >= inicio]
    if d.empty:
        return pd.DataFrame(columns=colunas)
    p = d.pivot_table(index="data", columns=chave, values="Valor", aggfunc="sum")
    p = p.reindex(pd.date_range(p.index.min(), p.index.max(), freq="MS"))
    base = p.shift(12)
    yoy = (p / base.where(base > 0) - 1) * 100
    mu = yoy.rolling(janela, min_periods=18).mean().shift(1)
    sd = yoy.rolling(janela, min_periods=18).std().shift(1)
    z = (yoy - mu) / sd.where(sd > 0)
    out = pd.DataFrame({
        "Valor": p.stack(), "Base (ano anterior)": base.stack(), "YoY (%)": yoy.stack(),
        "YoY esperado (%)": mu.stack(), "z": z.stack(),
    }).dropna(subset=["z"])
    out = out[out["z"].abs() >= limite]
    out.index.names = ["data", chave]
    out = out.reset_index()
    return out.reindex(out["z"].abs().sort_values(ascending=False).index)[colunas].reset_index(drop=True)


# --- qualidade dos dados ---------------------------------------------------
RESSALVA_ATIPICO = " (dado atípico, ver aviso)"


def uf_ano_atipicos(df: pd.DataFrame, fator: float = 2.0, anos_base: int = 3,
                    inicio: pd.Timestamp = QUEBRA_SERIE) -> pd.DataFrame:
    """UF/ano com salto anormal: total anual > `fator` x média dos `anos_base` anos anteriores.

    Só considera anos completos (12 meses no conjunto) e bases que não cruzam a quebra de
    série de 2013. Retorna colunas UF, Ano, Valor, Média base, Múltiplo (ordem: maior múltiplo).
    """
    colunas = ["UF", "Ano", "Valor", "Média base", "Múltiplo"]
    if df.empty:
        return pd.DataFrame(columns=colunas)
    meses = df.groupby("Ano")["Mes"].nunique()
    completos = set(meses[meses == 12].index)
    p = df.pivot_table(index="Ano", columns="UF", values="Valor", aggfunc="sum")
    linhas = []
    for ano in sorted(completos):
        base_anos = list(range(ano - anos_base, ano))
        if base_anos[0] < inicio.year or not all(a in completos for a in base_anos):
            continue
        media = p.loc[base_anos].mean()
        for uf in p.columns:
            m, v = media[uf], p.loc[ano, uf]
            if pd.notna(m) and pd.notna(v) and m > 0 and v > fator * m:
                linhas.append({"UF": uf, "Ano": int(ano), "Valor": float(v),
                               "Média base": float(m), "Múltiplo": float(v / m)})
    out = pd.DataFrame(linhas, columns=colunas)
    return out.sort_values("Múltiplo", ascending=False).reset_index(drop=True)


def detalhe_atipico(df: pd.DataFrame, uf: str, ano: int, n: int = 3) -> pd.DataFrame:
    """Famílias de tributo que mais explicam a variação da UF no ano vs. o ano anterior."""
    d = df[df["UF"] == uf]
    g = d[d["Ano"].isin([ano - 1, ano])].pivot_table(index="Familia", columns="Ano", values="Valor",
                                                      aggfunc="sum").fillna(0.0)
    for a in (ano - 1, ano):
        if a not in g.columns:
            g[a] = 0.0
    g = g.rename(columns={ano: "Atual", ano - 1: "Anterior"})[["Atual", "Anterior"]]
    g.columns.name = None
    g["Delta"] = g["Atual"] - g["Anterior"]
    return g.sort_values("Delta", ascending=False).head(n).reset_index()


# --- KPIs e insights ------------------------------------------------------
def kpis(df: pd.DataFrame, ref: pd.Timestamp, ini: pd.Timestamp, fim: pd.Timestamp) -> dict:
    """KPIs do mês de referência `ref` e do período selecionado ini..fim."""
    ref = pd.Timestamp(ref)
    s = serie_mensal(df)
    mm = media_movel(s)
    atual = valor_mes(s, ref)
    base_yoy = valor_mes(s, deslocar_ano(ref))
    base_mom = valor_mes(s, ref - pd.DateOffset(months=1))
    ytd_a, ytd_b = ytd(df, ref.year, ref.month), ytd(df, ref.year - 1, ref.month)
    mm_a, mm_b = valor_mes(mm, ref), valor_mes(mm, deslocar_ano(ref))
    janela = s.loc[(s.index >= ini) & (s.index <= fim)].dropna()
    tot = soma_periodo(df, ini, fim)
    tot_b = soma_periodo(df, deslocar_ano(ini), deslocar_ano(fim))
    return {
        "ref": ref, "atual": atual, "yoy": variacao(atual, base_yoy), "base_yoy": base_yoy,
        "mom": variacao(atual, base_mom), "base_mom": base_mom,
        "ytd": ytd_a, "ytd_base": ytd_b, "ytd_var": variacao(ytd_a, ytd_b),
        "mm12": mm_a, "mm12_base": mm_b, "mm12_var": variacao(mm_a, mm_b),
        "total": tot, "total_base": tot_b, "total_var": variacao(tot, tot_b),
        "melhor": (janela.idxmax(), float(janela.max())) if len(janela) else None,
        "pior": (janela.idxmin(), float(janela.min())) if len(janela) else None,
    }


def _sinal(v: float) -> str:
    return ("+" if v >= 0 else "") + fmt_pct(v)


def gerar_insights(df: pd.DataFrame, ref: pd.Timestamp, proj: dict | None = None,
                   participacao_minima: float = 1.0, atipicas: list[str] | None = None) -> list[str]:
    """Frases-resumo geradas dos dados (até 5). Grupos < `participacao_minima`% são ignorados.

    UFs em `atipicas` recebem a ressalva "(dado atípico, ver aviso)" quando citadas.
    """
    atip = set(atipicas or [])

    def rot(u: str) -> str:
        return u + (RESSALVA_ATIPICO if u in atip else "")

    ref = pd.Timestamp(ref)
    ref_ant = deslocar_ano(ref)
    s = serie_mensal(df)
    textos: list[str] = []
    atual, base = valor_mes(s, ref), valor_mes(s, ref_ant)
    v = variacao(atual, base)
    if pd.notna(atual):
        t = f"Arrecadação de {fmt_periodo(ref).lower()} foi {fmt_abrev(atual)}"
        t += f", {_sinal(v)} vs {fmt_periodo(ref_ant).lower()}." if v is not None else "."
        textos.append(t)
    ya, yb = ytd(df, ref.year, ref.month), ytd(df, ref.year - 1, ref.month)
    vy = variacao(ya, yb)
    if vy is not None:
        textos.append(f"No acumulado de jan a {fmt_periodo(ref).split('/')[0].lower()} de {ref.year}: "
                      f"{fmt_abrev(ya)} ({_sinal(vy)} vs mesmo período de {ref.year - 1}).")
    mes_ini = pd.Timestamp(ref.year, 1, 1)
    uf = comparativo_grupos(df, "UF", mes_ini, ref)
    if not uf.empty and uf["Atual"].sum():
        lider = uf.iloc[0]
        t = f"{rot(lider['UF'])} concentra {fmt_pct(lider['Participação (%)'])} da arrecadação do ano"
        c5 = concentracao(df[df["data"].between(mes_ini, ref)])
        textos.append(t + f"; as 5 maiores UFs somam {fmt_pct(c5['top_n'])}.")
        rel = uf[uf["Participação (%)"] >= participacao_minima].dropna(subset=["Variação (%)"])
        if len(rel) >= 2:
            alta, queda = rel.loc[rel["Variação (%)"].idxmax()], rel.loc[rel["Variação (%)"].idxmin()]
            textos.append(f"Maior alta do ano entre as UFs: {rot(alta['UF'])} ({_sinal(alta['Variação (%)'])}); "
                          f"menor desempenho: {rot(queda['UF'])} ({_sinal(queda['Variação (%)'])}).")
    fam = comparativo_grupos(df, "Familia", mes_ini, ref)
    fam = fam.dropna(subset=["Contribuição (p.p.)"])
    if not fam.empty and len(textos) < 5:
        top = fam.loc[fam["Contribuição (p.p.)"].abs().idxmax()]
        textos.append(f"Principal motor da variação do ano: {top['Familia']} "
                      f"({_sinal(top['Contribuição (p.p.)']).replace('%', '')} p.p. no total; variação própria "
                      f"{_sinal(top['Variação (%)']) if pd.notna(top['Variação (%)']) else 'n/d'}).")
    if proj and pd.notna(proj.get("projecao")) and len(textos) < 5:
        textos.append(f"Projeção para {ref.year}: {fmt_abrev(proj['projecao'])} "
                      f"(faixa {fmt_abrev(proj['baixo'])} a {fmt_abrev(proj['alto'])}); estimativa, não garantia.")
    return textos[:5]


def yoy_anual(df: pd.DataFrame, chave: str, anos: int = 6) -> pd.DataFrame:
    """Variação % anual por `chave` (anos completos, 12 meses); formato longo: chave, Ano, YoY (%)."""
    meses = df.groupby("Ano")["Mes"].nunique()
    completos = list(meses[meses == 12].index)
    p = df[df["Ano"].isin(completos)].pivot_table(index="Ano", columns=chave, values="Valor", aggfunc="sum")
    y = (p / p.shift(1).where(p.shift(1) > 0) - 1) * 100
    y = y.tail(anos)
    out = y.stack().rename("YoY (%)").reset_index()
    return out.dropna()
