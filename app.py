import streamlit as st
from core_sheets import ler_aba_como_lista
from modulo_distribuicao import CARGOS_INICIAIS, pagina_distribuicao
from modulo_ferias import pagina_ferias

st.set_page_config(page_title="Procuradoria — Escala e Distribuição", layout="wide")


def _carregar_estado_inicial() -> None:
    st.session_state.setdefault("feriados", set())
    st.session_state.setdefault("afastamentos", [])
    st.session_state.setdefault("historico_cargos", list(CARGOS_INICIAIS))
    st.session_state.setdefault("registro_processos", [])
    st.session_state.setdefault("ajustes_retorno", {})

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

    st.session_state.sheets_carregado = True


_carregar_estado_inicial()

with st.sidebar:
    st.title("Procuradoria Jurídica")
    pagina = st.radio(
        "Navegação",
        ["Férias e Afastamentos", "Distribuição de Processos"],
    )
    if st.button("Recarregar do Google Sheets"):
        st.session_state.pop("sheets_carregado", None)
        st.rerun()

if pagina == "Férias e Afastamentos":
    pagina_ferias()
else:
    pagina_distribuicao()
