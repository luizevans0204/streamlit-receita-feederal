# Narrativa do dashboard: remuneração bruta dos servidores de SC

Público: gestores do Estado (não técnicos). Leitura em até 30 s. Só agregados, sem nomes.

## 1. Pergunta única da tela
**"Quanto o Estado gasta com a remuneração bruta dos servidores, e onde esse valor se concentra (órgãos, cargos, faixas)?"**

## 2. Seções (de cima para baixo)

**0. Aviso de lacuna (faixa fixa no topo)** — texto na seção 4. Cor de alerta âmbar, sempre visível, não recolhível.

**1. KPI cards (linha única, 4 cards)** — Título-conclusão: "{n_servidores} servidores somam {massa} em remuneração bruta em {mes_ref}".
- Cards: nº de servidores, massa salarial, média, mediana (com tooltip da nota média x mediana).
- Sem seta de tendência (poucos meses). Mostrar só o mês de referência (mais recente) e o período filtrado em legenda.

**2. Onde está o dinheiro: órgãos** — Título: "{orgao_top} concentra {pct}% da massa salarial; os 10 maiores órgãos somam {pct_top10}%".
- Gráfico: barras horizontais ordenadas por massa salarial, top 10 + "Outros". Categorias: ordenar por valor; eixo começa em zero.
- Destaque: a barra do maior órgão na cor de destaque; demais em cinza-azulado. Rótulo direto no fim da barra (R$ mi).

**3. Quanto ganha o servidor típico: distribuição por faixa** — Título: "{pct_faixa}% dos servidores recebem até {limite}; o P90 é {p90}".
- Gráfico: histograma/barras de faixas salariais (ordem natural da faixa, não por valor). Distribuição mostra o que a média esconde.
- Destaque: faixa com mais servidores; marcar mediana e média com linhas verticais rotuladas. P10 e P90 no tooltip.

**4. Cargos: quem ganha mais** — Título: "O cargo {cargo_top} tem a maior mediana ({valor}); {cargo_n} é o mais numeroso".
- Gráfico: barras horizontais ordenadas pela mediana, top 10, só cargos com n mínimo (ex.: >= 30) para não exibir base pequena. Mostrar n no rótulo.
- Destaque: top 1 em cor de destaque.

**5. Regime de trabalho** — Título: "Regime {regime_top} reúne {pct}% dos servidores e {pct_massa}% da massa".
- Gráfico: barras 100% empilhadas ou barras horizontais (servidores x massa). Rosca só se <= 4 regimes.

**6. Ativos x inativos** — Título: "Inativos são {pct}% dos registros e custam {valor} (mês {mes_inativos})".
- Gráfico: duas barras (média e mediana) lado a lado por tipo. Inativos existem só em 2026-07: dizer isso no subtítulo.

**7. Evolução mensal (ativos)** — Título: "Massa salarial dos ativos de jul a out/2026: {var_abs} ({var_pct}%) entre o primeiro e o último mês".
- Gráfico: **barras por mês** (jul, ago, set, out), não linha: são 4 meses, e a linha só com >= 3 meses contíguos e sem implicar tendência. Se algum mês faltar, mostrar a barra vazia com rótulo "sem dados". Eixo em zero. Variação em valor absoluto e %, sem interpretar.

**8. (Opcional, drill-down) Tabela** — órgão x n, média, mediana, massa, P10, P90; formatação condicional discreta; exportar CSV agregado. Conta como o 8º visual; não adicionar mais.

## 3. Hierarquia visual e formato
- Ordem: aviso > KPIs > órgãos > faixas > cargos > regime > ativos/inativos > mensal > tabela. Máx. 8 visuais. Filtros na barra lateral (tipo, mês, órgão, regime), poucos, com estado visível.
- Paleta (Okabe-Ito): destaque azul `#0072B2`; contexto cinza `#9AA5B1`; alerta âmbar `#E69F00` (só aviso); inativos laranja-escuro `#D55E00`. Não usar vermelho/verde como único diferencial. Contraste de texto >= 4,5:1.
- Rótulos pt-BR: `R$ 1.234,56`; grandes valores como `R$ 12,3 mi` / `R$ 1,2 bi`; percentuais com 1 casa e vírgula (`12,3%`); meses por extenso (jul/2026).
- Tooltips: nome, n servidores, média, mediana, massa, P10/P90, mês e tipo. Informação essencial também visível sem hover (rótulos diretos).
- Rodapé: fonte (dados.sc.gov.br, remuneração de servidores), período coberto, data de carga, definição "remuneração bruta".
- Responsivo: `use_container_width=True`; KPIs empilham no celular.

## 4. Textos prontos
**Aviso da lacuna (topo):**
> ⚠️ Dados disponíveis: ativos de jul a out/2026 e inativos apenas de jul/2026. **Não há dados de 2025 publicados** no portal para este conjunto, por isso não é possível comparar 2025 com 2026.

**Nota remuneração bruta (sob os KPIs):**
> Valores em **remuneração bruta**: não é salário líquido. Descontos (impostos, previdência) não estão na base.

**Nota média x mediana (tooltip/legenda):**
> A **mediana** é o valor do servidor "do meio": metade ganha menos, metade ganha mais. A **média** é puxada por poucos valores muito altos. Quando a média é maior que a mediana, há remunerações altas que elevam o resultado. P10/P90: 10% ganham menos que o P10; 10% ganham mais que o P90.

**Privacidade:** "Apresentamos somente dados agregados; nenhum servidor é identificado."

## 5. O que NÃO afirmar
- **Causalidade**: usar "está associado a", "concentra", "indica"; nunca "causou" ou "devido a".
- **Tendência**: 4 meses (ativos) não definem tendência; descrever só a variação entre meses, sem projetar.
- **Comparação anual**: sem 2025, nenhuma frase "cresceu/caiu em relação a 2025" ou "ano contra ano".
- **Ativos x inativos no tempo**: inativos têm 1 mês; comparar só no mesmo mês (jul/2026).
- **Salário líquido / custo total do Estado**: só remuneração bruta; sem encargos.
- **Ranking de cargos com n pequeno**; **julgar pessoas ou órgãos** (mérito, justiça salarial): os dados não respondem isso.
- Média sozinha: sempre acompanhar da mediana.
