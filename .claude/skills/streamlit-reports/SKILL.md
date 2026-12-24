---
name: streamlit-reports
description: Constrói relatórios, dashboards e integrações de dados (SQL, APIs REST, Google Sheets, CSV/Excel) em Streamlit. Use ao criar ou alterar páginas, KPIs, gráficos, filtros, exportações, st.connection, secrets, cache ou deploy de apps Streamlit.
---

# Streamlit: relatórios e integrações

Docs oficiais: https://docs.streamlit.io/ (API: /develop/api-reference, conexões: /develop/concepts/connections/connecting-to-data, cache: /develop/concepts/architecture/caching).
Versão instalada neste projeto: Streamlit 1.69 (venv em `.venv`). Confirme com `.venv\Scripts\python.exe -m pip show streamlit` antes de usar API nova. Em dúvida sobre uma função, consulte a doc (Context7 `/websites/streamlit_io` ou a URL acima) em vez de lembrar de memória.

## Fluxo

1. Entenda o relatório: pergunta de negócio, público, métricas, fonte de dados, frequência de atualização.
2. Defina a fonte e a integração (seção abaixo). Nunca coloque credenciais no código.
3. Estruture o app em camadas (seção Estrutura).
4. Implemente com cache, filtros e exportação.
5. Rode e verifique: `.venv\Scripts\python.exe -m streamlit run app.py`. Para teste sem navegador use `streamlit.testing.v1.AppTest`.

## Estrutura recomendada

```
app.py                  # st.navigation + st.set_page_config
pages/                  # uma função/arquivo por relatório (st.Page)
services/               # acesso a dados e integrações (sem código de UI)
  db.py  api.py  sheets.py
components/             # blocos de UI reutilizáveis (kpis, filtros, export)
.streamlit/
  config.toml           # tema
  secrets.toml          # NUNCA versionar (adicione ao .gitignore)
requirements.txt
```

Regra: UI chama `services/*`; `services/*` não importa `streamlit` exceto para cache/connection.

## Integrações

### SQL (Postgres, MySQL, SQLite, Supabase…)
`pip install "streamlit[sql]"` e o driver (`psycopg2-binary`, `pymysql`).

```toml
# .streamlit/secrets.toml
[connections.vendas]
url = "postgresql://user:senha@host:5432/db"
```

```python
conn = st.connection("vendas", type="sql")
df = conn.query("SELECT * FROM pedidos WHERE data >= :ini", params={"ini": ini}, ttl="10m")
```

- Sempre `params=` (nunca f-string em SQL).
- Defina `ttl` em produção; sem ele o cache nunca expira.
- Conexão velha: `conn.reset()`. Ambientes múltiplos: `st.connection("env:DB_CONN", "sql")`.
- Escrita: `with conn.session as s: s.execute(text(...), params=...); s.commit()`.

### API REST
```python
@st.cache_data(ttl="15m", show_spinner="Carregando…")
def buscar_pedidos(ini: str) -> pd.DataFrame:
    r = requests.get(URL, headers={"Authorization": f"Bearer {st.secrets['api']['token']}"},
                     params={"ini": ini}, timeout=30)
    r.raise_for_status()
    return pd.DataFrame(r.json()["items"])
```
Sempre `timeout`, `raise_for_status`, paginação explícita e tratamento de erro com `st.error`.

### Google Sheets / arquivos
Use a conexão instalável `streamlit-gsheets` (`st.connection("gsheets", type=GSheetsConnection)`) ou `gspread`. Para CSV/Excel: `st.file_uploader` + `pd.read_csv` / `pd.read_excel` (`openpyxl`).

### Conexão customizada
Estenda `streamlit.connections.BaseConnection`, implemente `_connect()` e métodos de leitura com `@st.cache_data(ttl=...)`. Precedência de config: kwargs > secrets > config do provedor.

### Outros sistemas (n8n, Supabase, Stripe, webhooks)
Trate como API REST em `services/`. Segredos via `st.secrets` ou variável de ambiente.

## Cache (obrigatório)

- `@st.cache_data(ttl=...)`: DataFrames e resultados serializáveis.
- `@st.cache_resource`: clientes, engines, modelos (objetos não serializáveis).
- Não use `st.cache_data` em função com efeito colateral.
- Botão "Atualizar": `st.cache_data.clear()` + `st.rerun()`.

## Componentes de relatório

- Layout: `st.set_page_config(layout="wide")`, `st.columns`, `st.tabs`, `st.container(border=True)`, `st.expander`; páginas com `st.navigation([st.Page(...)])`.
- KPIs: `st.metric(label, value, delta)` em colunas.
- Filtros: widgets na `st.sidebar` ou em `st.form` (evita rerun a cada clique). Persistência com `key=` e `st.session_state`.
- Tabelas: `st.dataframe(df, column_config={...}, hide_index=True)` com `st.column_config.NumberColumn(format=...)`, `ProgressColumn`, `LineChartColumn`. Edição: `st.data_editor`.
- Gráficos: `st.line_chart`/`bar_chart`/`area_chart` para simples; Altair (`st.altair_chart`) ou Plotly (`st.plotly_chart`) para controle fino.
- Estados: `st.spinner`, `st.status`, `st.empty`; trate DataFrame vazio com `st.info`.

## Exportação

```python
st.download_button("Baixar CSV", df.to_csv(index=False).encode("utf-8-sig"),
                   file_name="relatorio.csv", mime="text/csv")
```
Excel: gere em `io.BytesIO` com `pd.ExcelWriter(buf, engine="openpyxl")`. PDF: `reportlab` ou `weasyprint`, entregue com `download_button`.

## Formatação pt-BR

Valores monetários e datas devem aparecer como `R$ 1.234,56` e `dd/mm/aaaa`. Use `column_config` (`format="dd/MM/yyyy"`) ou uma função `fmt_brl(valor)` central em `components/format.py`. Escreva rótulos de UI em português.

## Segurança

- `.streamlit/secrets.toml` e `.env` fora do git.
- Acesso somente leitura ao banco sempre que possível; usuário do banco com privilégio mínimo.
- Nunca interpole input do usuário em SQL.
- Autenticação: `st.login` / `st.user` (OIDC) quando o relatório for restrito.

## Deploy

Community Cloud (secrets pela UI), Docker (`streamlit run app.py --server.port 8501`), ou Hostinger VPS. Fixe versões em `requirements.txt`.

## Checklist antes de entregar

- [ ] Sem credenciais no código
- [ ] `ttl` em todo acesso a dados
- [ ] Filtros, estado vazio e erro tratados
- [ ] Números conferem com a fonte (amostra manual)
- [ ] Exportação funciona
- [ ] App roda sem exceção em `streamlit run` (ou `AppTest`)
