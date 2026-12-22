# Arrecadação Federal por UF — Dashboard

Dashboard executivo em Streamlit com a arrecadação de tributos e contribuições federais por Unidade da Federação, de 2000 até o mês mais recente publicado pela Receita Federal.

**App publicado:** https://app-receita-feederal.streamlit.app/

## O que o dashboard mostra

**Resumo executivo**
- Último mês contra o mesmo mês do ano anterior (YoY) e contra o mês anterior (MoM).
- Acumulado do ano (YTD) contra o mesmo intervalo do ano anterior.
- Média móvel de 12 meses, melhor e pior mês do período.
- Concentração: participação das 5 maiores UFs e índice HHI.
- Projeção do ano corrente, com cenários baixo e alto, e meta opcional.
- Frases de insight geradas automaticamente a partir dos dados.

**Abas:** Tendência, Sazonalidade, Geografia (UF e regiões), Mix de tributos (composição e curva ABC), Drivers da variação (cascata), Anomalias, Comparador, Dados (com download em CSV) e Metodologia.

Filtros na barra lateral: período, UF, família de tributo e tributo.

## Fonte dos dados

Arrecadação por Estado, da Receita Federal do Brasil, publicada no portal de dados abertos:

- Catálogo: https://dados.gov.br/dados/conjuntos-dados/resultado-da-arrecadacao
- Arquivo: https://www.gov.br/receitafederal/dados/arrecadacao-estado.csv

O arquivo usa `;` como separador, encoding latin-1 e mistura formatos numéricos nos anos antigos. A conversão está documentada na aba Metodologia e em `services/arrecadacao.py`.

### Atualização

- O app consulta a fonte oficial na primeira abertura e a cada 12 horas. Se a Receita estiver fora do ar, usa a última versão salva e mostra um aviso.
- O botão **Atualizar dados** força um novo download.
- Um novo mês só aparece quando a Receita o publica.
- `data/arrecadacao-estado.csv` é a cópia de reserva versionada neste repositório. No Streamlit Community Cloud o disco é temporário, então o download feito pelo app não persiste entre reinícios.

## Como rodar localmente

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run dashboard.py
```

Não há segredos nem variáveis de ambiente: a fonte é pública.

## Testes

```bash
python tests/test_indicadores.py   # cálculos comparados com pandas direto do CSV cru
python tests/test_app.py           # AppTest: filtros padrão, filtro vazio, UF única, avisos
```

## Estrutura

```
dashboard.py              # app Streamlit (ponto de entrada)
services/
  arrecadacao.py          # download, leitura e tratamento do CSV
  indicadores.py          # cálculos (funções puras, sem Streamlit)
components/
  secoes.py               # uma função por aba
  graficos.py             # gráficos Altair (paleta Okabe-Ito)
  format.py               # formatação pt-BR (R$, mil/mi/bi/tri, datas)
tests/                    # testes dos indicadores e do app
data/arrecadacao-estado.csv
app.py, test.py           # calculadora de IMC, exemplo independente do dashboard
```

## Limitações dos dados

- **Valores nominais.** Não há correção pela inflação.
- **Quebra de série em 2013.** A receita previdenciária só entra a partir de 2013, o que torna comparações antes e depois desse ano não equivalentes.
- **Dado atípico do DF em 2025.** O total anual do Distrito Federal sobe para R$ 583,5 bi, contra R$ 184,1 bi em 2024, principalmente em receita previdenciária e IRRF sobre rendimentos do trabalho. O dashboard sinaliza o caso, e a causa não está confirmada. Verifique com a Receita Federal.
- **2001–2002.** O arquivo traz vírgula como separador de milhar nesses anos. Um valor com exatamente três casas decimais seria lido como milhar.
- A projeção do ano é uma extrapolação sazonal e não prevê mudanças de política nem receitas extraordinárias.

## Deploy

Publicado no Streamlit Community Cloud a partir da branch `main`, com `dashboard.py` como arquivo principal. Cada `git push` na `main` redeploya o app.
