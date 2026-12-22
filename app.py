import pandas as pd
import streamlit as st

FAIXAS = [
    (0.0, 18.5, "Abaixo do peso"),
    (18.5, 25.0, "Peso normal"),
    (25.0, 30.0, "Sobrepeso"),
    (30.0, 35.0, "Obesidade grau I"),
    (35.0, 40.0, "Obesidade grau II"),
    (40.0, float("inf"), "Obesidade grau III"),
]


def calcular_imc(peso_kg: float, altura_m: float) -> float:
    return peso_kg / (altura_m**2)


def classificar(imc: float) -> str:
    for inicio, fim, nome in FAIXAS:
        if inicio <= imc < fim:
            return nome
    return "Indefinido"


def fmt(valor: float, casas: int = 1) -> str:
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


st.set_page_config(page_title="Calculadora de IMC", page_icon=":material/monitor_weight:")

with st.sidebar:
    st.title("Calculadora de IMC")
    st.caption("Índice de Massa Corporal = peso (kg) ÷ altura² (m)")
    with st.form("dados"):
        peso = st.number_input("Peso (kg)", min_value=1.0, max_value=500.0, value=70.0, step=0.5)
        altura_cm = st.number_input("Altura (cm)", min_value=50, max_value=250, value=170, step=1)
        calcular = st.form_submit_button("Calcular", type="primary", width="stretch")

st.title("Seu IMC")

imc = calcular_imc(peso, altura_cm / 100)
categoria = classificar(imc)

col1, col2 = st.columns(2)
col1.metric("IMC", fmt(imc))
col2.metric("Classificação", categoria)

normal_min = 18.5 * (altura_cm / 100) ** 2
normal_max = 24.9 * (altura_cm / 100) ** 2
st.info(f"Peso ideal para sua altura: {fmt(normal_min)} kg a {fmt(normal_max)} kg.")

if categoria == "Peso normal":
    st.success("Você está na faixa de peso normal.")
elif categoria == "Abaixo do peso":
    st.warning("Você está abaixo do peso.")
else:
    st.warning(f"Classificação: {categoria}.")

st.subheader("Tabela de referência")
tabela = pd.DataFrame(
    {
        "Faixa de IMC": ["< 18,5", "18,5 – 24,9", "25,0 – 29,9", "30,0 – 34,9", "35,0 – 39,9", "≥ 40,0"],
        "Classificação": [f[2] for f in FAIXAS],
    }
)
st.dataframe(
    tabela.style.apply(
        lambda linha: ["background-color: #d1e7dd; color: #000" if linha["Classificação"] == categoria else "" for _ in linha],
        axis=1,
    ),
    hide_index=True,
    width="stretch",
)

st.caption("O IMC é apenas uma referência e não substitui avaliação médica.")
