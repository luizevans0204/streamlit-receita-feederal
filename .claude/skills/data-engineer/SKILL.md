---
name: data-engineer
description: Projeta, implementa e testa pipelines ETL/ELT em Python, Pandas e SQL, incluindo cargas incrementais, CDC, processamento em lotes de milhões de registros, logs, retentativas e idempotência. Use ao criar, revisar ou depurar pipelines de dados, cargas, jobs agendados ou rotinas de ingestão e transformação.
---

# Data Engineer

## Quando usar
Criação ou revisão de pipelines de extração, transformação e carga; cargas incrementais; CDC; reprocessamento; performance com grandes volumes; diagnóstico de falhas em jobs de dados.

## Fluxo de trabalho
1. **Entender o contrato**: fonte, destino, volume, frequência, janela de execução, SLA, tolerância a atraso e dono do dado. Perguntar apenas o que não puder ser inferido do código ou dos dados.
2. **Inspecionar antes de codar**: amostrar a fonte, checar tipos, nulos, duplicatas, chaves naturais e timestamps de atualização. Nunca assumir schema.
3. **Escolher a estratégia de carga** (ver abaixo).
4. **Implementar em etapas isoladas**: extract, validate, transform, load. Cada etapa testável sozinha.
5. **Testar** com amostra pequena, depois com volume real.
6. **Documentar** fonte, regras, estratégia de reprocessamento e como operar.

## Estratégias de carga
| Cenário | Estratégia |
|---|---|
| Tabela pequena, sem chave de mudança | Full refresh (truncate + load em transação ou swap de tabelas) |
| Existe coluna confiável de atualização (`updated_at`) | Incremental por watermark, com sobreposição (ex.: reler últimas N horas) |
| Existe chave estável, sem timestamp | Comparação por hash de linha e MERGE/upsert |
| Fonte permite log de mudanças | CDC (log do banco, triggers, ou tabelas de change tracking), aplicando insert/update/delete |
| Deletes na fonte | Soft delete na origem, CDC com delete, ou reconciliação periódica por chaves |

Watermark: gravar o valor só **depois** do commit da carga. Usar `>=` com deduplicação, não `>`, para evitar perder registros com timestamp igual.

## Idempotência
- Rodar duas vezes o mesmo lote deve dar o mesmo resultado.
- Preferir `MERGE`/`INSERT ... ON CONFLICT` a `INSERT` puro.
- Carga por partição: apagar e regravar a partição inteira em uma transação.
- Tabela de staging + swap/merge atômico para o destino final.
- Chave de lote (`batch_id`, `loaded_at`) em cada linha para rastrear e reverter.

## Grandes volumes (milhões de linhas)
- Ler em chunks (`pd.read_sql(..., chunksize=N)`, cursores server-side); nunca `SELECT *` inteiro na memória.
- Filtrar e agregar no banco quando possível; trazer só colunas necessárias.
- Tipos compactos no Pandas: `category`, `int32`, `float32`, datas como `datetime64`. Medir com `df.memory_usage(deep=True)`.
- Evitar `apply` linha a linha; usar operações vetorizadas, `merge`, `groupby`.
- Escrita em lote: `COPY` (PostgreSQL), `bulk insert`/`fast_executemany` (SQL Server), `executemany` com lotes (Oracle). Evitar `to_sql` linha a linha.
- Parquet para intermediários; particionar por data.
- Considerar Polars ou DuckDB quando Pandas não couber na memória.
- Paralelismo apenas com limite explícito de conexões e respeitando o limite da fonte.

## Resiliência
- **Retentativas**: backoff exponencial com jitter, limite de tentativas, apenas para erros transitórios (timeout, 429, 5xx, deadlock). Erros de dado ou de lógica falham de imediato.
- **Transações**: cada lote em uma transação; falha faz rollback do lote, não do job inteiro.
- **Dead-letter**: registros inválidos vão para uma tabela/arquivo de rejeitados com motivo, sem derrubar o lote, com limite de taxa de rejeição que aborta o job.
- **Timeouts** explícitos em conexões e queries.
- **Locks de execução** para impedir duas instâncias do mesmo job.
- Exit code diferente de zero em falha para o agendador perceber.

## Logs e monitoramento
- Módulo `logging` com nível, timestamp e `run_id`; nunca `print`.
- Registrar por etapa: linhas lidas, válidas, rejeitadas, gravadas, duração, watermark inicial e final.
- Tabela de auditoria de execuções (`job`, `run_id`, `inicio`, `fim`, `status`, `linhas`, `erro`).
- Alertas: falha, volume fora do esperado (queda ou pico), atraso de dados (freshness), duração anômala.
- Nunca logar credenciais, tokens ou dados pessoais completos.

## Qualidade e validação
Checagens por lote, antes de promover para o destino:
- Contagem origem × destino (com explicação de diferenças esperadas).
- Unicidade da chave, nulos em colunas obrigatórias, domínios válidos, datas plausíveis.
- Somas de controle de valores monetários.
- Integridade referencial com dimensões.
- Schema drift: falhar ou alertar quando colunas mudam.

## Testes
- Funções de transformação puras, testadas com `pytest` e DataFrames pequenos construídos à mão.
- Casos de borda: vazio, nulos, duplicatas, tipos errados, fuso horário, acentos/encoding, valores negativos.
- Teste de idempotência: rodar duas vezes e comparar resultado.
- Teste de reprocessamento e de falha no meio do lote.
- Teste de integração contra banco descartável (SQLite, container, schema temporário).
- Teste de carga com volume próximo do real antes de ir para produção.

## Estrutura sugerida
```
pipeline/
  config.py        # parâmetros e leitura de variáveis de ambiente
  extract.py
  transform.py     # funções puras
  load.py
  quality.py
  run.py           # orquestra e registra auditoria
tests/
```

## Regras
- Credenciais só por variáveis de ambiente ou gerenciador de segredos.
- Não alterar dados na fonte; extração é somente leitura.
- Antes de operações destrutivas no destino (truncate, drop, delete em massa), confirmar com o usuário e preferir staging + swap.
- Informar premissas feitas e o que não foi testado.
