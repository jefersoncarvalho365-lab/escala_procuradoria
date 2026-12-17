import calendar
from datetime import date, timedelta
import streamlit as st
import streamlit.components.v1 as components

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Escala da Procuradoria",
    page_icon="📅",
    layout="wide",
)

# --- DADOS BASE ---
FERIADOS_GERAIS_PADRAO: dict[date, str] = {
    date(2027, 1, 1): "Confraternização Universal",
    date(2027, 2, 8): "Ponte Carnaval",
    date(2027, 2, 9): "Carnaval",
    date(2027, 3, 26): "Sexta-Feira Santa",
    date(2027, 4, 21): "Tiradentes",
    date(2027, 5, 27): "Corpus Christi",
    date(2027, 5, 28): "Ponte",
    date(2027, 7, 9): "Revolução Constitucionalista de 1932",
    date(2027, 9, 6): "Ponte",
    date(2027, 9, 7): "Independência do Brasil",
    date(2027, 10, 11): "Ponte",
    date(2027, 10, 12): "Nossa Senhora Aparecida",
    date(2027, 10, 29): "Servidor Público",
    date(2027, 11, 1): "Ponte",
    date(2027, 11, 2): "Dia de Finados",
    date(2027, 11, 15): "Proclamação da República",
    date(2027, 12, 24): "Véspera de Natal",
    date(2027, 12, 31): "Vésperar de Confraternização Universal",
}

NOMES_PROCURADORES = [
    "Dr. Eduardo Gomes",
    "Dr. Eduardo Massarenti",
    "Dra. Natália",
    "Dra. Carolina",
    "Dr. Fabrício",
]

MESES_PT = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
}


# --- MOTOR DE REGRAS ---
def gerar_semanas_mes(ano: int, mes: int) -> list[list[dict]]:
    cal = calendar.Calendar(firstweekday=6)
    semanas_raw = cal.monthdatescalendar(ano, mes)
    semanas_formatadas = []

    for semana in semanas_raw:
        linha_semana = []
        for dia in semana:
            eh_dia_util = dia.weekday() in (0, 1, 2, 3, 4)
            linha_semana.append({
                "data": dia,
                "dia_mes": dia.day,
                "no_mes": dia.month == mes,
                "dia_util_padrao": eh_dia_util,
                "feriado": None,
                "conta_como_util": eh_dia_util,
                "eventos": [],
                "procuradores": [],
            })
        semanas_formatadas.append(linha_semana)

    return semanas_formatadas


def aplicar_feriados_e_eventos(
    semanas: list[list[dict]],
    feriados: dict[date, str],
    eventos: dict[date, list[str]] | None = None,
) -> list[list[dict]]:
    if eventos is None:
        eventos = {}

    for semana in semanas:
        for dia_info in semana:
            data_atual = dia_info["data"]
            if data_atual in feriados:
                dia_info["feriado"] = feriados[data_atual]
                dia_info["conta_como_util"] = False
            if data_atual in eventos:
                dia_info["eventos"].extend(eventos[data_atual])

    return semanas


def definir_meta_dias_semana(semana: list[dict]) -> int:
    for dia_info in semana:
        if dia_info["data"].weekday() in (1, 3) and dia_info["feriado"] is not None:
            return 1
    return 2


def criar_perfil_procuradores() -> dict[str, dict]:
    return {
        "Dr. Fabrício": {
            "preferidos": [0, 1, 3, 4],
            "evitar": [2],
            "dias_seguidos": True,
            "junto_com": [],
            "indisponiveis": set(),
            "pedidos_mes": set(),
            "qtd_segundas": 0,
            "qtd_sextas": 0,
        },
        "Dr. Eduardo Massarenti": {
            "preferidos": [0, 1, 2, 3, 4],
            "evitar": [],
            "dias_seguidos": False,
            "junto_com": ["Dr. Eduardo Gomes"],
            "indisponiveis": set(),
            "pedidos_mes": set(),
            "qtd_segundas": 0,
            "qtd_sextas": 0,
        },
        "Dra. Natália": {
            "preferidos": [1, 2, 4],
            "evitar": [0, 3],
            "dias_seguidos": False,
            "junto_com": [],
            "indisponiveis": set(),
            "pedidos_mes": set(),
            "qtd_segundas": 0,
            "qtd_sextas": 0,
        },
        "Dr. Eduardo Gomes": {
            "preferidos": [2, 4],
            "evitar": [0, 1, 3],
            "dias_seguidos": False,
            "junto_com": [],
            "indisponiveis": set(),
            "pedidos_mes": set(),
            "qtd_segundas": 0,
            "qtd_sextas": 0,
        },
        "Dra. Carolina": {
            "preferidos": [0, 1, 2, 3, 4],
            "evitar": [],
            "dias_seguidos": True,
            "junto_com": ["Dra. Natália"],
            "indisponiveis": set(),
            "pedidos_mes": set(),
            "qtd_segundas": 0,
            "qtd_sextas": 0,
        },
    }


def aplicar_pedidos_e_bloqueios_mes(
    procuradores: dict[str, dict],
    bloqueios: dict[str, list[date]],
    pedidos: dict[str, list[date]],
) -> None:
    for nome, dados in procuradores.items():
        dados["indisponiveis"].update(bloqueios.get(nome, []))
        dados["pedidos_mes"] = set(pedidos.get(nome, []))


def dia_elegivel_na_semana(dia_info: dict) -> bool:
    # Considera a semana completa (Domingo a Sábado), sem cortar na mudança de mês
    return dia_info["conta_como_util"]


def aplicar_reuniao_geral(
    semana: list[dict],
    data_reuniao: date | None,
    procuradores: dict[str, dict],
    dias_ja_escalados_semana: dict[str, list[date]],
) -> None:
    if data_reuniao is None:
        return

    for dia_info in semana:
        if dia_info["data"] == data_reuniao:
            if "REUNIÃO GERAL" not in dia_info["eventos"]:
                dia_info["eventos"].append("REUNIÃO GERAL")
            if not dia_info["conta_como_util"]:
                return

            for nome, dados in procuradores.items():
                if data_reuniao in dados["indisponiveis"]:
                    continue
                if nome not in dia_info["procuradores"]:
                    dia_info["procuradores"].append(nome)
                    dias_ja_escalados_semana.setdefault(nome, []).append(data_reuniao)
                    if data_reuniao.weekday() == 0:
                        dados["qtd_segundas"] += 1
                    elif data_reuniao.weekday() == 4:
                        dados["qtd_sextas"] += 1
            return


def pontuar_dias_semana(
    semana: list[dict],
    dados_procurador: dict,
) -> list[dict]:
    avaliacao_dias = []
    for dia_info in semana:
        if not dia_elegivel_na_semana(dia_info):
            continue
        data_atual = dia_info["data"]
        dia_sem = data_atual.weekday()
        if data_atual in dados_procurador["indisponiveis"]:
            continue

        pontos = 0
        if data_atual in dados_procurador.get("pedidos_mes", set()):
            pontos += 20
        if dia_sem in dados_procurador["preferidos"]:
            pontos += 10
        if dia_sem in dados_procurador["evitar"]:
            pontos -= 10
        if dia_sem == 0 and dados_procurador["qtd_segundas"] == 0:
            pontos += 6
        if dia_sem == 4 and dados_procurador["qtd_sextas"] == 0:
            pontos += 6

        avaliacao_dias.append({
            "data": data_atual,
            "dia_semana": dia_sem,
            "pontos": pontos,
        })

    avaliacao_dias.sort(key=lambda item: item["pontos"], reverse=True)
    return avaliacao_dias


def escalar_procurador_na_semana(
    semana: list[dict],
    nome_procurador: str,
    dados_procurador: dict,
    meta_dias: int,
    ja_escalados_na_semana: list[date] | None = None,
) -> list[date]:
    if ja_escalados_na_semana is None:
        ja_escalados_na_semana = []

    teto_semana = 2
    ja_tem_na_semana = len(ja_escalados_na_semana)
    restantes = min(meta_dias, teto_semana) - ja_tem_na_semana
    escolhidos: list[date] = list(ja_escalados_na_semana)
    if restantes <= 0:
        return escolhidos

    candidatos = [
        c for c in pontuar_dias_semana(semana, dados_procurador)
        if c["data"] not in escolhidos
    ]
    if not candidatos:
        return escolhidos

    mapa_dias = {d["data"]: d for d in semana}

    def ajuste_ocupacao_dia(data_cand: date) -> int:
        qtd_atual = len(mapa_dias[data_cand]["procuradores"])
        if qtd_atual == 0:
            return 8
        if qtd_atual == 1:
            return 3
        return -4 * (qtd_atual - 1)

    if restantes == 1 or len(candidatos) == 1:
        melhor_dia = max(
            candidatos,
            key=lambda item: item["pontos"] + ajuste_ocupacao_dia(item["data"]),
        )
        novos = [melhor_dia["data"]]
    else:
        melhor_pontuacao = None
        melhor_par = None

        for i in range(len(candidatos)):
            for j in range(i + 1, len(candidatos)):
                d1, d2 = candidatos[i], candidatos[j]
                score_par = (
                    d1["pontos"] + ajuste_ocupacao_dia(d1["data"])
                    + d2["pontos"] + ajuste_ocupacao_dia(d2["data"])
                )
                if dados_procurador["dias_seguidos"] and abs((d1["data"] - d2["data"]).days) == 1:
                    score_par += 5
                for parceiro in dados_procurador["junto_com"]:
                    if (
                        parceiro in mapa_dias[d1["data"]]["procuradores"]
                        or parceiro in mapa_dias[d2["data"]]["procuradores"]
                    ):
                        score_par += 6
                if melhor_pontuacao is None or score_par > melhor_pontuacao:
                    melhor_pontuacao = score_par
                    melhor_par = (d1, d2)

        novos = [melhor_par[0]["data"], melhor_par[1]["data"]] if melhor_par else [candidatos[0]["data"]]

    for data_escolhida in novos:
        if nome_procurador not in mapa_dias[data_escolhida]["procuradores"]:
            mapa_dias[data_escolhida]["procuradores"].append(nome_procurador)
            if data_escolhida.weekday() == 0:
                dados_procurador["qtd_segundas"] += 1
            elif data_escolhida.weekday() == 4:
                dados_procurador["qtd_sextas"] += 1
        escolhidos.append(data_escolhida)

    return escolhidos


def garantir_cobertura_minima_semana(
    semana: list[dict],
    procuradores: dict[str, dict],
    ordem_procuradores: list[str],
    dias_por_procurador_semana: dict[str, list[date]],
) -> None:
    for dia_info in semana:
        if not dia_elegivel_na_semana(dia_info):
            continue
        if len(dia_info["procuradores"]) == 0:
            data_alvo = dia_info["data"]
            candidatos_disp = [
                nome for nome in ordem_procuradores
                if nome not in dia_info["procuradores"]
                and data_alvo not in procuradores[nome]["indisponiveis"]
            ]
            if not candidatos_disp:
                continue

            escolhido = min(
                candidatos_disp,
                key=lambda n: len(dias_por_procurador_semana.get(n, [])),
            )
            dia_info["procuradores"].append(escolhido)
            dias_por_procurador_semana.setdefault(escolhido, []).append(data_alvo)
            if data_alvo.weekday() == 0:
                procuradores[escolhido]["qtd_segundas"] += 1
            elif data_alvo.weekday() == 4:
                procuradores[escolhido]["qtd_sextas"] += 1


def montar_html_escala(semanas: list[list[dict]], titulo: str, observacoes: str = "") -> str:
    dias_topo = [
        "Domingo", "Segunda-feira", "Terça-feira",
        "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado",
    ]
    linhas_html = ""
    for semana in semanas:
        linhas_html += "<tr>"
        for d in semana:
            bg = "#ffffff"
            if not d["no_mes"]:
                bg = "#f1f3f6"
            elif d["feriado"]:
                bg = "#fdecea"
            elif not d["conta_como_util"]:
                bg = "#f8f9fa"

            cor_dia = "#7a828e" if not d["no_mes"] else "#162b47"
            conteudo = (
                f"<div style='font-weight: bold; font-size: 13px; color: {cor_dia}; "
                f"margin-bottom: 4px;'>{d['dia_mes']:02d}</div>"
            )
            if d["feriado"]:
                conteudo += (
                    f"<div style='color: #b42318; font-weight: bold; font-size: 10.5px; "
                    f"margin-bottom: 3px;'>{d['feriado']}</div>"
                )
            for proc in d["procuradores"]:
                conteudo += (
                    f"<div style='font-size: 10.5px; line-height: 1.35; font-weight: 600; "
                    f"color: #111111; white-space: nowrap;'>{proc.upper()}</div>"
                )
            linhas_html += (
                f"<td style='border: 1px solid #adb9ca; vertical-align: top; "
                f"height: 82px; padding: 5px 6px; background: {bg};'>{conteudo}</td>"
            )
        linhas_html += "</tr>"

    bloco_obs = ""
    if observacoes:
        bloco_obs = (
            f"<div style='border: 1px solid #adb9ca; border-top: none; padding: 9px 12px; "
            f"background: #f8fafc; font-size: 12px; color: #111111;'>"
            f"<strong>Observações:</strong> {observacoes}</div>"
        )

    corpo_card = f"""
    <div class="escala-card" style="font-family: Arial, sans-serif; width: 100%; margin: 0 auto;">
      <div style="background: #162b47; color: #ffffff; padding: 14px 12px; text-align: center; border-radius: 6px 6px 0 0;">
        <h1 style="margin: 0; font-size: 26px; letter-spacing: 0.5px; text-transform: uppercase;">{titulo}</h1>
        <div style="font-size: 13px; margin-top: 3px; color: #dbe7f5;">Procuradoria Jurídica do Município</div>
      </div>
      <table style="width: 100%; border-collapse: collapse; table-layout: fixed;">
        <thead>
          <tr style="background: #274975; color: #ffffff;">
            {''.join(f'<th style="border: 1px solid #162b47; padding: 9px 4px; font-size: 13px; font-weight: bold;">{d}</th>' for d in dias_topo)}
          </tr>
        </thead>
        <tbody>{linhas_html}</tbody>
      </table>
      {bloco_obs}
    </div>
    """

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>{titulo} — Procuradoria Jurídica do Município</title>
  <style>
    @page {{ size: A4 landscape; margin: 8mm; }}
    body {{
      margin: 0;
      padding: 8px;
      background: #ffffff;
      font-family: Arial, sans-serif;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    @media print {{
      body {{ padding: 0; }}
    }}
  </style>
</head>
<body>{corpo_card}</body>
</html>"""


# --- ESTADO DA SESSÃO ---
if "feriados" not in st.session_state:
    st.session_state.feriados = dict(FERIADOS_GERAIS_PADRAO)
if "bloqueios" not in st.session_state:
    st.session_state.bloqueios = {nome: set() for nome in NOMES_PROCURADORES}
if "pedidos" not in st.session_state:
    st.session_state.pedidos = {nome: set() for nome in NOMES_PROCURADORES}
# Guarda a última semana completa gerada de cada mês: chave (ano, mes) -> lista de dicts por dia
if "ultima_semana_por_mes" not in st.session_state:
    st.session_state.ultima_semana_por_mes = {}


# --- BARRA LATERAL ---
with st.sidebar:
    st.header("Configuração do Mês")
    ano = st.number_input("Ano", min_value=2025, max_value=2035, value=2027, step=1)
    mes = st.selectbox("Mês", options=list(MESES_PT.keys()), format_func=lambda m: MESES_PT[m], index=0)

    st.divider()
    tem_reuniao = st.checkbox("Tem Reunião Geral?", value=True)
    data_reuniao = None
    if tem_reuniao:
        data_reuniao = st.date_input("Data da Reunião Geral", value=date(ano, mes, 26 if mes == 1 else 15))

    observacoes = st.text_area(
        "Observações (rodapé)",
        placeholder="Ex.: Férias, prazos, reunião geral...",
        height=100,
    )


# --- CORPO PRINCIPAL ---
st.title("Escala da Procuradoria Jurídica")

aba_feriados, aba_proc, aba_resultado = st.tabs([
    "1. Feriados / Facultativos",
    "2. Bloqueios e Pedidos",
    "3. Gerar Prévia e Imprimir",
])

# --- ABA 1: FERIADOS ---
with aba_feriados:
    st.subheader(f"Feriados em {MESES_PT[mes]}/{ano}")
    col1, col2, col3 = st.columns([1.2, 2, 1])
    with col1:
        dt_fer = st.date_input("Data", value=date(ano, mes, 1), key="fer_dt")
    with col2:
        mot_fer = st.text_input("Motivo", placeholder="Ex.: Ponto facultativo", key="fer_mot")
    with col3:
        st.write("")
        st.write("")
        if st.button("Salvar / Alterar", type="primary"):
            st.session_state.feriados[dt_fer] = mot_fer.strip() or "Feriado / Ponto Facultativo"
            st.success(f"Salvo: {dt_fer.strftime('%d/%m/%Y')}")

    fer_mes = sorted(
        (dt, mot) for dt, mot in st.session_state.feriados.items()
        if dt.year == ano and dt.month == mes
    )
    if fer_mes:
        for dt, mot in fer_mes:
            c_txt, c_del = st.columns([4, 1])
            c_txt.write(f"• **{dt.strftime('%d/%m/%Y')}** — {mot}")
            if c_del.button("Remover", key=f"rem_fer_{dt}"):
                st.session_state.feriados.pop(dt, None)
                st.rerun()
    else:
        st.info("Nenhum feriado ou ponto facultativo cadastrado para este mês.")

    if st.button("Restaurar feriados padrão"):
        st.session_state.feriados = dict(FERIADOS_GERAIS_PADRAO)
        st.rerun()

# --- ABA 2: BLOQUEIOS E PEDIDOS ---
with aba_proc:
    st.subheader("Marcar dias por procurador")
    col_p1, col_p2 = st.columns([1.5, 1.5])
    with col_p1:
        proc_sel = st.selectbox("Procurador", NOMES_PROCURADORES)
    with col_p2:
        tipo_sel = st.radio(
            "Tipo de marcação",
            options=["bloqueios", "pedidos"],
            format_func=lambda x: "Bloqueio / Férias" if x == "bloqueios" else "Pedido pontual",
            horizontal=True,
        )

    st.caption("Clique nos dias abaixo para marcar ou desmarcar:")
    _, qtd_dias = calendar.monthrange(ano, mes)
    datas_ativas = st.session_state[tipo_sel][proc_sel]

    for inicio in range(1, qtd_dias + 1, 7):
        cols = st.columns(7)
        for idx, dia_num in enumerate(range(inicio, min(inicio + 7, qtd_dias + 1))):
            dt_atual = date(ano, mes, dia_num)
            marcado = dt_atual in datas_ativas
            novo_val = cols[idx].checkbox(
                f"{dia_num:02d}",
                value=marcado,
                key=f"chk_{tipo_sel}_{proc_sel}_{ano}_{mes}_{dia_num}",
            )
            if novo_val and not marcado:
                datas_ativas.add(dt_atual)
            elif not novo_val and marcado:
                datas_ativas.discard(dt_atual)

    st.divider()
    col_int1, col_int2, col_int3 = st.columns([1.2, 1.2, 1.5])
    with col_int1:
        d_ini = st.date_input("De", value=date(ano, mes, 1), key="int_ini")
    with col_int2:
        d_fim = st.date_input("Até", value=date(ano, mes, 5), key="int_fim")
    with col_int3:
        st.write("")
        st.write("")
        if st.button("Marcar período inteiro"):
            a, b = (d_ini, d_fim) if d_ini <= d_fim else (d_fim, d_ini)
            atual = a
            while atual <= b:
                st.session_state[tipo_sel][proc_sel].add(atual)
                atual += timedelta(days=1)
            st.rerun()

    st.divider()
    st.markdown("**Resumo das marcações atuais:**")
    tem_alguma = False
    for nome in NOMES_PROCURADORES:
        bloq = sorted(d.strftime("%d/%m") for d in st.session_state.bloqueios[nome] if d.year == ano and d.month == mes)
        ped = sorted(d.strftime("%d/%m") for d in st.session_state.pedidos[nome] if d.year == ano and d.month == mes)
        if bloq or ped:
            tem_alguma = True
            msg = f"**{nome}**: "
            if bloq:
                msg += f"Bloqueios ({', '.join(bloq)}) "
            if ped:
                msg += f"| Pedidos ({', '.join(ped)})"
            st.write(msg)
    if not tem_alguma:
        st.caption("Nenhuma marcação para este mês.")

# --- ABA 3: GERAR, CONFERIR E BAIXAR HTML ---
with aba_resultado:
    titulo_mes = f"{MESES_PT[mes]} {ano}"

    procuradores = criar_perfil_procuradores()
    bloqueios_dict = {k: list(v) for k, v in st.session_state.bloqueios.items() if v}
    pedidos_dict = {k: list(v) for k, v in st.session_state.pedidos.items() if v}
    aplicar_pedidos_e_bloqueios_mes(procuradores, bloqueios_dict, pedidos_dict)

    semanas = aplicar_feriados_e_eventos(
        gerar_semanas_mes(ano, mes),
        feriados=st.session_state.feriados,
    )

    # Descobre a chave do mês anterior para puxar a última semana completa gerada dele
    ano_ant, mes_ant = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    ultima_semana_ant = st.session_state.ultima_semana_por_mes.get((ano_ant, mes_ant))

    # Mapeia procuradores já alocados por data a partir da última semana do mês anterior
    alocados_por_data_ant: dict[date, list[str]] = {}
    if ultima_semana_ant:
        for d_ant in ultima_semana_ant:
            alocados_por_data_ant[d_ant["data"]] = list(d_ant["procuradores"])

    for idx_sem, semana in enumerate(semanas):
        meta = definir_meta_dias_semana(semana)
        escalados_na_semana: dict[str, list[date]] = {}

        # Se for a 1ª semana do mês atual e existir a última semana do mês anterior,
        # puxa e reaplica o que já foi escalado naquela mesma semana
        if idx_sem == 0 and ultima_semana_ant:
            for dia_info in semana:
                procs_ant = alocados_por_data_ant.get(dia_info["data"], [])
                for p_nome in procs_ant:
                    if p_nome not in dia_info["procuradores"]:
                        dia_info["procuradores"].append(p_nome)
                    escalados_na_semana.setdefault(p_nome, []).append(dia_info["data"])
                    if dia_info["data"].weekday() == 0:
                        procuradores[p_nome]["qtd_segundas"] += 1
                    elif dia_info["data"].weekday() == 4:
                        procuradores[p_nome]["qtd_sextas"] += 1

        aplicar_reuniao_geral(semana, data_reuniao, procuradores, escalados_na_semana)

        for nome in NOMES_PROCURADORES:
            escalar_procurador_na_semana(
                semana, nome, procuradores[nome], meta,
                escalados_na_semana.get(nome, []),
            )

        garantir_cobertura_minima_semana(
            semana, procuradores, NOMES_PROCURADORES, escalados_na_semana,
        )

    # Salva a última semana completa deste mês para o mês seguinte puxar
    if semanas:
        st.session_state.ultima_semana_por_mes[(ano, mes)] = [
            {
                "data": d["data"],
                "procuradores": list(d["procuradores"]),
            }
            for d in semanas[-1]
        ]

    html_final = montar_html_escala(semanas, titulo_mes, observacoes.strip())

    st.download_button(
        label=f"Baixar HTML para impressão ({titulo_mes})",
        data=html_final.encode("utf-8"),
        file_name=f"Escala_{mes:02d}_{ano}_Impressao.html",
        mime="text/html",
        type="primary",
    )

    components.html(html_final, height=580, scrolling=True)

    with st.expander("Relatório de conferência das regras", expanded=False):
        dias_sem_cob = [
            str(d["data"])
            for s in semanas
            for d in s
            if d["no_mes"] and dia_elegivel_na_semana(d) and len(d["procuradores"]) == 0
        ]
        if dias_sem_cob:
            st.warning(f"Dias úteis do mês sem procurador: {dias_sem_cob}")
        else:
            st.success("Todos os dias úteis do mês possuem ao menos 1 procurador.")

        for nome, dados in procuradores.items():
            datas_proc = [
                d["data"] for s in semanas for d in s
                if d["no_mes"] and nome in d["procuradores"]
            ]
            evitar_usados = [str(dt) for dt in datas_proc if dt.weekday() in dados["evitar"]]
            alertas = []
            if dados["qtd_segundas"] == 0:
                alertas.append("sem 2ª-feira")
            if dados["qtd_sextas"] == 0:
                alertas.append("sem 6ª-feira")
            if evitar_usados:
                alertas.append(f"usou dia 'evitar': {evitar_usados}")
            status = "OK" if not alertas else "ATENÇÃO: " + " | ".join(alertas)
            st.write(f"• **{nome}** — Total no mês: {len(datas_proc)} dias | 2ªs: {dados['qtd_segundas']} | 6ªs: {dados['qtd_sextas']} → {status}")

        excesso_semanal = []
        for idx_s, s in enumerate(semanas, start=1):
            contagem_sem = {}
            for d in s:
                for p_nome in d["procuradores"]:
                    contagem_sem[p_nome] = contagem_sem.get(p_nome, 0) + 1
            for p_nome, qtd in contagem_sem.items():
                if qtd > 2:
                    excesso_semanal.append(f"Semana {idx_s}: {p_nome} ({qtd} dias)")

        if excesso_semanal:
            st.warning("Atenção — procuradores com mais de 2 dias na mesma semana: " + " | ".join(excesso_semanal))
        else:
            st.success("Nenhum procurador ultrapassou 2 dias na mesma semana.")

        if st.button("Limpar histórico de meses anteriores"):
            st.session_state.ultima_semana_por_mes = {}
            st.rerun()
