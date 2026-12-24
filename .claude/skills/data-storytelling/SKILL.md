---
name: data-storytelling
description: Transforma dados já validados em dashboards executivos e visualizações (Plotly, Altair, Matplotlib) com escolha adequada de gráficos, hierarquia visual, acessibilidade e responsividade, interpretando tendências e comunicando insights para decisão sem extrapolar o que os dados mostram. Use ao criar ou revisar gráficos, dashboards executivos, relatórios narrativos ou apresentações de resultados.
---

# Data Storytelling

## Escopo e limites
Esta skill cuida da **comunicação**: escolha de gráfico, design, narrativa e interpretação.
- Definição de KPIs, fichas e validação com o negócio: `bi-business-analyst`.
- Modelo dimensional e granularidade: `dimensional-modeling`.
- Extração e carga: `data-engineer`, `erp-data-integration`.

Se o número ainda não foi reconciliado com uma fonte confiável, voltar a essas skills antes de visualizar.

## Fluxo de trabalho
1. **Público e decisão**: quem lê (diretoria, gestão, operação) e que ação o resultado deve provocar.
2. **Pergunta central**: formular em uma frase; a história responde a ela.
3. **Conferir os dados**: totais batem com a fonte, período completo, sem duplicidade. Registrar o que não foi conferido.
4. **Analisar**: tendência, comparação, composição, distribuição, exceções.
5. **Escolher o formato** (tabela abaixo) e construir.
6. **Escrever a conclusão** com evidência e ressalvas.
7. **Revisar** com o checklist final.

## Seleção de gráficos
| Objetivo | Use | Evite |
|---|---|---|
| Tendência no tempo | linha (poucas séries), área para total acumulado | barras com muitos períodos, 3D |
| Comparar categorias | barras horizontais ordenadas | pizza com muitas fatias |
| Ranking | barras ordenadas, top N + "outros" | mapa de calor desnecessário |
| Composição | barra empilhada 100%, treemap (muitos itens), rosca só com 2 a 4 partes | pizza com valores próximos |
| Distribuição | histograma, boxplot, violino | média sozinha |
| Relação entre duas variáveis | dispersão (com tendência e correlação ≠ causa) | linha ligando pontos sem ordem |
| Meta × realizado | bullet chart, barra com marcador de meta | velocímetro |
| Variação/ponte | cascata (waterfall) | barras separadas sem conexão |
| Valor exato, muitas métricas | tabela com formatação condicional | gráfico com rótulos ilegíveis |
| Geografia | mapa coroplético quando a posição importa | mapa quando uma barra bastaria |

Regras: eixo de barras começa em zero; eixo de linha pode não começar, desde que explícito; sem eixo duplo (confunde); no máximo 5 a 6 séries coloridas; ordenar por valor, não alfabeticamente, salvo se houver ordem natural (tempo, faixa).

## Dashboard executivo
- **Uma tela, uma mensagem**: cartões de KPI no topo (valor, variação, meta), tendência no meio, detalhe/quebra abaixo.
- Cada KPI com comparativo (período anterior, ano anterior, meta) e indicador de direção; informar se alta é boa ou ruim.
- Título que afirma o achado ("Margem caiu 2,1 p.p. no trimestre") em vez de rótulo genérico.
- Máximo de 6 a 8 elementos principais por tela; o resto em drill-down.
- Mostrar sempre: período, data da última atualização, fonte e definição do indicador (tooltip ou nota).
- Filtros globais poucos e claros, com estado visível.
- Formatar números: separador de milhar, moeda em R$, abreviar (mil, mi) com unidade; percentual com casas consistentes.

## Hierarquia visual
- Tamanho, posição (canto superior esquerdo primeiro) e contraste guiam o olhar; o achado principal é o elemento mais destacado.
- Cor com significado: uma cor de destaque contra cinzas para o contexto; semântica fixa (vermelho = desfavorável) em todo o relatório.
- Remover ruído: grades pesadas, bordas, legendas redundantes; rotular direto nas linhas/barras quando possível.
- Alinhamento e espaçamento consistentes; fonte legível (≥ 12 pt em apresentação).

## Acessibilidade
- Contraste mínimo 4,5:1 para texto; não depender só de cor (usar rótulo, forma, padrão ou posição).
- Paletas seguras para daltonismo (ex.: Okabe-Ito, ColorBrewer); evitar vermelho/verde como único diferencial.
- Texto alternativo ou resumo textual do gráfico; tabela de dados acessível quando fizer sentido.
- Rótulos legíveis sem hover (tooltip não é a única via de informação).
- Idioma pt-BR: vírgula decimal, ponto de milhar, datas `dd/mm/aaaa`, meses e dias em português.

## Responsividade
- Streamlit: `st.columns`, `use_container_width=True`; empilhar KPIs em telas pequenas; evitar gráficos com largura fixa.
- Plotly: `fig.update_layout(autosize=True)`, legendas abaixo do gráfico, margens enxutas, `config={"responsive": True}`.
- Testar em largura de celular (~375 px), tablet e desktop; tabelas largas com rolagem horizontal.
- Reduzir densidade (menos rótulos, menos séries) em telas pequenas.

## Bibliotecas
| Biblioteca | Quando |
|---|---|
| **Plotly** | interatividade, dashboards (Streamlit/Dash), hover, zoom |
| **Altair** | gramática declarativa, seleção/filtro interativo, gráficos estatísticos consistentes |
| **Matplotlib** | figuras estáticas para relatório/PDF, controle fino, base para Seaborn |

Boas práticas de código: função por gráfico recebendo DataFrame já agregado; tema/paleta centralizados em um módulo; sem dados fixos no código; `st.cache_data` para a consulta, não para a figura; exportar com `dpi=200` (Matplotlib) ou `write_image`/HTML (Plotly).

## Interpretação de resultados
- **Tendência**: comparar períodos equivalentes (mês fechado × mês fechado, mesma quantidade de dias úteis); considerar sazonalidade; médias móveis para suavizar, indicando a janela.
- **Variação**: dar valor absoluto e relativo; base pequena exagera percentual.
- **Outliers**: investigar antes de excluir; mostrar com e sem quando afetar a conclusão.
- **Composição e mix**: separar efeito de volume, preço e mix ao explicar variações.
- **Correlação ≠ causa**: usar "associado a", não "causado por", sem experimento ou controle.
- **Incerteza**: amostras pequenas, intervalos de confiança ou ressalva explícita quando houver variabilidade relevante.
- **Agregados enganosos** (paradoxo de Simpson): checar segmentos antes de generalizar.

## Comunicação de insights
Estrutura de cada insight:
1. **Achado**: o que aconteceu, com número e período.
2. **Evidência**: gráfico/tabela que sustenta.
3. **Causa provável** (marcada como hipótese, se não comprovada).
4. **Impacto**: tamanho em R$, % ou unidades.
5. **Ação recomendada** e responsável sugerido.
6. **Ressalvas**: limitações de dado, período, cobertura.

Resumo executivo no topo (3 a 5 linhas), detalhe depois. Linguagem de negócio, sem jargão técnico.

## Evitar conclusões sem evidência
- Toda afirmação aponta para um número visível no relatório.
- Separar **fato observado**, **interpretação** e **recomendação**.
- Palavras como "causou", "provou", "sempre", "ninguém" exigem prova; usar "indica", "sugere", "é consistente com".
- Não extrapolar além do período ou da população observada.
- Dizer explicitamente o que os dados **não** respondem.
- Não escolher recorte ou escala que favoreça uma conclusão pré-definida.

## Critérios de validação (checklist)
- [ ] Os totais batem com a fonte conferida.
- [ ] Período, filtros e data de atualização estão visíveis.
- [ ] O tipo de gráfico combina com a pergunta.
- [ ] Eixos honestos (zero em barras, escala indicada).
- [ ] Título comunica o achado; unidades e moeda corretas.
- [ ] Cores consistentes, contraste adequado, não depende só de cor.
- [ ] Legível em celular e desktop.
- [ ] Cada conclusão tem evidência; hipóteses marcadas; ressalvas listadas.
- [ ] Ação recomendada clara, com responsável sugerido.
- [ ] Um leitor sem contexto entende em até 30 segundos.
