import csv
import io
import json
import uuid
from datetime import date, datetime
import streamlit as st
from core_dados import NOMES_PROCURADORES
from core_sheets import CABECALHOS_PADRAO, salvar_ajustes_retorno, sobrescrever_aba
from modulo_ferias import afastamentos_ativos_para_distribuicao

CARGOS_DISPONIVEIS = [
    "Procurador(a) sem coordenação fixa",
    "Procurador(a)-Geral",
    "Coordenador(a) de Execução Fiscal",
    "Coordenador(a) do Procon",
    "Presidente da CPSPAD",
    "Membro da CPSPAD",
]

CARGOS_INICIAIS: list[dict] = [
    {
        "id": "init_carolina",
        "procurador": "Dra. Carolina",
        "cargo": "Coordenador(a) de Execução Fiscal",
        "vigente_desde": "2026-01-01",
        "observacao": "Atribuição inicial",
    },
    {
        "id": "init_egomes",
        "procurador": "Dr. Eduardo Gomes",
        "cargo": "Coordenador(a) do Procon",
        "vigente_desde": "2026-01-01",
        "observacao": "Atribuição inicial",
    },
    {
        "id": "init_emassarenti",
        "procurador": "Dr. Eduardo Massarenti",
        "cargo": "Presidente da CPSPAD",
        "vigente_desde": "2026-01-01",
        "observacao": "Atribuição inicial",
    },
    {
        "id": "init_natalia",
        "procurador": "Dra. Natália",
        "cargo": "Membro da CPSPAD",
        "vigente_desde": "2026-01-01",
        "observacao": "Atribuição inicial",
    },
    {
        "id": "init_fabricio",
        "procurador": "Dr. Fabrício",
        "cargo": "Procurador(a) sem coordenação fixa",
        "vigente_desde": "2026-01-01",
        "observacao": "Aguardando eventual nomeação para Procurador-Geral",
    },
]

TIPOS_PROCESSO = {
    "Comum (1.0)": {"peso": 1.0, "especialidade": "Geral"},
    "MPSP / TCESP / Derivados (1.0)": {"peso": 1.0, "especialidade": "Procurador-Geral"},
    "Execução Fiscal (1.0)": {"peso": 1.0, "especialidade": "Execução Fiscal"},
    "Procon (1.0)": {"peso": 1.0, "especialidade": "Procon"},
    "CPSPAD / Sindicância / PAD (1.0)": {"peso": 1.0, "especialidade": "CPSPAD"},
    "Urgência / Prazo Curto (2.0)": {"peso": 2.0, "especialidade": "Geral"},
}


def inicializar_estado_distribuicao() -> None:
    if "historico_cargos" not in st.session_state:
        st.session_state.historico_cargos = list(CARGOS_INICIAIS)
    if "registro_processos" not in st.session_state:
        st.session_state.registro_processos = []
    if "ajustes_retorno" not in st.session_state:
        st.session_state.ajustes_retorno = {}


def obter_cargo_vigente(
    procurador: str,
    data_ref: date,
    historico_cargos: list[dict],
) -> str:
    candidatos = [
        h for h in historico_cargos
        if h.get("procurador") == procurador
        and date.fromisoformat(str(h.get("vigente_desde", "2026-01-01"))[:10]) <= data_ref
    ]
    if not candidatos:
        return "Procurador(a) sem coordenação fixa"
    candidatos.sort(key=lambda x: str(x.get("vigente_desde", ""))[:10])
    return candidatos[-1]["cargo"]


def obter_procurador_geral_vigente(data_ref: date, historico_cargos: list[dict]) -> str | None:
    for nome in NOMES_PROCURADORES:
        if obter_cargo_vigente(nome, data_ref, historico_cargos) == "Procurador(a)-Geral":
            return nome
    return None


def obter_titulares_especialidade(
    especialidade: str,
    data_ref: date,
    historico_cargos: list[dict],
) -> list[str]:
    mapa_cargos = {
        "Procurador-Geral": ["Procurador(a)-Geral"],
        "Execução Fiscal": ["Coordenador(a) de Execução Fiscal"],
        "Procon": ["Coordenador(a) do Procon"],
        "CPSPAD": ["Presidente da CPSPAD", "Membro da CPSPAD"],
    }
    cargos_alvo = mapa_cargos.get(especialidade, [])
    if not cargos_alvo:
        return list(NOMES_PROCURADORES)
    return [
        nome for nome in NOMES_PROCURADORES
        if obter_cargo_vigente(nome, data_ref, historico_cargos) in cargos_alvo
    ]


def calcular_cargas_atuais(
    registro_processos: list[dict],
    ajustes_retorno: dict[str, float],
) -> dict[str, float]:
    cargas = {nome: float(ajustes_retorno.get(nome, 0.0)) for nome in NOMES_PROCURADORES}
    for proc in registro_processos:
        if proc.get("status") == "Distribuído" and proc.get("destinatario") in cargas:
            cargas[proc["destinatario"]] += float(proc.get("peso", 0.0))
    return cargas


def gerar_csv_auditoria(registros: list[dict]) -> bytes:
    buffer = io.StringIO()
    campos = [
        "id", "registrado_em", "data_distribuicao", "numero_processo",
        "tipo", "eh_retorno", "especialidade", "peso", "destinatario",
        "status", "motivo_regra", "observacao",
    ]
    writer = csv.DictWriter(buffer, fieldnames=campos, delimiter=";")
    writer.writeheader()
    for r in registros:
        writer.writerow({k: r.get(k, "") for k in campos})
    return buffer.getvalue().encode("utf-8-sig")


def pagina_distribuicao() -> None:
    inicializar_estado_distribuicao()
    st.title("Distribuição de Processos")
    st.caption(
        "Roteamento por cargo vigente, bloqueio automático de férias/afastamentos, "
        "retenção do Procurador-Geral e registro auditável para relatórios e dashboards."
    )

    feriados = st.session_state.feriados
    afastamentos = st.session_state.afastamentos
    historico_cargos = st.session_state.historico_cargos
    registros = st.session_state.registro_processos
    ajustes_retorno = st.session_state.ajustes_retorno

    aba_dist, aba_retencao, aba_cargos, aba_hist = st.tabs([
        "1. Lançar Distribuição",
        "2. Fila do Procurador-Geral",
        "3. Cargos e Vigências",
        "4. Registro e Exportação",
    ])

    # ------------------------------------------------------------------
    # ABA 1: Lançar nova distribuição
    # ------------------------------------------------------------------
    with aba_dist:
        c_dt, c_num, c_tipo = st.columns([1.1, 1.5, 1.8])
        with c_dt:
            data_ref = st.date_input("Data de distribuição", value=date.today())
        with c_num:
            num_proc = st.text_input("Nº do processo / SEI", placeholder="Ex.: 3535606.413.00000000/2027-99")
        with c_tipo:
            tipo_sel = st.selectbox("Tipo de processo", list(TIPOS_PROCESSO.keys()))

        info_tipo = TIPOS_PROCESSO[tipo_sel]
        eh_retorno = st.checkbox("É retorno / prevenção para o mesmo procurador? (peso 0.5)")
        peso_final = 0.5 if eh_retorno else info_tipo["peso"]
        especialidade = info_tipo["especialidade"]

        bloqueados = afastamentos_ativos_para_distribuicao(afastamentos, data_ref, feriados)
        elegiveis_gerais = [n for n in NOMES_PROCURADORES if n not in bloqueados]
        cargas = calcular_cargas_atuais(registros, ajustes_retorno)

        st.markdown(f"**Peso aplicado:** `{peso_final}` | **Área:** `{especialidade}`")

        # Situação de afastamentos na data
        if bloqueados:
            with st.expander(
                f"Procuradores fora da distribuição em {data_ref.strftime('%d/%m/%Y')} ({len(bloqueados)})",
                expanded=True,
            ):
                for nome, b in bloqueados.items():
                    st.write(
                        f"• **{nome}** ({b['tipo']}) — parou em {b['parar_processos'].strftime('%d/%m/%Y')}, "
                        f"retoma em {b['retomar_processos'].strftime('%d/%m/%Y')}"
                    )

        # Opção de prevenção quando for retorno
        proc_prevencao = None
        if eh_retorno:
            proc_prevencao = st.selectbox("Procurador de origem (prevenção)", NOMES_PROCURADORES)

        obs_dist = st.text_input("Observação (opcional)", placeholder="Ex.: Liminar, prazo 48h, redistribuição...")

        # Sugestão automática
        destino_sugerido = None
        status_sugerido = "Distribuído"
        motivo_regra = ""

        if especialidade == "Procurador-Geral":
            pg = obter_procurador_geral_vigente(data_ref, historico_cargos)
            if pg is None:
                destino_sugerido = "Jeferson (Retido - Aguardando PG)"
                status_sugerido = "Retido - Aguardando PG"
                motivo_regra = "Cargo de Procurador-Geral vago na data"
            elif pg not in bloqueados:
                destino_sugerido = pg
                motivo_regra = "Atribuição direta ao Procurador-Geral"
            else:
                destino_sugerido = "Jeferson (Retido - PG afastado)"
                status_sugerido = "Retido - Aguardando PG"
                motivo_regra = "Procurador-Geral afastado e sem interino definido"
        elif eh_retorno and proc_prevencao:
            if proc_prevencao not in bloqueados:
                destino_sugerido = proc_prevencao
                motivo_regra = "Retorno/prevenção para o mesmo procurador"
            else:
                if elegiveis_gerais:
                    destino_sugerido = min(elegiveis_gerais, key=lambda n: cargas[n])
                    motivo_regra = f"Retorno redirecionado ({proc_prevencao} afastado) — peso original mantido"
        else:
            titulares = obter_titulares_especialidade(especialidade, data_ref, historico_cargos)
            titulares_livres = [n for n in titulares if n not in bloqueados]
            pool = titulares_livres if titulares_livres else elegiveis_gerais
            if pool:
                destino_sugerido = min(pool, key=lambda n: cargas[n])
                if especialidade != "Geral" and titulares_livres:
                    motivo_regra = f"Roteamento por cargo ({especialidade}) — menor carga"
                else:
                    motivo_regra = "Rodízio geral — menor carga ativa"

        if destino_sugerido:
            st.info(f"**Destino sugerido:** {destino_sugerido}  \n*Regra:* {motivo_regra}")
        else:
            st.error("Nenhum procurador elegível nesta data (todos bloqueados por afastamento).")

        # Ajuste rápido pela média da turma (evitar efeito sanfona no retorno)
        with st.expander("Ajustar carga de retorno pela média da turma ativa"):
            if elegiveis_gerais:
                media_ativa = sum(cargas[n] for n in elegiveis_gerais) / len(elegiveis_gerais)
                st.write(f"Média atual dos elegíveis ativos: **{media_ativa:.2f}**")
                proc_aj = st.selectbox("Procurador que retornou", NOMES_PROCURADORES, key="aj_proc")
                if st.button("Alinhar carga à média da turma"):
                    diferenca = media_ativa - cargas[proc_aj]
                    if diferenca > 0:
                        ajustes_retorno[proc_aj] = ajustes_retorno.get(proc_aj, 0.0) + diferenca
                        salvar_ajustes_retorno(ajustes_retorno)
                        st.success(f"Carga de {proc_aj} ajustada para {media_ativa:.2f} (+{diferenca:.2f} de compensação).")
                        st.rerun()
                    else:
                        st.warning(f"{proc_aj} já está com carga igual ou acima da média ({cargas[proc_aj]:.2f}).")

        if st.button("Registrar distribuição", type="primary", disabled=(destino_sugerido is None)):
            if not num_proc.strip():
                st.warning("Informe o número do processo / SEI para manter o registro auditável.")
            else:
                registros.append({
                    "id": uuid.uuid4().hex[:8],
                    "registrado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "data_distribuicao": data_ref.isoformat(),
                    "numero_processo": num_proc.strip(),
                    "tipo": tipo_sel,
                    "eh_retorno": "Sim" if eh_retorno else "Não",
                    "especialidade": especialidade,
                    "peso": peso_final,
                    "destinatario": destino_sugerido,
                    "status": status_sugerido,
                    "motivo_regra": motivo_regra,
                    "observacao": obs_dist.strip(),
                })
                sobrescrever_aba(
                    "registro_processos",
                    CABECALHOS_PADRAO["registro_processos"],
                    registros,
                )
                st.success(f"Registrado: {num_proc.strip()} → {destino_sugerido}")
                st.rerun()

        st.divider()
        st.markdown("**Carga acumulada atual (base para a fila):**")
        cols = st.columns(len(NOMES_PROCURADORES))
        for idx, nome in enumerate(NOMES_PROCURADORES):
            status_ico = " (fora)" if nome in bloqueados else ""
            cols[idx].metric(label=nome + status_ico, value=f"{cargas[nome]:.1f}")

    # ------------------------------------------------------------------
    # ABA 2: Fila retida do Procurador-Geral
    # ------------------------------------------------------------------
    with aba_retencao:
        retidos = [r for r in registros if r.get("status") == "Retido - Aguardando PG"]
        st.subheader(f"Processos retidos aguardando Procurador-Geral ({len(retidos)})")
        if not retidos:
            st.info("Nenhum processo retido no momento.")
        else:
            for r in retidos:
                st.write(
                    f"• **{r['numero_processo']}** ({r['data_distribuicao']}) — "
                    f"{r['tipo']} | Peso: `{r['peso']}` | {r.get('observacao', '')}"
                )
            st.divider()
            novo_pg = st.selectbox("Repassar todo o lote retido para:", NOMES_PROCURADORES, key="repasse_pg")
            if st.button("Repassar lote agora"):
                for r in retidos:
                    r["destinatario"] = novo_pg
                    r["status"] = "Distribuído"
                    r["motivo_regra"] = f"Lote retido repassado para {novo_pg}"
                sobrescrever_aba(
                    "registro_processos",
                    CABECALHOS_PADRAO["registro_processos"],
                    registros,
                )
                st.success(f"{len(retidos)} processo(s) repassado(s) para {novo_pg}.")
                st.rerun()

    # ------------------------------------------------------------------
    # ABA 3: Cargos e vigências
    # ------------------------------------------------------------------
    with aba_cargos:
        st.subheader("Histórico de Cargos e Vigências")
        st.caption("Quando alguém mudar de cargo ou assumir o Procurador-Geral, lance aqui com a data de início.")
        with st.form("form_cargo_vigencia"):
            cc1, cc2, cc3 = st.columns([1.4, 1.8, 1.0])
            with cc1:
                p_cargo = st.selectbox("Procurador", NOMES_PROCURADORES, key="cg_proc")
            with cc2:
                n_cargo = st.selectbox("Novo cargo / coordenação", CARGOS_DISPONIVEIS, key="cg_cargo")
            with cc3:
                dt_vig = st.date_input("Vigente desde", value=date(2027, 1, 1), key="cg_dt")
            obs_c = st.text_input("Observação (ex.: Portaria nº...)", key="cg_obs")
            if st.form_submit_button("Registrar alteração de cargo", type="primary"):
                historico_cargos.append({
                    "id": uuid.uuid4().hex[:8],
                    "procurador": p_cargo,
                    "cargo": n_cargo,
                    "vigente_desde": dt_vig.isoformat(),
                    "observacao": obs_c.strip(),
                })
                sobrescrever_aba(
                    "historico_cargos",
                    CABECALHOS_PADRAO["historico_cargos"],
                    historico_cargos,
                )
                st.success(f"Registrado: {p_cargo} → {n_cargo} a partir de {dt_vig.strftime('%d/%m/%Y')}.")
                st.rerun()

        st.markdown("**Quadro vigente em uma data:**")
        dt_consulta = st.date_input("Consultar data", value=date.today(), key="cg_consulta")
        for nome in NOMES_PROCURADORES:
            cargo_at = obter_cargo_vigente(nome, dt_consulta, historico_cargos)
            st.write(f"• **{nome}**: {cargo_at}")

    # ------------------------------------------------------------------
    # ABA 4: Registro e exportação (JSON / CSV para dashboards)
    # ------------------------------------------------------------------
    with aba_hist:
        st.subheader("Registro Completo e Exportação (Auditoria / Dashboards)")
        st.caption(
            "Exporte em CSV para abrir direto no Google Sheets / Looker Studio / Power BI, "
            "ou em JSON para recarregar todo o histórico (processos + cargos + ajustes)."
        )
        if registros:
            st.dataframe(registros, use_container_width=True)
        else:
            st.info("Nenhum processo registrado ainda.")

        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button(
                "Baixar CSV (Looker/Sheets)",
                data=gerar_csv_auditoria(registros),
                file_name="registro_distribuicao_procuradoria.csv",
                mime="text/csv",
            )
        with c2:
            pacote = {
                "registro_processos": registros,
                "historico_cargos": historico_cargos,
                "ajustes_retorno": ajustes_retorno,
            }
            st.download_button(
                "Backup completo (JSON)",
                data=json.dumps(pacote, ensure_ascii=False, indent=2).encode("utf-8"),
                file_name="backup_distribuicao_procuradoria.json",
                mime="application/json",
            )
        with c3:
            arq = st.file_uploader("Restaurar backup (JSON)", type=["json"], key="imp_dist_json")
            if arq is not None:
                try:
                    dados = json.load(arq)
                    if isinstance(dados, dict):
                        st.session_state.registro_processos = dados.get("registro_processos", [])
                        st.session_state.historico_cargos = dados.get("historico_cargos", list(CARGOS_INICIAIS))
                        st.session_state.ajustes_retorno = dados.get("ajustes_retorno", {})
                        sobrescrever_aba(
                            "registro_processos",
                            CABECALHOS_PADRAO["registro_processos"],
                            st.session_state.registro_processos,
                        )
                        sobrescrever_aba(
                            "historico_cargos",
                            CABECALHOS_PADRAO["historico_cargos"],
                            st.session_state.historico_cargos,
                        )
                        salvar_ajustes_retorno(st.session_state.ajustes_retorno)
                        st.success("Backup restaurado e salvo no Google Sheets!")
                        st.rerun()
                except Exception as e:
                    st.error(f"Erro ao ler JSON: {e}")
