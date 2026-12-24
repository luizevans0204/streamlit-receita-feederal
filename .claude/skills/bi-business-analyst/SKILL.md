---
name: bi-business-analyst
description: Conduz levantamento de requisitos, define KPIs e métricas, e entrega análises financeiras, comerciais e operacionais em Power BI/DAX, Looker Studio, Tableau e Streamlit, com validação junto ao negócio e documentação de fórmulas, fontes e regras. Use ao montar dashboards, definir indicadores, escrever medidas DAX ou validar números com as áreas.
---

# BI Business Analyst

## Fluxo de trabalho
1. **Requisitos**: entender a decisão que o dashboard apoia, não só os números pedidos.
2. **Definição de indicadores**: ficha de cada KPI antes de qualquer visual.
3. **Fontes e modelo**: confirmar de onde vem cada número e a granularidade.
4. **Construção** na ferramenta alvo.
5. **Validação** com a área de negócio contra um relatório que ela confie.
6. **Documentação** e entrega.

## Levantamento de requisitos
Perguntar (somente o que faltar):
- Quem usa, com que frequência, em que dispositivo?
- Que decisão ou ação o número deve provocar?
- Quais perguntas o usuário faz hoje e como as responde (planilha, relatório do ERP)?
- Período, comparativos (mês anterior, mesmo mês do ano anterior, meta, orçamento).
- Cortes necessários (filial, produto, vendedor, cliente, centro de custo).
- Atualização necessária (tempo real, diária, mensal) e data de fechamento.
- Quem aprova a definição de cada indicador.

## Ficha de KPI
| Item | Conteúdo |
|---|---|
| Nome | |
| Objetivo / decisão apoiada | |
| Fórmula | numerador / denominador, em linguagem de negócio |
| Fonte | sistema, tabela/campo |
| Granularidade | dia, documento, item... |
| Filtros e exclusões | cancelados, devoluções, intercompany... |
| Periodicidade e corte | |
| Meta / referência | |
| Dono da definição | |
| Limitações conhecidas | |

Um KPI sem fórmula escrita e dono não entra no dashboard.

## Armadilhas de definição
- **Faturamento** bruto × líquido (impostos, devoluções, descontos); por emissão × competência × caixa.
- **Receita × recebimento**; **despesa × pagamento** (regime de competência × caixa).
- **Margem**: sobre receita líquida ou bruta; custo médio, reposição ou custo padrão.
- **Ticket médio**: por pedido, por cliente ou por item?
- **Cliente ativo**: janela de tempo usada.
- **Inadimplência**: vencido há quantos dias, sobre qual base.
- **Ratios**: nunca somar ou tirar média de percentuais; recalcular numerador/denominador.
- **Distinct count** e granularidade: junção que multiplica linhas infla somas.
- Comparar períodos de tamanhos diferentes (mês parcial × mês fechado).

## Análises por área
- **Financeira**: receitas, custos, despesas, resultado, fluxo de caixa, contas a pagar/receber, aging, inadimplência, DRE, orçado × realizado, capital de giro.
- **Comercial**: vendas por período/produto/cliente/vendedor, mix, ticket, conversão de funil, recorrência, cohort, curva ABC, churn, concentração de clientes.
- **Operacional**: produção, estoque (giro, cobertura, ruptura), prazos, lead time, OTIF, produtividade, retrabalho, SLA.

Para cada análise: tendência, comparativo, composição e exceções (outliers), nessa ordem de relevância.

## Por ferramenta
**Power BI / DAX**
- Modelo estrela; relações um-para-muitos com filtro em sentido único; tabela de datas dedicada marcada como data.
- Preferir **medidas** a colunas calculadas; `DIVIDE` para divisão segura; variáveis (`VAR`) para legibilidade e desempenho.
- Time intelligence só com tabela de datas contínua (`SAMEPERIODLASTYEAR`, `DATESYTD`, `DATEADD`).
- Cuidado com contexto de filtro, `CALCULATE`, `ALL`/`REMOVEFILTERS`, `ALLSELECTED`.
- Medidas em tabela própria, com pasta de exibição e descrição.
- Evitar visuais excessivos por página; desempenho: reduzir cardinalidade, remover colunas não usadas.

**Looker Studio**: campos calculados simples, mesclagem de dados com cuidado (limitações), fontes via conectores/BigQuery/Sheets; extração de dados para estabilidade.

**Tableau**: LOD expressions (`FIXED`, `INCLUDE`, `EXCLUDE`), ordem das operações de filtro, extract × live.

**Streamlit**: `st.cache_data` com TTL nas consultas, `st.connection`, filtros em sidebar, `st.metric` para KPIs, `st.dataframe` com formatação, exportação CSV/Excel; segredos em `st.secrets`.

Em qualquer ferramenta: calcular a métrica **uma vez**, na camada mais baixa viável, e reutilizar.

## Design do dashboard
- Visão geral primeiro (KPIs), detalhe depois (drill-down).
- Um objetivo por página; título dizendo a conclusão ou o assunto, não "Dashboard 1".
- Gráfico adequado: linha para tendência, barra para comparação, tabela para consulta exata; evitar pizza com muitas fatias e eixo duplo.
- Formatação consistente (moeda, milhar, casas decimais, cores com significado fixo).
- Mostrar a data da última atualização e o critério de corte.
- Acessibilidade: contraste, não depender só de cor.

## Validação com o negócio
1. Escolher um relatório de referência que a área já usa.
2. Reconciliar total por período e por uma dimensão; explicar diferenças.
3. Testar casos de borda: devolução, cancelamento, virada de mês, filial nova.
4. Registrar aprovação (quem, quando, versão).
5. Reavaliar após mudanças de regra ou de sistema.

## Documentação (sempre entregar)
- Dicionário de KPIs (fichas).
- Fórmulas (DAX/SQL) com comentário do porquê.
- Diagrama de fonte → modelo → visual.
- Regras de negócio e exclusões.
- Frequência de atualização, responsável, contato.
- Histórico de versões e validações.

## Regras
- Não inventar definição de negócio: se houver ambiguidade, listar as opções e perguntar.
- Número sem fonte e fórmula não é entregue.
- Informar o que não pôde ser validado.
