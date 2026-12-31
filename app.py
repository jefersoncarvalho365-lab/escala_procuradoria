import streamlit as st
from core_dados import FERIADOS_GERAIS_PADRAO, NOMES_PROCURADORES
from core_sheets import carregar_escalas_salvas, ler_aba_como_lista
from modulo_distribuicao import CARGOS_INICIAIS, pagina_distribuicao
from modulo_escala import pagina_escala
from modulo_ferias import pagina_ferias

st.set_page_config(page_title="Sistema da Procuradoria", page_icon="⚖️", layout="wide")


def _inicializar_estado() -> None:
    st.session_state.setdefault("feriados", dict(FERIADOS_GERAIS_PADRAO))
    st.session_state.setdefault("bloqueios", {n: set() for n in NOMES_PROCURADORES})
    st.session_state.setdefault("pedidos", {n: set() for n in NOMES_PROCURADORES})
    st.session_state.setdefault("ultima_semana_por_mes", {})
    st.session_state.setdefault("afastamentos", [])
    st.session_state.setdefault("historico_cargos", list(CARGOS_INICIAIS))
    st.session_state.setdefault("registro_processos", [])
    st.session_state.setdefault("ajustes_retorno", {})
    st.session_state.setdefault("escalas_salvas", {})

    if st.session_state.get("sheets_carregado"):
        return

    dados_af = ler_aba_como_lista("afastamentos")
    if dados_af:
        for item in dados_af:
            item["ativo"] = str(item.get("ativo", "True")).strip().lower() == "true"
        st.session_state.afastamentos = dados_af

    dados_proc = ler_aba_como_lista("registro_processos")
    if dados_proc:
        for item in dados_proc:
            try:
                item["peso"] = float(item.get("peso", 1.0))
            except (TypeError, ValueError):
                item["peso"] = 1.0
        st.session_state.registro_processos = dados_proc

    dados_cargos = ler_aba_como_lista("historico_cargos")
    if dados_cargos:
        st.session_state.historico_cargos = dados_cargos

    dados_aj = ler_aba_como_lista("ajustes_retorno")
    if dados_aj:
        ajustes: dict[str, float] = {}
        for r in dados_aj:
            nome = str(r.get("procurador", "")).strip()
            if nome:
                try:
                    ajustes[nome] = float(r.get("valor", 0.0))
                except (TypeError, ValueError):
                    ajustes[nome] = 0.0
        st.session_state.ajustes_retorno = ajustes

    escalas = carregar_escalas_salvas()
    if escalas:
        st.session_state.escalas_salvas = escalas
        for chave, info in escalas.items():
            if info.get("ultima_semana"):
                st.session_state.ultima_semana_por_mes[chave] = info["ultima_semana"]

    st.session_state.sheets_carregado = True


_inicializar_estado()

with st.sidebar:
    if st.button("🔄 Recarregar do Google Sheets", use_container_width=True):
        st.session_state.pop("sheets_carregado", None)
        st.rerun()

nav = st.navigation([
    st.Page(pagina_escala, title="Escala Mensal", icon="📅"),
    st.Page(pagina_ferias, title="Férias e Afastamentos", icon="🏖️"),
    st.Page(pagina_distribuicao, title="Distribuição de Processos", icon="📂"),
])
nav.run()

