import streamlit as st
from core_dados import FERIADOS_GERAIS_PADRAO, NOMES_PROCURADORES
from modulo_distribuicao import pagina_distribuicao
from modulo_escala import pagina_escala
from modulo_ferias import pagina_ferias

st.set_page_config(page_title="Sistema da Procuradoria", page_icon="⚖️", layout="wide")

if "feriados" not in st.session_state:
    st.session_state.feriados = dict(FERIADOS_GERAIS_PADRAO)
if "bloqueios" not in st.session_state:
    st.session_state.bloqueios = {n: set() for n in NOMES_PROCURADORES}
if "pedidos" not in st.session_state:
    st.session_state.pedidos = {n: set() for n in NOMES_PROCURADORES}
if "ultima_semana_por_mes" not in st.session_state:
    st.session_state.ultima_semana_por_mes = {}
if "afastamentos" not in st.session_state:
    st.session_state.afastamentos = []

nav = st.navigation([
    st.Page(pagina_escala, title="Escala Mensal", icon="📅"),
    st.Page(pagina_ferias, title="Férias e Afastamentos", icon="🏖️"),
    st.Page(pagina_distribuicao, title="Distribuição de Processos", icon="📂"),
])
nav.run()
