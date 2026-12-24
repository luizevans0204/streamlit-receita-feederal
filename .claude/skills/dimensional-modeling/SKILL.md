---
name: dimensional-modeling
description: Projeta Data Warehouse e Data Marts com modelagem dimensional (Kimball): star schema, snowflake, tabelas fato e dimensão, granularidade, cardinalidade, chaves substitutas e dimensões de variação lenta (SCD). Use ao desenhar ou revisar modelos analíticos, resolver duplicação de somas em relatórios ou preparar a camada semântica para BI.
---

# Dimensional Modeling

## Processo (Kimball em quatro passos)
1. **Escolher o processo de negócio** (vendas, faturamento, contas a receber, estoque, produção).
2. **Declarar a granularidade** da fato, em uma frase: "uma linha por item de nota fiscal". Tudo decorre disso.
3. **Identificar as dimensões** que descrevem cada evento naquela granularidade (quem, o quê, onde, quando, como).
4. **Identificar os fatos** (medidas numéricas) compatíveis com a granularidade.

Não começar por tabelas do sistema de origem; começar pelas perguntas de negócio e só depois mapear a origem.

## Granularidade
- Sempre a mais atômica disponível; agregações são derivadas.
- Uma fato, uma granularidade. Misturar níveis (pedido e item) na mesma tabela gera somas duplicadas.
- Valor de cabeçalho (frete do pedido) em fato de item: ratear com regra documentada ou usar fato separada.
- Documentar a chave natural que identifica uma linha da fato; testar sua unicidade.

## Tipos de tabela fato
| Tipo | Uma linha por | Exemplo | Medidas |
|---|---|---|---|
| Transacional | evento | item de venda, lançamento contábil | aditivas |
| Snapshot periódico | entidade × período | saldo de estoque diário, saldo de conta mensal | semi-aditivas |
| Snapshot acumulativo | ciclo de vida de um processo | pedido: criação, aprovação, faturamento, entrega | datas de marcos, durações |
| Sem medidas (factless) | evento ou cobertura | presença, elegibilidade de promoção | contagem de linhas |

**Aditividade**: aditiva (soma em tudo), semi-aditiva (não somar no tempo, ex.: saldo), não aditiva (razões, preços unitários: guardar numerador e denominador).

## Dimensões
- **Chave substituta** inteira (surrogate key) em toda dimensão; chave natural mantida como atributo.
- Atributos descritivos textuais e legíveis (nada de códigos soltos sem descrição); hierarquias achatadas (produto → categoria → linha) na própria dimensão.
- **Dimensão de data** obrigatória: dia, semana, mês, trimestre, ano, ano-mês, dia útil, feriado, ano fiscal.
- **Dimensões conformadas**: mesma dimensão (cliente, produto, data) compartilhada entre fatos, com mesma definição e chaves; é o que permite análises cruzadas.
- **Dimensão degenerada**: número do documento mantido na fato, sem tabela própria.
- **Junk dimension**: agrupa flags e indicadores de baixa cardinalidade.
- **Role-playing**: mesma dimensão em papéis diferentes (data de emissão, vencimento, pagamento), via views ou aliases.
- **Linha "Desconhecido/Não informado"** (chave fixa, ex.: -1) em toda dimensão, para nunca ter chave nula na fato.
- **Late-arriving dimension**: criar membro provisório e atualizar quando o cadastro chegar.

## Dimensões de variação lenta (SCD)
| Tipo | Comportamento | Quando |
|---|---|---|
| 0 | nunca muda | atributo fixo (data de nascimento) |
| 1 | sobrescreve | correção de erro; histórico irrelevante |
| 2 | nova linha com `valid_from`, `valid_to`, `is_current` | histórico importa (região do cliente, vendedor) |
| 3 | coluna com valor anterior | só uma mudança anterior interessa |

No tipo 2, a fato guarda a chave substituta vigente **na data do evento**.

## Star schema × snowflake
- **Star**: dimensões desnormalizadas, um join fato→dimensão. Padrão recomendado: mais simples, rápido, amigável a BI.
- **Snowflake**: dimensões normalizadas em subtabelas. Usar só com motivo claro (hierarquia compartilhada e grande, governança, restrição de armazenamento).
- Em dúvida, star.

## Cardinalidade e relacionamentos
- Dimensão → fato: um-para-muitos, filtro da dimensão para a fato.
- Relação muitos-para-muitos (cliente × conta, produto × promoção): resolver com **tabela ponte** (bridge) com peso de alocação, ou redefinir a granularidade.
- Evitar relação fato-fato direta; ligar fatos por dimensões conformadas ("drill across": consultar cada fato separadamente e juntar no nível da dimensão).
- Testar unicidade da chave de cada dimensão e ausência de órfãos na fato.

## Camadas e processo de carga
- **Staging** (cópia fiel da origem) → **core/DW** (modelo dimensional) → **marts** (visões por área) → **camada semântica** (medidas no BI).
- Carregar dimensões antes das fatos; resolver chaves substitutas por lookup; rejeitados vão para tabela de erros.
- Colunas de auditoria: `load_id`, `loaded_at`, `source_system`.
- Cargas incrementais e idempotentes (ver skill `data-engineer`).

## Chaves substitutas e naturais
- **Natural**: identificador do sistema de origem (código do cliente). Pode mudar, ser reutilizado ou colidir entre sistemas. Manter como atributo, nunca como chave de junção da fato.
- **Substituta**: inteiro sequencial sem significado, gerado no DW. Isola o DW de mudanças na origem, viabiliza SCD2 e junções rápidas.
- Integração de múltiplas origens: chave natural composta (`source_system` + código) e tabela de mapeamento para o mesmo cliente em sistemas diferentes.
- Dimensão de data: chave inteira inteligente `YYYYMMDD` é aceitável.
- Nunca reutilizar uma chave substituta; nunca expor a chave substituta como identificador de negócio.

## Performance e integridade
**Performance**
- Chaves inteiras e tipos compactos; evitar texto longo em fatos.
- Particionar fatos grandes por data; índices (ou clustering/sort keys, conforme o motor) nas chaves estrangeiras e no filtro mais usado. Columnstore em SQL Server para fatos grandes.
- Tabelas agregadas (aggregates) ou views materializadas para consultas pesadas e recorrentes, mantendo a fato atômica.
- Evitar `SELECT *`, funções sobre colunas filtradas e joins entre fatos.
- Dimensões enxutas: mover atributos raramente usados e muito largos para dimensão separada.
- Medir antes e depois (plano de execução, tempo, linhas lidas).

**Integridade**
- `PRIMARY KEY` e `UNIQUE` nas dimensões; `NOT NULL` nas chaves da fato.
- Chaves estrangeiras declaradas (ou testes equivalentes se o motor não impõe, como em muitos DWs em nuvem).
- Testes automáticos a cada carga: unicidade, órfãos, nulos, soma de controle, intervalos de SCD2 sem sobreposição nem lacuna.
- Reprocessamento idempotente; auditoria de carga por `load_id`.

## Validações do modelo
- Soma na fato = soma na origem, por período.
- Contagem de linhas da fato = contagem esperada na granularidade declarada.
- Sem chaves nulas ou órfãs.
- Dimensão sem duplicidade de chave natural (exceto SCD2, onde só uma linha corrente).
- Medidas não aditivas não somadas em relatórios.
- Reconciliação com relatório oficial do negócio (ver `bi-business-analyst`).

## Convenções
- Nomes: `dim_cliente`, `fato_vendas`; chaves `sk_cliente`, naturais `cd_cliente`; datas `dt_`; valores `vl_`; quantidades `qt_`.
- Tipos explícitos; moeda e unidade documentadas; fuso horário padronizado.
- Dicionário de dados para cada tabela e coluna, com origem e regra de transformação.

## Entregáveis
1. Matriz de barramento (processos de negócio × dimensões conformadas).
2. Declaração de granularidade por fato.
3. Diagrama do modelo (star) e DDL.
4. Mapeamento origem → destino.
5. Plano de carga e de testes.
6. Dicionário de dados.

## Regras
- Declarar a granularidade antes de listar colunas.
- Não inventar campos da origem; confirmar pelo dicionário ou pelos metadados (ver `erp-data-integration`).
- Sinalizar escolhas e tradeoffs (SCD, snowflake, ponte) e suas premissas.
