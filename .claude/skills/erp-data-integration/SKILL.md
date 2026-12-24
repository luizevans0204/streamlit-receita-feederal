---
name: erp-data-integration
description: Integra e extrai dados de ERPs (TOTVS RM, Protheus, Datasul, SAP S/4HANA, Consinco) via APIs REST ou acesso direto a bancos (SQL Server, PostgreSQL, Oracle, MySQL, DB2, Progress OpenEdge), com mapeamento de campos, regras de negócio, conciliação financeira/contábil e segurança de credenciais. Use ao conectar sistemas ao ERP, mapear tabelas e campos, ou conciliar valores entre ERP e outros sistemas.
---

# ERP Data Integration

## Regra de ouro: não inventar
Nunca afirmar nome de endpoint, tabela, coluna, código de status ou regra de negócio de um ERP sem evidência. Fontes aceitas, em ordem:
1. Dicionário de dados, documentação ou Swagger/OpenAPI fornecido pelo usuário.
2. Metadados lidos do próprio sistema (`INFORMATION_SCHEMA`, `sys.tables`, `ALL_TAB_COLUMNS`, `\d`, `SYSCAT`, tabelas `_File`/`_Field` do OpenEdge, `$metadata` OData no SAP).
3. Amostras reais dos dados.
4. Documentação oficial pesquisada (citar a fonte).

Se não houver evidência, dizer "não confirmado" e propor a consulta de metadados que resolve a dúvida. Nomes conhecidos de memória (ex.: prefixos de tabelas do Protheus como `SA1`, `SE1`, `SF2`) são apenas **hipóteses** a validar no ambiente: dicionários variam por versão e customização (`SX2`, `SX3` no Protheus).

## Fluxo de trabalho
1. **Mapear o cenário**: ERP, versão, módulo, ambiente (produção/homologação), método de acesso permitido (API, view, replicação, arquivo), volume e frequência.
2. **Descobrir o modelo**: listar tabelas/entidades candidatas, colunas, chaves, índices e relacionamentos pelos metadados.
3. **Validar com amostras**: conferir chave, tipos, status, datas e valores com poucos registros reais.
4. **Documentar o mapeamento** (tabela abaixo) e validar regras com a área de negócio.
5. **Implementar extração somente leitura**, incremental quando possível.
6. **Conciliar** com o relatório oficial do ERP antes de entregar.

## Documento de mapeamento
| Campo destino | Origem (tabela.coluna / endpoint.campo) | Tipo origem | Transformação | Regra de negócio | Confirmado por |
|---|---|---|---|---|---|

Registrar também: filtros obrigatórios (empresa, filial, registros deletados, status cancelado), tratamento de nulos, moeda, fuso horário.

## Peculiaridades comuns a verificar (não presumir)
- **Multiempresa/multifilial**: filtro por empresa/filial/coligada em quase toda consulta.
- **Exclusão lógica**: colunas de flag de deleção ou status de registro; ignorar deletados costuma ser obrigatório.
- **Datas** guardadas como texto (`YYYYMMDD`) ou com sentinelas ("vazio" = data zero).
- **Campos de tamanho fixo** com espaços à direita; chaves compostas com padding.
- **Valores monetários**: casas decimais, moeda, conversão, impostos embutidos ou separados.
- **Customizações**: campos e tabelas próprias do cliente (prefixos como `Z`/`U`/`custom`); perguntar.
- **Versões**: nomes e estrutura mudam entre releases.

## APIs REST
- **Autenticação**: ler do ambiente; suportar o esquema que a documentação do ERP indicar (Basic, token Bearer, OAuth2 client credentials). Renovar token antes de expirar e tratar 401 com uma única tentativa de reautenticação.
- **Paginação**: seguir o mecanismo documentado (page/pageSize, cursor, `next`, `$top/$skip`). Parar quando a página vier vazia ou sem link seguinte; guardar proteção contra loop infinito.
- **Rate limit**: respeitar cabeçalhos de limite/`Retry-After`; backoff exponencial em 429/503; limitar concorrência.
- **Resiliência**: timeout explícito, retentativa só para erros transitórios, idempotência nas gravações (chave de idempotência ou verificação prévia).
- **Filtros incrementais** por data de alteração se a API oferecer; senão, janela deslizante com deduplicação.
- Registrar request id, status e duração; mascarar tokens nos logs.

## Acesso direto a banco
- Usuário **somente leitura**, de preferência sobre views ou réplica; evitar consultas pesadas no horário de operação do ERP.
- Em SQL Server, usar `WITH (NOLOCK)` só quando aceitável e documentado, ciente de leitura suja; preferir snapshot isolation se disponível.
- Driver por banco: `pyodbc`/`mssql+pyodbc` (SQL Server), `psycopg` (PostgreSQL), `oracledb` (Oracle), `mysqlclient`/`pymysql` (MySQL), `ibm_db` (DB2), ODBC/JDBC do Progress (OpenEdge). Confirmar versão do driver e dialeto SQL (OpenEdge SQL-92 tem limitações).
- Paginação por chave (`WHERE id > :last ORDER BY id`) em vez de `OFFSET` em tabelas grandes.
- Atenção a collation, encoding e `CHAR` com padding ao fazer joins entre bancos.

## Conciliação financeira e contábil
1. Definir **o que** concilia: títulos a receber/pagar, movimento bancário, notas fiscais, lançamentos contábeis, saldos.
2. Definir **a fonte da verdade** e a data de corte.
3. Comparar em três níveis: **total** por período, **por chave** (documento/título), **por linha**.
4. Classificar diferenças: só na origem, só no destino, valor divergente, data divergente, duplicado.
5. Verificar: débitos = créditos, saldo inicial + movimento = saldo final, soma de parcelas = valor do título, baixas e estornos, impostos retidos, juros/multas/descontos.
6. Entregar relatório de divergências com chave, valores de ambos os lados e hipótese de causa; diferença residual explicada, não escondida.

## Segurança
- Segredos em variáveis de ambiente/cofre; nunca em código, notebooks, commits ou logs. `.env` no `.gitignore`.
- Mínimo privilégio; contas de serviço dedicadas; rotação de credenciais.
- TLS obrigatório; validar certificados.
- Mascarar dados pessoais e sensíveis (CPF/CNPJ, salários) quando não forem necessários; observar a LGPD.
- Não executar escrita no ERP sem confirmação explícita e ambiente de homologação testado.

## Tratamento de falhas
- Distinguir erro de rede/transitório, de autenticação, de dado e de regra.
- Lote com falha parcial: registrar rejeitados com motivo e permitir reprocesso.
- Alertar mudança de schema (coluna sumiu, tipo mudou).
- Nunca mascarar erro com valor padrão silencioso.

## Entregáveis típicos
Mapeamento de campos; script/serviço de extração; consultas de metadados usadas; relatório de conciliação; checklist de validação com o negócio; lista de premissas e pontos **não confirmados**.
