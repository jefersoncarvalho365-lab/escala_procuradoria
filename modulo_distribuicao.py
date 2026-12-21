from datetime import date
import streamlit as st
from core_dados import NOMES_PROCURADORES
from modulo_ferias import afastamentos_ativos_para_distribuicao


def pagina_distribuicao() -> None:
    st.title("Distribuição de Processos (Base)")
    st.caption("Consome automaticamente os afastamentos ativos e as janelas de parar/retomar processos.")

    data_ref = st.date_input("Data de referência para distribuição", value=date(2027, 1, 15))
    bloqueados = afastamentos_ativos_para_distribuicao(
        st.session_state.afastamentos,
        data_ref,
        st.session_state.feriados,
    )

    if bloqueados:
        st.warning("Fora da distribuição nesta data:")
        for nome, info in bloqueados.items():
            st.write(
                f"• **{nome}** ({info['tipo']}) — parou em {info['parar_processos'].strftime('%d/%m/%Y')}, "
                f"retoma em {info['retomar_processos'].strftime('%d/%m/%Y')}"
            )
    else:
        st.success("Nenhum procurador bloqueado por férias/afastamento nesta data.")

    elegiveis = [n for n in NOMES_PROCURADORES if n not in bloqueados]
    st.markdown("**Elegíveis para receber processo:**")
    for n in elegiveis:
        st.write(f"• {n}")
