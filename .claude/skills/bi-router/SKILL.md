---
name: bi-router
description: Orienta análise de dados e construção de dashboards conforme a plataforma alvo (Streamlit/Web, Power BI PBIP/DAX, Planilhas ou SQL/BI visual). Use sempre que o usuário pedir para analisar dados, criar medidas, modelar KPIs ou montar um dashboard.
---

# Roteamento de Stack de BI

Antes de gerar código ou estrutura visual, identifique a entrega alvo pelo contexto dos arquivos abertos no VS Code:

1. **Web Interativo (Streamlit / React / HTML):**
   - Para **Streamlit**: estruture com `st.set_page_config(layout="wide")`, colunas (`st.columns`), `@st.cache_data` para leitura de dados, métricas no topo (`st.metric`) e gráficos interativos (Plotly).
   - Para **HTML/React**: aplique hierarquia visual limpa (cards de KPI no topo, filtros globais, gráficos de tendência no meio e tabela detalhada na base).

2. **Power BI (PBIP / TMDL / DAX):**
   - Edite arquivos `.tmdl` ou `.bim` preservando indentação e metadados.
   - Escreva medidas DAX formatadas com `DIVIDE()`, variáveis (`VAR`/`RETURN`) e sem colunas calculadas desnecessárias.

3. **Excel / Google Sheets:**
   - Entregue fórmulas nativas (`QUERY`, `SUMIFS`, `XLOOKUP`, `FILTER`) ou scripts Python (`openpyxl`/`pandas`) para gerar abas formatadas.

4. **Looker / Metabase / Tableau:**
   - Entregue a query SQL otimizada (CTEs legíveis e granularidade explícita) e a especificação dos campos (Dimensões, Métricas, Filtros e Tipo de Gráfico).
