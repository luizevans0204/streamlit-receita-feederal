"""Funções PURAS de cálculo e formatação do dashboard de remuneração (SC).

Roteiro do módulo (leia de cima para baixo):
  1. Constantes e limiares (alguns são PROPOSTAS do analista, ainda não aprovadas).
  2. Normalização de nomes (órgão e regime), só para exibição e junção.
  3. Formatação pt-BR (R$ 1.234,56, 12,3%, jul/2026).
  4. Cálculos: variação, razão P90/P10, meses contíguos, n mínimo, agregação.
  5. Escopo dos filtros: monta a série mensal a partir dos agregados.
  6. Textos automáticos (insights) usados nos títulos.

"Puras" = não usam Streamlit, não leem arquivos e não têm efeito colateral.
Por isso são fáceis de testar (tests/test_indicadores.py).
Nenhuma função aqui conhece Nome ou CPF: os agregados já vêm sem PII.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import pandas as pd

# ---------------------------------------------------------------------------
# 1. Constantes e limiares
# ---------------------------------------------------------------------------

# Regra global 4 do docs/kpis.md: grupos com menos de 10 servidores não exibem
# média/mediana (protege contra leitura instável e reidentificação).
N_MINIMO = 10
# Ranking de cargos (docs/narrativa.md): n >= 30 para não destacar base pequena.
N_MINIMO_CARGO_RANKING = 30
# Nota "média puxada por valores altos" quando média/mediana > 1,15 (kpis.md, regra 3).
LIMITE_MEDIA_MEDIANA = 1.15

# Limiares do analista (docs/kpis.md). SÃO PROPOSTAS, NÃO APROVADAS pelos owners.
LIMIAR_VAR_N = (5.0, 10.0)        # variação m/m de n: amarelo > 5%, vermelho > 10%
LIMIAR_VAR_MASSA = (3.0, 6.0)     # variação m/m da massa: amarelo > 3%, vermelho > 6%
LIMIAR_RAZAO_P90_P10 = 8.0        # razão acima disso é destacada
LIMIAR_CONCENTRACAO_ORGAO = 20.0  # órgão com mais de 20% da massa = concentração
LIMIAR_FAIXA_TOPO = 10.0          # faixa 20k+ com mais de 10% dos servidores = revisar
LIMIAR_SEM_VALOR = (1.0, 5.0)     # % sem valor: verde <= 1, amarelo 1-5, vermelho > 5

# Faixas de remuneração (mesmas de services/carga.py): rótulo -> (inferior, superior).
# A faixa "20k+" não tem teto; usamos None.
FAIXAS = {
    "até 3k": (0, 3000),
    "3-5k": (3000, 5000),
    "5-8k": (5000, 8000),
    "8-12k": (8000, 12000),
    "12-20k": (12000, 20000),
    "20k+": (20000, None),
}

NAO_INFORMADO = "Não informado"
_MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun",
             "jul", "ago", "set", "out", "nov", "dez"]


# ---------------------------------------------------------------------------
# 2. Normalização de nomes
# ---------------------------------------------------------------------------

def normalizar_orgao(nome) -> str:
    """Padroniza o nome do órgão para exibição e junção entre ativos e inativos.

    Por quê: a fonte grafa o mesmo órgão de modo diferente entre arquivos
    ("1208 - ORGAO" com espaços, "222-SECRETARIA" sem). Regra: tira espaços das
    pontas, junta espaços repetidos e força o prefixo numérico no formato
    "CÓDIGO - NOME". Não altera o texto depois do código. "(não informado)" vira
    "Não informado". Esta função é a ÚNICA fonte da regra; o dashboard não
    reimplementa isso.
    """
    if nome is None or (isinstance(nome, float) and math.isnan(nome)):
        return NAO_INFORMADO
    texto = re.sub(r"\s+", " ", str(nome)).strip()
    if not texto or texto.lower() == "(não informado)":
        return NAO_INFORMADO
    # Prefixo numérico com ou sem espaços ao redor do hífen -> "123 - ".
    return re.sub(r"^(\d+)\s*-\s*", r"\1 - ", texto)


def normalizar_regime(nome) -> str:
    """Padroniza o regime de trabalho; "(não informado)" vira "Não informado"."""
    if nome is None or (isinstance(nome, float) and math.isnan(nome)):
        return NAO_INFORMADO
    texto = re.sub(r"\s+", " ", str(nome)).strip()
    if not texto or texto.lower() == "(não informado)":
        return NAO_INFORMADO
    return texto


def rotulo_orgao(nome_normalizado: str, limite: int = 42) -> str:
    """Rótulo curto para gráficos: remove o código ("1001 - ") e trunca o nome.

    O código continua disponível na tabela de detalhe; no gráfico ele só ocupa espaço.
    """
    sem_codigo = re.sub(r"^\d+\s*-\s*", "", nome_normalizado)
    return truncar(sem_codigo, limite)


def truncar(texto: str, limite: int) -> str:
    """Corta o texto com reticências quando passa de `limite` caracteres."""
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# 3. Formatação pt-BR
# ---------------------------------------------------------------------------

def _vazio(valor) -> bool:
    """True para None ou NaN (não há valor para formatar)."""
    return valor is None or (isinstance(valor, float) and math.isnan(valor))


def _sep_br(texto: str) -> str:
    """Troca separadores do formato inglês (1,234.56) pelo brasileiro (1.234,56)."""
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def formatar_brl(valor, casas: int = 2) -> str:
    """Moeda completa: 1234.5 -> 'R$ 1.234,50'. Vazio -> 'n/d'."""
    if _vazio(valor):
        return "n/d"
    return "R$ " + _sep_br(f"{valor:,.{casas}f}")


def formatar_brl_compacto(valor) -> str:
    """Moeda compacta para títulos e rótulos: 'R$ 12,3 mi' e 'R$ 1,05 bi'.

    Abaixo de 1 milhão devolve o valor completo sem centavos ('R$ 950.000').
    """
    if _vazio(valor):
        return "n/d"
    sinal = "-" if valor < 0 else ""
    v = abs(valor)
    if v >= 1e9:
        corpo = _sep_br(f"{v / 1e9:,.2f}") + " bi"
    elif v >= 1e6:
        corpo = _sep_br(f"{v / 1e6:,.1f}") + " mi"
    else:
        corpo = _sep_br(f"{v:,.0f}")
    return f"{sinal}R$ {corpo}"


def formatar_inteiro(valor) -> str:
    """Inteiro com ponto de milhar: 118977 -> '118.977'."""
    if _vazio(valor):
        return "n/d"
    return _sep_br(f"{int(round(valor)):,}")


def formatar_pct(valor, casas: int = 1, sinal: bool = False) -> str:
    """Percentual com vírgula: 12.34 -> '12,3%'. `sinal=True` mostra '+' em positivos."""
    if _vazio(valor):
        return "n/d"
    fmt = f"{{:{'+' if sinal else ''},.{casas}f}}"
    return _sep_br(fmt.format(valor)) + "%"


def formatar_mes(mes) -> str:
    """Timestamp -> 'jul/2026' (mês abreviado em português)."""
    mes = pd.Timestamp(mes)
    return f"{_MESES_PT[mes.month - 1]}/{mes.year}"


def escapar_md(texto: str) -> str:
    """Escapa '$' para o Markdown do Streamlit não interpretar 'R$ ... R$' como fórmula."""
    return str(texto).replace("$", r"\$")


# ---------------------------------------------------------------------------
# 4. Cálculos
# ---------------------------------------------------------------------------

def variacao_pct(atual, anterior) -> float | None:
    """Variação percentual (atual / anterior - 1) * 100.

    Devolve None (nunca zero) se faltar um dos valores ou se o anterior for 0,
    para o painel mostrar 'n/d' em vez de um número enganoso.
    """
    if _vazio(atual) or _vazio(anterior) or anterior == 0:
        return None
    return (atual / anterior - 1) * 100


def razao_p90_p10(p90, p10) -> float | None:
    """Razão P90/P10: quantas vezes o topo (P90) é maior que a base (P10)."""
    if _vazio(p90) or _vazio(p10) or p10 <= 0:
        return None
    return p90 / p10


def meses_contiguos(anterior, atual) -> bool:
    """True se `atual` é exatamente o mês seguinte a `anterior`.

    Regra do docs/kpis.md: variação m/m só entre meses consecutivos
    (2026-07 -> 2026-08 sim; 2023-06 -> 2026-07 não).
    """
    a, b = pd.Timestamp(anterior), pd.Timestamp(atual)
    return (b.year * 12 + b.month) - (a.year * 12 + a.month) == 1


def variacao_mes_a_mes(serie: pd.Series) -> pd.Series:
    """Variação % m/m de uma série indexada por mês (Timestamp), em ordem de data.

    O primeiro mês e qualquer mês cujo predecessor imediato não exista ficam
    com NaN (renderizado como 'n/d').
    """
    serie = serie.sort_index()
    saida = pd.Series(float("nan"), index=serie.index, dtype="float64")
    for i in range(1, len(serie)):
        if meses_contiguos(serie.index[i - 1], serie.index[i]):
            v = variacao_pct(serie.iloc[i], serie.iloc[i - 1])
            if v is not None:
                saida.iloc[i] = v
    return saida


def classificar_limiar(valor_abs: float | None, limiares: tuple[float, float]) -> str:
    """Devolve 'ok', 'atenção' ou 'revisar' comparando |valor| com (amarelo, vermelho).

    Não usamos só cor (daltonismo): o painel mostra a palavra.
    """
    if _vazio(valor_abs):
        return "n/d"
    amarelo, vermelho = limiares
    v = abs(valor_abs)
    if v > vermelho:
        return "revisar"
    if v > amarelo:
        return "atenção"
    return "ok"


def classificar_sem_valor(pct: float) -> str:
    """Faixa de confiança do KPI 11: <=1% ok, 1-5% atenção, >5% base incompleta."""
    amarelo, vermelho = LIMIAR_SEM_VALOR
    if pct <= amarelo:
        return "ok"
    return "atenção" if pct <= vermelho else "base incompleta"


def pct_sem_valor(linhas_lidas: float, duplicadas: float, sem_valor: float) -> float:
    """KPI 11: % de linhas sem valor informado.

    Denominador = linhas depois de remover duplicatas exatas (é a base-linha do
    docs/kpis.md); `sem_valor` já inclui nulos e valores <= 0.
    """
    base = linhas_lidas - duplicadas
    return 0.0 if base <= 0 else sem_valor / base * 100


def nota_media_mediana(media, mediana) -> str | None:
    """Texto de alerta quando média/mediana passa do limite (cauda longa à direita)."""
    if _vazio(media) or _vazio(mediana) or mediana <= 0:
        return None
    if media / mediana > LIMITE_MEDIA_MEDIANA:
        return "média puxada por valores altos"
    return None


def mascarar_n_minimo(df: pd.DataFrame, col_n: str = "n_servidores",
                      colunas=("soma", "media", "mediana"), minimo: int = N_MINIMO) -> pd.DataFrame:
    """Zera (NaN) soma, média e mediana de grupos com n < `minimo`.

    Devolve cópia; só o n continua visível. Com n pequeno, qualquer um dos
    três valores revela a remuneração de uma pessoa.
    """
    saida = df.copy()
    pequeno = saida[col_n] < minimo
    for c in colunas:
        if c in saida.columns:
            saida.loc[pequeno, c] = float("nan")
    return saida


def agregar_grupos(df: pd.DataFrame, chaves: list[str]) -> pd.DataFrame:
    """Reagrega linhas de agregados somando n e soma e RECALCULANDO a média.

    Por quê: nunca se faz média de médias (kpis.md, KPI 2). A mediana não é
    somável: só é mantida quando o grupo tem UMA linha de origem; com várias
    linhas vira NaN (mostrada como 'n/d'). Usado, por exemplo, quando dois
    nomes de órgão viram o mesmo após a normalização.
    """
    g = df.groupby(chaves, as_index=False).agg(
        n_servidores=("n_servidores", "sum"),
        # skipna=False: se algum componente foi mascarado (n<10), a soma do
        # grupo também fica oculta, em vez de um total parcial enganoso.
        soma=("soma", lambda s: s.sum(skipna=False)),
        _linhas=("n_servidores", "size"),
        mediana=("mediana", "first"),
    )
    g["media"] = g["soma"] / g["n_servidores"]
    g.loc[g["_linhas"] > 1, "mediana"] = float("nan")
    return g.drop(columns="_linhas")


def top_n_com_outros(df: pd.DataFrame, col_rotulo: str, col_valor: str,
                     n: int = 10, rotulo_outros: str = "Outros") -> pd.DataFrame:
    """Mantém as n maiores linhas por `col_valor` e soma o resto em 'Outros'.

    Soma apenas colunas numéricas aditivas (n_servidores, soma). Devolve em
    ordem decrescente, com 'Outros' sempre por último.
    """
    ordenado = df.sort_values(col_valor, ascending=False)
    topo = ordenado.head(n).copy()
    resto = ordenado.iloc[n:]
    if not resto.empty:
        extra = {col_rotulo: rotulo_outros}
        for c in ("n_servidores", "soma"):
            if c in df.columns:
                extra[c] = resto[c].sum()
        topo = pd.concat([topo, pd.DataFrame([extra])], ignore_index=True)
    return topo


def agrupar_pequenos(df: pd.DataFrame, col_rotulo: str, minimo: int = N_MINIMO,
                     rotulo: str = "Outros (ocultos)",
                     total_soma: float | None = None) -> pd.DataFrame:
    """Agrupa em uma só categoria os grupos com n < `minimo` ou soma oculta (KPI 9).

    A soma de 'Outros' é `total_soma` menos os visíveis quando o total é dado
    (a supressão complementar garante que esse conjunto tem 2+ grupos e 10+
    pessoas); sem total, soma só se nenhum componente estiver oculto.
    """
    pequeno = (df["n_servidores"] < minimo) | df["soma"].isna()
    if pequeno.sum() == 0:
        return df.copy()
    grande = df[~pequeno].copy()
    soma_outros = (total_soma - grande["soma"].sum() if total_soma is not None
                   else df.loc[pequeno, "soma"].sum(skipna=False))
    outros = {col_rotulo: rotulo, "n_servidores": df.loc[pequeno, "n_servidores"].sum(),
              "soma": soma_outros}
    return pd.concat([grande, pd.DataFrame([outros])], ignore_index=True)


def limite_superior_mediana(faixas: pd.DataFrame) -> tuple[str, float | None, float]:
    """Acha a faixa onde a distribuição acumulada cruza 50%.

    Recebe colunas faixa (na ordem natural) e n. Devolve (rótulo da faixa,
    teto da faixa em R$ ou None se for 20k+, % acumulado dos servidores até o
    teto). Serve ao título "X% recebem até R$ Y".
    """
    total = faixas["n"].sum()
    acumulado = 0.0
    for _, linha in faixas.iterrows():
        acumulado += linha["n"]
        if total > 0 and acumulado / total >= 0.5:
            return linha["faixa"], FAIXAS[linha["faixa"]][1], acumulado / total * 100
    return faixas.iloc[-1]["faixa"], None, 100.0


def posicao_na_faixa(valor: float) -> float:
    """Posição numérica de um valor em R$ no eixo categórico das faixas.

    Cada faixa ocupa uma unidade (centro = índice 0,1,2...). Interpola
    linearmente dentro da faixa; valores em 20k+ ficam no centro dessa barra
    (não há teto para interpolar). Usada para desenhar as linhas verticais de
    média e mediana sobre as barras.
    """
    for i, (inferior, superior) in enumerate(FAIXAS.values()):
        if superior is None:
            return float(i)
        if valor < superior:
            return i - 0.5 + (valor - inferior) / (superior - inferior)
    return float(len(FAIXAS) - 1)


# ---------------------------------------------------------------------------
# 5. Escopo dos filtros
# ---------------------------------------------------------------------------

@dataclass
class Filtros:
    """Estado dos filtros da barra lateral.

    tipo: 'ativos' ou 'inativos' (nunca misturados).
    mes: mês de referência (Timestamp).
    orgaos / regimes: listas VAZIAS = sem filtro. Valores já normalizados.
    """
    tipo: str
    mes: pd.Timestamp
    orgaos: list[str] = field(default_factory=list)
    regimes: list[str] = field(default_factory=list)


def preparar_agregados(bruto: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Aplica as normalizações aos CSVs lidos e converte colunas de data.

    `bruto` tem as chaves do data/processed: mes_tipo, orgao, regime, faixa, cargo, qualidade.
    - orgao: normaliza o nome e reagrega (dois nomes viram um só).
    - regime: normaliza o nome (mantém "Não informado").
    - faixa: preserva a ordem natural das faixas (categoria ordenada).
    """
    saida = dict(bruto)
    for chave in ("mes_tipo", "orgao", "regime", "faixa", "cargo"):
        saida[chave] = bruto[chave].copy()
        saida[chave]["mes"] = pd.to_datetime(saida[chave]["mes"])

    org = saida["orgao"]
    org["orgao"] = org["orgao"].map(normalizar_orgao)
    saida["orgao"] = agregar_grupos(org, ["mes", "tipo", "orgao"])

    reg = saida["regime"]
    reg["regime"] = reg["regime"].map(normalizar_regime)
    saida["regime"] = agregar_grupos(reg, ["mes", "tipo", "regime"])

    fx = saida["faixa"]
    fx["faixa"] = pd.Categorical(fx["faixa"], categories=list(FAIXAS), ordered=True)
    saida["faixa"] = fx.sort_values(["mes", "tipo", "faixa"]).reset_index(drop=True)
    return saida


def serie_escopo(dados: dict[str, pd.DataFrame], filtros: Filtros) -> tuple[pd.DataFrame, str]:
    """Série mensal (n, soma, média, mediana, p10, p90) do escopo dos filtros.

    Escolha da fonte (cada agregado só tem as suas dimensões, não dá para cruzar):
      - órgão selecionado -> agg_orgao;
      - senão regime selecionado -> agg_regime;
      - senão total do tipo -> agg_mes_tipo (único com P10/P90).
    Se órgão e regime vierem juntos, vale o órgão (o cruzamento não existe nos
    dados). Devolve (DataFrame indexado por mês, descrição do escopo).
    """
    tipo = filtros.tipo
    if filtros.orgaos:
        d = dados["orgao"]
        d = d[(d["tipo"] == tipo) & d["orgao"].isin(filtros.orgaos)]
        escopo = f"{len(filtros.orgaos)} órgão(s) selecionado(s)"
    elif filtros.regimes:
        d = dados["regime"]
        d = d[(d["tipo"] == tipo) & d["regime"].isin(filtros.regimes)]
        escopo = "regime(s): " + ", ".join(filtros.regimes)
    else:
        t = dados["mes_tipo"]
        t = t[t["tipo"] == tipo].set_index("mes").sort_index()
        return t, "todos os servidores " + tipo
    if d.empty:
        return pd.DataFrame(), escopo
    g = agregar_grupos(d, ["mes"]).set_index("mes").sort_index()
    g["p10"] = float("nan")  # percentis não existem fora do agregado total
    g["p90"] = float("nan")
    return g, escopo


# ---------------------------------------------------------------------------
# 6. Textos automáticos (insights)
# ---------------------------------------------------------------------------

def titulo_kpis(n, massa, mes, tipo: str) -> str:
    """Título-conclusão da seção de KPIs (docs/narrativa.md, seção 1)."""
    if _vazio(massa):  # grupo com n<10: a massa seria a remuneração de poucas pessoas
        return (f"{formatar_inteiro(n)} servidores {tipo} em {formatar_mes(mes)} "
                "(massa oculta: o escopo inclui grupo com menos de 10 servidores)")
    return (f"{formatar_inteiro(n)} servidores {tipo} somam {formatar_brl_compacto(massa)} "
            f"em remuneração bruta em {formatar_mes(mes)}")


def titulo_orgaos(orgao_top: str, pct_top: float, pct_top10: float) -> str:
    """Título da seção de órgãos com os valores calculados."""
    return (f"{orgao_top} concentra {formatar_pct(pct_top)} da massa salarial bruta; "
            f"os 10 maiores órgãos somam {formatar_pct(pct_top10)}")


def titulo_faixas(pct: float, limite, p90) -> str:
    """Título da seção de faixas; `limite` None significa faixa sem teto (20k+)."""
    if limite is None:  # a mediana está em 20k+: mais da metade ganha 20 mil ou mais
        return (f"Mais da metade dos servidores recebe R$ 20 mil ou mais de remuneração "
                f"bruta; o P90 é {formatar_brl(p90, 0)}")
    return (f"{formatar_pct(pct)} dos servidores recebem menos de R$ {formatar_inteiro(limite)} "
            f"de remuneração bruta; o P90 é {formatar_brl(p90, 0)}")


def titulo_cargos(cargo_top: str, mediana_top, cargo_n: str) -> str:
    """Título da seção de cargos (maior mediana e mais numeroso)."""
    return (f"O cargo {truncar(cargo_top, 50)} tem a maior mediana ({formatar_brl(mediana_top, 0)}); "
            f"{truncar(cargo_n, 50)} é o mais numeroso")


def titulo_regime(regime_top: str, pct_n: float, pct_massa: float) -> str:
    """Título da seção de regime de trabalho."""
    return (f"Regime {regime_top} reúne {formatar_pct(pct_n)} dos servidores "
            f"e {formatar_pct(pct_massa)} da massa")


def titulo_ativos_inativos(pct_inativos: float, massa_inativos, mes) -> str:
    """Título da seção ativos x inativos (mesmo mês para os dois)."""
    return (f"Inativos são {formatar_pct(pct_inativos)} dos registros e somam "
            f"{formatar_brl_compacto(massa_inativos)} em remuneração bruta ({formatar_mes(mes)})")


def titulo_evolucao(primeiro, ultimo, massa_ini, massa_fim, contiguo: bool) -> str:
    """Título da evolução mensal: variação absoluta e % entre primeiro e último mês."""
    if not contiguo:
        return "Meses sem sequência contínua: variação não calculada"
    if _vazio(massa_ini) or _vazio(massa_fim):
        return ("Massa bruta oculta neste escopo em algum mês "
                "(inclui grupo com menos de 10 servidores): variação não calculada")
    diff = massa_fim - massa_ini
    sinal = "+" if diff >= 0 else "-"
    pct = variacao_pct(massa_fim, massa_ini)
    return (f"Massa bruta de {formatar_mes(primeiro)} a {formatar_mes(ultimo)}: "
            f"{sinal}{formatar_brl_compacto(abs(diff))} ({formatar_pct(pct, sinal=True)}) "
            f"entre o primeiro e o último mês")
