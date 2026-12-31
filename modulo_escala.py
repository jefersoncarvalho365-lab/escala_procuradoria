import calendar
from datetime import date, timedelta
import streamlit as st
import streamlit.components.v1 as components
from core_dados import FERIADOS_GERAIS_PADRAO, MESES_PT, NOMES_PROCURADORES
from core_sheets import salvar_escala_mes
from modulo_ferias import (
    montar_texto_rodape_afastamentos,
    obter_bloqueios_de_afastamentos,
)


def gerar_semanas_mes(ano: int, mes: int) -> list[list[dict]]:
    cal = calendar.Calendar(firstweekday=6)
    semanas_formatadas = []
    for semana in cal.monthdatescalendar(ano, mes):
        linha = []
        for dia in semana:
            eh_util = dia.weekday() in (0, 1, 2, 3, 4)
            linha.append({
                "data": dia,
                "dia_mes": dia.day,
                "no_mes": dia.month == mes,
                "dia_util_padrao": eh_util,
                "feriado": None,
                "conta_como_util": eh_util,
                "eventos": [],
                "procuradores": [],
            })
        semanas_formatadas.append(linha)
    return semanas_formatadas


def aplicar_feriados_e_eventos(semanas: list[list[dict]], feriados: dict[date, str]) -> list[list[dict]]:
    for semana in semanas:
        for d in semana:
            if d["data"] in feriados:
                d["feriado"] = feriados[d["data"]]
                d["conta_como_util"] = False
    return semanas


def definir_meta_dias_semana(semana: list[dict]) -> int:
    for d in semana:
        if d["data"].weekday() in (1, 3) and d["feriado"] is not None:
            return 1
    return 2


def criar_perfil_procuradores() -> dict[str, dict]:
    return {
        "Dr. Fabrício": {"preferidos": [0, 1, 3, 4], "evitar": [2], "dias_seguidos": True, "junto_com": [], "indisponiveis": set(), "pedidos_mes": set(), "qtd_segundas": 0, "qtd_sextas": 0},
        "Dr. Eduardo Massarenti": {"preferidos": [0, 1, 2, 3, 4], "evitar": [], "dias_seguidos": False, "junto_com": ["Dr. Eduardo Gomes"], "indisponiveis": set(), "pedidos_mes": set(), "qtd_segundas": 0, "qtd_sextas": 0},
        "Dra. Natália": {"preferidos": [1, 2, 4], "evitar": [0, 3], "dias_seguidos": False, "junto_com": [], "indisponiveis": set(), "pedidos_mes": set(), "qtd_segundas": 0, "qtd_sextas": 0},
        "Dr. Eduardo Gomes": {"preferidos": [2, 4], "evitar": [0, 1, 3], "dias_seguidos": False, "junto_com": [], "indisponiveis": set(), "pedidos_mes": set(), "qtd_segundas": 0, "qtd_sextas": 0},
        "Dra. Carolina": {"preferidos": [0, 1, 2, 3, 4], "evitar": [], "dias_seguidos": True, "junto_com": ["Dra. Natália"], "indisponiveis": set(), "pedidos_mes": set(), "qtd_segundas": 0, "qtd_sextas": 0},
    }


def aplicar_reuniao_geral(semana, data_reuniao, procuradores, dias_ja_escalados_semana):
    if data_reuniao is None:
        return
    for d in semana:
        if d["data"] == data_reuniao:
            if "REUNIÃO GERAL" not in d["eventos"]:
                d["eventos"].append("REUNIÃO GERAL")
            if not d["conta_como_util"]:
                return
            for nome, dados in procuradores.items():
                if data_reuniao in dados["indisponiveis"]:
                    continue
                if nome not in d["procuradores"]:
                    d["procuradores"].append(nome)
                    dias_ja_escalados_semana.setdefault(nome, []).append(data_reuniao)
                    if data_reuniao.weekday() == 0:
                        dados["qtd_segundas"] += 1
                    elif data_reuniao.weekday() == 4:
                        dados["qtd_sextas"] += 1
            return


def escalar_procurador_na_semana(semana, nome, dados, meta_dias, ja_escalados=None):
    ja_escalados = list(ja_escalados or [])
    restantes = min(meta_dias, 2) - len(ja_escalados)
    if restantes <= 0:
        return ja_escalados

    candidatos = []
    for d in semana:
        if not d["conta_como_util"] or d["data"] in dados["indisponiveis"] or d["data"] in ja_escalados:
            continue
        dt = d["data"]
        pontos = 0
        if dt in dados["pedidos_mes"]:
            pontos += 20
        if dt.weekday() in dados["preferidos"]:
            pontos += 10
        if dt.weekday() in dados["evitar"]:
            pontos -= 10
        if dt.weekday() == 0 and dados["qtd_segundas"] == 0:
            pontos += 6
        if dt.weekday() == 4 and dados["qtd_sextas"] == 0:
            pontos += 6
        candidatos.append((pontos, dt))

    candidatos.sort(key=lambda x: x[0], reverse=True)
    if not candidatos:
        return ja_escalados

    mapa = {d["data"]: d for d in semana}
    escolhidos = [dt for _, dt in candidatos[:restantes]]
    for dt in escolhidos:
        if nome not in mapa[dt]["procuradores"]:
            mapa[dt]["procuradores"].append(nome)
            if dt.weekday() == 0:
                dados["qtd_segundas"] += 1
            elif dt.weekday() == 4:
                dados["qtd_sextas"] += 1
    return ja_escalados + escolhidos


def garantir_cobertura_minima_semana(semana, procuradores, ordem, dias_por_proc, meta_dias: int = 2):
    for d in semana:
        if not d["conta_como_util"] or d["procuradores"]:
            continue
        dt = d["data"]
        disp = [n for n in ordem if dt not in procuradores[n]["indisponiveis"]]
        if not disp:
            continue
        # Só escolhe quem ainda não atingiu a meta da semana (2 dias, ou 1 em semana com feriado terça/quinta)
        abaixo_meta = [n for n in disp if len(dias_por_proc.get(n, [])) < meta_dias]
        pool = abaixo_meta if abaixo_meta else disp
        escolhido = min(pool, key=lambda n: len(dias_por_proc.get(n, [])))
        d["procuradores"].append(escolhido)
        dias_por_proc.setdefault(escolhido, []).append(dt)



def montar_html_escala(semanas: list[list[dict]], titulo: str, observacoes: str = "") -> str:
    dias_topo = ["Domingo", "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado"]
    linhas_html = ""
    for semana in semanas:
        linhas_html += "<tr>"
        for d in semana:
            bg = "#f1f3f6" if not d["no_mes"] else ("#fdecea" if d["feriado"] else ("#f8f9fa" if not d["conta_como_util"] else "#ffffff"))
            cor_dia = "#7a828e" if not d["no_mes"] else "#162b47"
            conteudo = f"<div style='font-weight:bold;font-size:13px;color:{cor_dia};margin-bottom:4px;'>{d['dia_mes']:02d}</div>"
            if d["feriado"]:
                conteudo += f"<div style='color:#b42318;font-weight:bold;font-size:10.5px;margin-bottom:3px;'>{d['feriado']}</div>"
            for proc in d["procuradores"]:
                conteudo += f"<div style='font-size:10.5px;line-height:1.35;font-weight:600;color:#111;white-space:nowrap;'>{proc.upper()}</div>"
            linhas_html += f"<td style='border:1px solid #adb9ca;vertical-align:top;height:82px;padding:5px 6px;background:{bg};'>{conteudo}</td>"
        linhas_html += "</tr>"

    bloco_obs = (
        f"<div style='border:1px solid #adb9ca;border-top:none;padding:9px 12px;background:#f8fafc;font-size:12px;color:#111;'>"
        f"<strong>Observações:</strong> {observacoes}</div>"
        if observacoes else ""
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>{titulo}</title>
  <style>
    @page {{ size: A4 landscape; margin: 8mm; }}
    body {{ margin:0; padding:8px; background:#fff; font-family:Arial,sans-serif; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
  </style>
</head>
<body>
  <div style="font-family:Arial,sans-serif;width:100%;">
    <div style="background:#162b47;color:#fff;padding:14px 12px;text-align:center;border-radius:6px 6px 0 0;">
      <h1 style="margin:0;font-size:26px;text-transform:uppercase;">{titulo}</h1>
      <div style="font-size:13px;color:#dbe7f5;">Procuradoria Jurídica do Município</div>
    </div>
    <table style="width:100%;border-collapse:collapse;table-layout:fixed;">
      <thead><tr style="background:#274975;color:#fff;">{''.join(f'<th style="border:1px solid #162b47;padding:9px 4px;font-size:13px;">{d}</th>' for d in dias_topo)}</tr></thead>
      <tbody>{linhas_html}</tbody>
    </table>
    {bloco_obs}
  </div>
</body>
</html>"""


def _serializar_semanas_escala(semanas: list[list[dict]]) -> list[list[dict]]:
    saida = []
    for semana in semanas:
        linha = []
        for d in semana:
            item = dict(d)
            if hasattr(item.get("data"), "isoformat"):
                item["data"] = item["data"].isoformat()
            linha.append(item)
        saida.append(linha)
    return saida


def pagina_escala() -> None:
    st.title("Escala da Procuradoria Jurídica")

    with st.sidebar:
        st.header("Configuração do Mês")
        ano = st.number_input("Ano", min_value=2025, max_value=2035, value=2027, step=1)
        mes = st.selectbox("Mês", options=list(MESES_PT.keys()), format_func=lambda m: MESES_PT[m], index=0)
        tem_reuniao = st.checkbox("Tem Reunião Geral?", value=True)
        data_reuniao = st.date_input("Data da Reunião Geral", value=date(ano, mes, 26 if mes == 1 else 15)) if tem_reuniao else None
        observacoes = st.text_area("Observações extras (rodapé)", height=90)

    aba1, aba2, aba3 = st.tabs(["1. Feriados", "2. Bloqueios e Pedidos", "3. Prévia e Impressão"])

    with aba1:
        c1, c2, c3 = st.columns([1.2, 2, 1])
        dt_fer = c1.date_input("Data", value=date(ano, mes, 1), key="fer_dt")
        mot_fer = c2.text_input("Motivo", key="fer_mot")
        if c3.button("Salvar / Alterar", type="primary"):
            st.session_state.feriados[dt_fer] = mot_fer.strip() or "Feriado / Ponto Facultativo"
            st.rerun()
        for dt, mot in sorted((k, v) for k, v in st.session_state.feriados.items() if k.year == ano and k.month == mes):
            ca, cb = st.columns([4, 1])
            ca.write(f"• **{dt.strftime('%d/%m/%Y')}** — {mot}")
            if cb.button("Remover", key=f"rm_{dt}"):
                st.session_state.feriados.pop(dt, None)
                st.rerun()
        if st.button("Restaurar feriados padrão"):
            st.session_state.feriados = dict(FERIADOS_GERAIS_PADRAO)
            st.rerun()

    with aba2:
        bloqueios_auto = obter_bloqueios_de_afastamentos(st.session_state.afastamentos)
        proc_sel = st.selectbox("Procurador", NOMES_PROCURADORES)
        tipo_sel = st.radio("Marcação manual", ["bloqueios", "pedidos"], horizontal=True)
        _, qtd = calendar.monthrange(ano, mes)
        for ini in range(1, qtd + 1, 7):
            cols = st.columns(7)
            for idx, dia_num in enumerate(range(ini, min(ini + 7, qtd + 1))):
                dt_a = date(ano, mes, dia_num)
                auto_bloq = tipo_sel == "bloqueios" and dt_a in bloqueios_auto.get(proc_sel, set())
                marcado = dt_a in st.session_state[tipo_sel][proc_sel] or auto_bloq
                val = cols[idx].checkbox(f"{dia_num:02d}", value=marcado, disabled=auto_bloq, key=f"chk_{tipo_sel}_{proc_sel}_{ano}_{mes}_{dia_num}")
                if not auto_bloq:
                    if val:
                        st.session_state[tipo_sel][proc_sel].add(dt_a)
                    else:
                        st.session_state[tipo_sel][proc_sel].discard(dt_a)

    with aba3:
        procuradores = criar_perfil_procuradores()
        bloqueios_auto = obter_bloqueios_de_afastamentos(st.session_state.afastamentos)
        for nome, dados in procuradores.items():
            dados["indisponiveis"] = set(st.session_state.bloqueios[nome]) | bloqueios_auto.get(nome, set())
            dados["pedidos_mes"] = set(st.session_state.pedidos[nome])

        semanas = aplicar_feriados_e_eventos(gerar_semanas_mes(ano, mes), st.session_state.feriados)
        ano_ant, mes_ant = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
        chave_mes = f"{ano}-{mes:02d}"
        chave_ant = f"{ano_ant}-{mes_ant:02d}"

        ultima_ant = (
            st.session_state.ultima_semana_por_mes.get((ano_ant, mes_ant))
            or st.session_state.ultima_semana_por_mes.get(chave_ant)
            or []
        )
        mapa_ant = {}
        for d in ultima_ant:
            dt_val = d["data"]
            if isinstance(dt_val, str):
                dt_val = date.fromisoformat(dt_val[:10])
            mapa_ant[dt_val] = list(d["procuradores"])

        for idx_s, semana in enumerate(semanas):
            meta = definir_meta_dias_semana(semana)
            esc_sem: dict[str, list[date]] = {}
            if idx_s == 0 and mapa_ant:
                for d in semana:
                    for p in mapa_ant.get(d["data"], []):
                        if p not in d["procuradores"]:
                            d["procuradores"].append(p)
                        esc_sem.setdefault(p, []).append(d["data"])
            aplicar_reuniao_geral(semana, data_reuniao, procuradores, esc_sem)
                        for nome in NOMES_PROCURADORES:
                esc_sem[nome] = escalar_procurador_na_semana(
                    semana, nome, procuradores[nome], meta, esc_sem.get(nome, [])
                )
            garantir_cobertura_minima_semana(semana, procuradores, NOMES_PROCURADORES, esc_sem, meta)


        ultima_sem_serializada = [
            {"data": d["data"].isoformat(), "procuradores": list(d["procuradores"])}
            for d in semanas[-1]
        ] if semanas else []

        if semanas:
            st.session_state.ultima_semana_por_mes[(ano, mes)] = [
                {"data": d["data"], "procuradores": list(d["procuradores"])} for d in semanas[-1]
            ]
            st.session_state.ultima_semana_por_mes[chave_mes] = ultima_sem_serializada

        obs_rodape = montar_texto_rodape_afastamentos(
            st.session_state.afastamentos, ano, mes, st.session_state.feriados, observacoes
        )
        titulo_mes = f"{MESES_PT[mes]} {ano}"
        html_final = montar_html_escala(semanas, titulo_mes, obs_rodape)

        obs_salva = st.text_input(
            "Observação para o histórico no Sheets (opcional)",
            key=f"obs_escala_{chave_mes}",
            placeholder="Ex.: fechada após ajuste de férias",
        )
        c_dl, c_sv = st.columns([1.6, 1.4])
        with c_dl:
            st.download_button(
                f"Baixar HTML ({titulo_mes})",
                data=html_final.encode("utf-8"),
                file_name=f"Escala_{mes:02d}_{ano}_Impressao.html",
                mime="text/html",
                type="primary",
                use_container_width=True,
            )
        with c_sv:
            if st.button("💾 Salvar escala do mês", key=f"btn_salvar_escala_{chave_mes}", use_container_width=True):
                payload = {
                    "titulo": titulo_mes,
                    "observacoes_rodape": obs_rodape,
                    "ultima_semana": ultima_sem_serializada,
                    "semanas": _serializar_semanas_escala(semanas),
                }
                ok = salvar_escala_mes(
                    chave_mes=chave_mes,
                    ano=int(ano),
                    mes=int(mes),
                    dados_escala=payload,
                    ultima_semana=str(ultima_sem_serializada),
                    observacao=obs_salva.strip(),
                )
                if ok:
                    st.session_state.setdefault("escalas_salvas", {})[chave_mes] = {
                        "chave_mes": chave_mes,
                        "ano": int(ano),
                        "mes": int(mes),
                        "ultima_semana": str(ultima_sem_serializada),
                        "observacao": obs_salva.strip(),
                        "dados": payload,
                    }
                    st.success(f"Escala de {chave_mes} salva na aba escalas_salvas.")

        components.html(html_final, height=580, scrolling=True)
