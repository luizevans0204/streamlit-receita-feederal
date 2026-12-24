# Dicionário de KPIs: Remuneração dos Servidores de SC

**Público:** gestores do Estado de SC. **Decisão apoiada:** entender quanto, onde e com que dispersão o Estado remunera seus servidores.
**Fonte:** dados abertos SC, dataset `remuneracao-servidores` (JSON mensal). **Atualização:** mensal, conforme publicação do portal.
**Campos usados:** Cargo, OrgaoExercicio, UnidadeExercicio, RegimeTrabalho, CargaHorariaCargo, CargaHorariaServidor, Situacao, ValorBruto. Nome e CPF são descartados na ingestão; o painel só exibe agregados.

## Regras globais (valem para todos os KPIs)
1. **Rótulo obrigatório "remuneração bruta"** em todo título, card, eixo e exportação. Só existe `ValorBruto`; não há líquido, descontos nem verbas separadas. Nunca usar apenas "salário".
2. **Ativos x inativos:** `Situacao` é sempre rotulada. Padrão do painel = **ativos**. Nunca somar ativos e inativos sem rótulo; visão combinada só por seleção explícita, com aviso "ativos + inativos (inclui aposentados/pensionistas)". Hoje há ativos em 2026-07..10 e inativos só em 2026-07; por isso inativos não têm série nem variação.
3. **Mediana ao lado da média:** a remuneração tem cauda longa à direita (poucos valores muito altos puxam a média). Toda média aparece com a mediana; se média/mediana > 1,15, exibir nota "média puxada por valores altos".
4. **n mínimo >= 10:** cargo, órgão ou unidade com menos de 10 servidores não exibe média, mediana nem percentil (mostra "n<10"). Protege contra leitura instável e reidentificação.
5. **Valor não informado:** `ValorBruto` nulo ou vazio fica fora de médias/medianas/massa e é contado em KPI próprio (KPI 11). Valor <= 0 é tratado como não informado e também contado.
6. **Aviso permanente de período:** "Não há dados de 2025 no portal. Série disponível: ativos 2026-07 a 2026-10; inativos 2026-07." Sem extrapolar nem estimar.
7. **Duplicidade:** granularidade-base = 1 linha por servidor/vínculo por mês. Contagem é de vínculos; quem tem dois vínculos conta duas vezes (sem nome/CPF não há deduplicação).

## Fichas dos KPIs
Granularidade-base: mês x situação; cortes opcionais: órgão, regime, cargo, faixa. Fonte: `data/processed` (tabela limpa mensal).

| # | KPI | Pergunta de negócio | Fórmula exata | Owner sugerido |
|---|---|---|---|---|
| 1 | Servidores (n) | Quantos vínculos há no mês? | `COUNT(linhas)` no mês, situação e filtros | Gestão de pessoas (SEA) |
| 2 | Remuneração bruta média | Quanto, em média, recebe um servidor? | `SUM(ValorBruto válido) / COUNT(ValorBruto válido)` | Gestão de pessoas |
| 3 | Remuneração bruta mediana | Quanto recebe o servidor "típico"? | `P50(ValorBruto válido)` | Gestão de pessoas |
| 4 | Massa salarial bruta mensal | Quanto o Estado paga em remuneração bruta por mês? | `SUM(ValorBruto válido)` no mês | Fazenda / Planejamento |
| 5 | P10, P90 e razão P90/P10 | Quão desigual é a distribuição? | `P10`, `P90`, `P90 / P10` (percentil linear, valores válidos) | Gestão de pessoas |
| 6 | Variação mês a mês | A massa/média subiu ou caiu vs. mês anterior? | `(X_m / X_m-1) - 1`, X = massa, média, n; só se m-1 existe e é contíguo | Fazenda / Planejamento |
| 7 | Top 10 órgãos por massa | Onde está concentrada a despesa? | Ordena órgãos por `SUM(ValorBruto válido)`; top 10; `% do total = massa_órgão / massa_total` | Fazenda |
| 8 | Top 10 órgãos por média | Quais órgãos têm maior remuneração média? | Ordena por `média`, apenas órgãos com n >= 10; top 10 (exibe mediana e n) | Gestão de pessoas |
| 9 | Distribuição por regime | Qual o perfil contratual da força de trabalho? | por `RegimeTrabalho`: `n`, `% n = n_regime / n_total`, média, mediana, massa | Gestão de pessoas |
| 10 | Distribuição por faixa | Onde se concentram os servidores? | Faixas de `ValorBruto`: até 3k, 3-5k, 5-8k, 8-12k, 12-20k, 20k+; `% = n_faixa / n_válidos` | Gestão de pessoas |
| 11 | % sem valor informado | Quão confiáveis são os números? | `COUNT(ValorBruto nulo ou <=0) / COUNT(linhas) * 100` | Engenharia de dados |

Detalhes por KPI (fonte/agregado, limiares, caveats):

**1. Servidores (n)** — Agregado: contagem por mês x situação. Alerta: variação > +-5% m/m = amarelo; > +-10% = vermelho (checar carga incompleta antes de interpretar). Caveat: conta vínculos, não pessoas; inclui apenas quem consta no arquivo do mês.

**2. Média** — Agregado: soma e contagem de válidos por mês. Referência: mês anterior (sem meta definida; não inventar meta). Alerta: média/mediana > 1,15 = nota de cauda longa. Caveat: bruta; sensível a outliers; nunca média de médias entre órgãos (recalcular soma/contagem).

**3. Mediana** — Mesma base da média; calculada sobre a linha-base, nunca a partir de agregados. Caveat: mediana de grupo não soma nem faz média para o total.

**4. Massa salarial bruta** — Alerta: variação m/m > +-3% = amarelo; > +-6% = vermelho, e só se n também for comparável. Caveat: exclui valores não informados (subestima se KPI 11 alto); não é custo total do Estado (sem encargos, sem líquido, só o que o portal publica).

**5. P10/P90 e razão** — Agregado: percentis por mês x situação. Alerta: razão > 8 = destacar; variação da razão > 10% m/m = revisar. Caveat: comparar apenas grupos com n >= 10; razão alta pode refletir mix de carreiras, não injustiça.

**6. Variação m/m** — Só entre meses consecutivos presentes no dataset (ex.: 2026-08 vs 2026-07). Mês sem predecessor mostra "n/d", nunca zero. Nunca comparar ativos com inativos. Não calcular variação anual (não há 2025). Caveat: mês parcial ou carga incompleta distorce; checar KPI 1 e 11.

**7. Top 10 por massa** — Sem exigência de n mínimo (soma é estável), mas exibir n ao lado. Alerta: órgão > 20% da massa total = destacar concentração. Caveat: massa reflete tamanho do órgão; não indica "melhor/pior pago".

**8. Top 10 por média** — n >= 10 obrigatório; mostrar n, mediana e P90. Caveat: órgãos pequenos com carreiras de topo dominam o ranking; ler junto com o KPI 7. Não normaliza por cargo/carga horária.

**9. Regime de trabalho** — Mostrar categorias como vêm da fonte; agrupar regimes com n < 10 em "Outros (n<10)". Caveat: nomenclatura pode variar entre meses; padronizar na ingestão (trim, caixa) e registrar o mapeamento.

**10. Faixas** — Intervalos fechados à esquerda e abertos à direita (3.000 entra em 3-5k). Mostrar n e %; barras ordenadas pela faixa, não por tamanho. Alerta: 20k+ > 10% do n = revisar. Caveat: faixa nominal, sem correção de inflação; valores <= 0 ou nulos ficam fora (aparecem no KPI 11).

**11. % sem valor** — Limiares: <= 1% verde; 1-5% amarelo; > 5% vermelho (exibir faixa de confiança na página). Caveat: se > 5%, médias e massa recebem aviso "base incompleta".

## Perguntas que o painel NÃO consegue responder
- **Líquido e descontos:** quanto o servidor leva para casa, impostos, previdência, consignados. Só há `ValorBruto`.
- **Composição da remuneração:** salário-base x gratificações x verbas indenizatórias x teto. Não há detalhamento por verba.
- **Série 2025 e evolução longa:** comparação com 2025, variação anual, tendência de 12 meses, impacto de reajustes. O portal só tem 2026-07..10 (ativos) e 2026-07 (inativos), além de arquivos antigos (2022, 2023) fora do período do painel e não contíguos.
- **Efeito de reajuste/ingressos/desligamentos:** sem identificador de pessoa não há rastreio individual (nomes e CPF descartados).
- **Equidade (gênero, raça, idade), tempo de serviço, escolaridade:** campos ausentes.
- **Remuneração por hora:** `CargaHorariaCargo/Servidor` existe, mas qualidade não validada; não é KPI até haver validação.
- **Inativos em série:** apenas um mês; sem variação nem tendência.

## Validação e governança
- Reconciliar n e massa de cada mês com o total do arquivo JSON bruto (antes da limpeza); diferenças = linhas descartadas, registradas em log.
- Casos de borda: valor zero/negativo, nulo, regime vazio, órgão com grafia diferente entre meses.
- Aprovação das definições: registrar responsável, data e versão deste documento (v1.0, pendente de aprovação dos owners).
- Não validado: aderência com algum relatório oficial de folha (nenhum de referência foi fornecido).
