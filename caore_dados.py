import calendar
from datetime import date, timedelta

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
    date(2027, 12, 31): "Véspera de Confraternização Universal",
}


def eh_dia_util_juridico(dia: date, feriados: dict[date, str]) -> bool:
    return dia.weekday() in (0, 1, 2, 3, 4) and dia not in feriados


def subtrair_dias_uteis(data_ref: date, qtd_dias: int, feriados: dict[date, str]) -> date:
    atual = data_ref
    restantes = qtd_dias
    while restantes > 0:
        atual -= timedelta(days=1)
        if eh_dia_util_juridico(atual, feriados):
            restantes -= 1
    return atual


def proximo_dia_util(data_ref: date, feriados: dict[date, str]) -> date:
    atual = data_ref
    while not eh_dia_util_juridico(atual, feriados):
        atual += timedelta(days=1)
    return atual


def ultimo_dia_mes(ano: int, mes: int) -> date:
    return date(ano, mes, calendar.monthrange(ano, mes)[1])
