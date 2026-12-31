import json
import uuid
from datetime import date, timedelta
import streamlit as st
from core_dados import (
    NOMES_PROCURADORES,
    proximo_dia_util,
    subtrair_dias_uteis,
    ultimo_dia_mes,
)
from core_sheets import CABECALHOS_PADRAO, sobrescrever_aba

TIPOS_AFASTAMENTO = [
    "Férias",
    "Licença-prêmio",
    "Licença médica",
    "Licença maternidade/paternidade",
    "Afastamento legal",
    "Outro",
]


def _persistir_afastamentos() -> None:
    sobrescrever_aba(
        "afastamentos",
        CABECALHOS_PADRAO["afastamentos"],
        st.session_state.afastamentos,
    )


def calcular_janelas_afastamento(
    inicio: date,
    fim: date,
    feriados: dict[date, str],
) -> dict[str, date]:
    retorno = proximo_dia_util(fim + timedelta(days=1), feriados)
    parar_processos = subtrair_dias_uteis(inicio, 5, feriados)
    retomar_processos = subtrair_dias_uteis(retorno, 3, feriados)
    return {
        "inicio": inicio,
        "fim": fim,
        "retorno": retorno,
        "parar_processos": parar_processos,
        "retomar_processos": retomar_processos,
    }


def obter_bloqueios_de_afastamentos(afastamentos: list[dict]) -> dict[str, set[date]]:
    bloqueios_auto: dict[str, set[date]] = {}
    for item in afastamentos:
        if not item.get("ativo", True):
            continue
        proc = item["procurador"]
        atual = date.fromisoformat(str(item["inicio"])[:10])
        fim = date.fromisoformat(str(item["fim"])[:10])
        while atual <= fim:
            bloqueios_auto.setdefault(proc, set()).add(atual)
            atual += timedelta(days=1)
    return bloqueios_auto


def afastamentos_ativos_para_distribuicao(
    afastamentos: list[dict],
    data_referencia: date,
    feriados: dict[date, str],
) -> dict[str, dict]:
    bloqueados = {}
    for item in afastamentos:
        if not item.get("ativo", True):
            continue
        j = calcular_janelas_afastamento(
            date.fromisoformat(str(item["inicio"])[:10]),
            date.fromisoformat(str(item["fim"])[:10]),
            feriados,
        )
        if j["parar_processos"] <= data_referencia < j["retomar_processos"]:
            bloqueados[item["procurador"]] = {
                "tipo": item["tipo"],
                "parar_processos": j["parar_processos"],
                "retomar_processos": j["retomar_processos"],
                "id": item["id"],
            }
    return bloqueados


def _intercepta_mes(janelas: dict[str, date], ano: int, mes: int) -> bool:
    primeiro = date(ano, mes, 1)
    ultimo = ultimo_dia_mes(ano, mes)
    ini_j = min(janelas["inicio"], janelas["parar_processos"])
    fim_j = max(janelas["fim"], janelas["retorno"])
    return ini_j <= ultimo and fim_j >= primeiro


def montar_texto_rodape_afastamentos(
    afastamentos: list[dict],
    ano: int,
    mes: int,
    feriados: dict[date, str],
    observacoes_usuario: str = "",
) -> str:
    avisos = []
    for item in afastamentos:
        if not item.get("ativo", True):
            continue
        j = calcular_janelas_afastamento(
            date.fromisoformat(str(item["inicio"])[:10]),
            date.fromisoformat(str(item["fim"])[:10]),
            feriados,
        )
        if not _intercepta_mes(j, ano, mes):
            continue
        avisos.append(
            f"{item['tipo']} — {item['procurador']}: "
            f"{j['inicio'].strftime('%d/%m')} a {j['fim'].strftime('%d/%m')} "
            f"(parar processos: {j['parar_processos'].strftime('%d/%m')}; "
            f"retomar: {j['retomar_processos'].strftime('%d/%m')})"
        )

    partes = []
    if observacoes_usuario.strip():
        partes.append(observacoes_usuario.strip())
    if avisos:
        partes.append("Afastamentos: " + " | ".join(avisos) + ".")
    return " // ".join(partes)


def gerar_relatorio_afastamentos_texto(
    afastamentos: list[dict],
    feriados: dict[date, str],
    ano: int,
    procurador_filtro: str = "Todos",
    apenas_ativos: bool = True,
) -> str:
    linhas = [f"RELATÓRIO DE FÉRIAS E AFASTAMENTOS — {ano}", "=" * 54]
    encontrou = False
    for item in afastamentos:
        if apenas_ativos and not item.get("ativo", True):
            continue
        if procurador_filtro != "Todos" and item["procurador"] != procurador_filtro:
            continue
        j = calcular_janelas_afastamento(
            date.fromisoformat(str(item["inicio"])[:10]),
            date.fromisoformat(str(item["fim"])[:10]),
            feriados,
        )
        if j["inicio"].year != ano and j["fim"].year != ano:
            continue
        encontrou = True
        status = "ATIVO" if item.get("ativo", True) else "SUSPENSO"
        linhas.append(
            f"- {item['procurador']} | {item['tipo']} [{status}]\n"
            f"  Período: {j['inicio'].strftime('%d/%m/%Y')} a {j['fim'].strftime('%d/%m/%Y')} "
            f"(retorno: {j['retorno'].strftime('%d/%m/%Y')})\n"
            f"  Processos: parar em {j['parar_processos'].strftime('%d/%m/%Y')} | "
            f"retomar em {j['retomar_processos'].strftime('%d/%m/%Y')}"
        )
        if item.get("observacao"):
            linhas.append(f"  Obs.: {item['observacao']}")
    if not encontrou:
        linhas.append("Nenhum registro encontrado para o filtro selecionado.")
    return "\n".join(linhas)


def pagina_ferias() -> None:
    st.title("Férias e Afastamentos")
    st.caption(
        "Fonte única para a Escala (bloqueio automático e rodapé) e para a Distribuição de Processos."
    )

    feriados = st.session_state.feriados

    with st.form("form_lancar_afastamento", clear_on_submit=False):
        c1, c2, c3, c4 = st.columns([1.6, 1.3, 1.1, 1.1])
        with c1:
            proc = st.selectbox("Procurador", NOMES_PROCURADORES)
        with c2:
            tipo = st.selectbox("Tipo de afastamento", TIPOS_AFASTAMENTO)
        with c3:
            dt_ini = st.date_input("Início", value=date(2027, 1, 1))
        with c4:
            dt_fim = st.date_input("Fim", value=date(2027, 1, 15))
        obs = st.text_input("Observação (opcional)", placeholder="Portaria, remarcação, substituição...")
        if st.form_submit_button("Lançar afastamento", type="primary"):
            if dt_fim < dt_ini:
                st.error("A data final não pode ser anterior à data inicial.")
            else:
                st.session_state.afastamentos.append({
                    "id": uuid.uuid4().hex[:8],
                    "procurador": proc,
                    "tipo": tipo,
                    "inicio": dt_ini.isoformat(),
                    "fim": dt_fim.isoformat(),
                    "observacao": obs.strip(),
                    "ativo": True,
                })
                _persistir_afastamentos()
                st.rerun()

    st.divider()
    f1, f2 = st.columns([1.5, 1.5])
    with f1:
        filtro_proc = st.selectbox("Filtrar por procurador", ["Todos"] + NOMES_PROCURADORES)
    with f2:
        filtro_status = st.selectbox("Status", ["Todos", "Ativos", "Suspensos"])

    for item in list(st.session_state.afastamentos):
        if filtro_proc != "Todos" and item["procurador"] != filtro_proc:
            continue
        if filtro_status == "Ativos" and not item.get("ativo", True):
            continue
        if filtro_status == "Suspensos" and item.get("ativo", True):
            continue

        j = calcular_janelas_afastamento(
            date.fromisoformat(str(item["inicio"])[:10]),
            date.fromisoformat(str(item["fim"])[:10]),
            feriados,
        )
        status_txt = "ATIVO" if item.get("ativo", True) else "SUSPENSO"
        with st.container(border=True):
            col_i, col_a = st.columns([4.2, 1.8])
            with col_i:
                st.markdown(
                    f"**{item['procurador']}** — `{item['tipo']}` • **{status_txt}**  \n"
                    f"Período: **{j['inicio'].strftime('%d/%m/%Y')}** a **{j['fim'].strftime('%d/%m/%Y')}** "
                    f"(retorno: {j['retorno'].strftime('%d/%m/%Y')})  \n"
                    f"Processos: parar em **{j['parar_processos'].strftime('%d/%m/%Y')}** "
                    f"| retomar em **{j['retomar_processos'].strftime('%d/%m/%Y')}**"
                )
                if item.get("observacao"):
                    st.caption(f"Obs.: {item['observacao']}")
            with col_a:
                lbl = "Suspender" if item.get("ativo", True) else "Reativar"
                if st.button(lbl, key=f"tgl_{item['id']}"):
                    item["ativo"] = not item.get("ativo", True)
                    _persistir_afastamentos()
                    st.rerun()
                if st.button("Deslançar", key=f"del_{item['id']}"):
                    st.session_state.afastamentos = [
                        x for x in st.session_state.afastamentos if x["id"] != item["id"]
                    ]
                    _persistir_afastamentos()
                    st.rerun()

    st.divider()
    c_exp, c_imp = st.columns(2)
    with c_exp:
        st.download_button(
            "Exportar afastamentos (JSON)",
            data=json.dumps(st.session_state.afastamentos, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="afastamentos_2027.json",
            mime="application/json",
        )
    with c_imp:
        arq = st.file_uploader("Importar afastamentos (JSON)", type=["json"], key="imp_afast")
        if arq is not None:
            dados = json.load(arq)
            if isinstance(dados, list):
                st.session_state.afastamentos = dados
                _persistir_afastamentos()
                st.rerun()

    with st.expander("Relatório sob demanda (para enviar aos procuradores)", expanded=False):
        r1, r2, r3 = st.columns([1.8, 1.0, 1.2])
        with r1:
            proc_rel = st.selectbox("Procurador", ["Todos"] + NOMES_PROCURADORES, key="rel_proc")
        with r2:
            ano_rel = st.number_input("Ano", min_value=2025, max_value=2035, value=2027, key="rel_ano")
        with r3:
            so_ativos = st.checkbox("Apenas ativos", value=True, key="rel_ativos")
        texto_rel = gerar_relatorio_afastamentos_texto(
            st.session_state.afastamentos, feriados, int(ano_rel), proc_rel, so_ativos
        )
        st.code(texto_rel, language="text")
        st.download_button(
            "Baixar relatório (.txt)",
            data=texto_rel.encode("utf-8"),
            file_name=f"relatorio_ferias_{ano_rel}.txt",
            mime="text/plain",
        )
