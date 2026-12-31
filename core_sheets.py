from datetime import datetime
import json
import urllib.parse
import urllib.request
import streamlit as st

CABECALHOS_PADRAO: dict[str, list[str]] = {
    "afastamentos": ["id", "procurador", "tipo", "inicio", "fim", "observacao", "ativo"],
    "registro_processos": [
        "id",
        "registrado_em",
        "data_distribuicao",
        "numero_processo",
        "tipo",
        "eh_retorno",
        "especialidade",
        "peso",
        "destinatario",
        "status",
        "motivo_regra",
        "observacao",
    ],
    "historico_cargos": ["id", "procurador", "cargo", "vigente_desde", "observacao"],
    "ajustes_retorno": ["procurador", "valor"],
    "escalas_salvas": [
        "chave_mes",
        "ano",
        "mes",
        "salvo_em",
        "ultima_semana",
        "observacao",
        "dados_json",
    ],
}


def _config() -> tuple[str, str] | None:
    url = str(st.secrets.get("APPS_SCRIPT_URL", "")).strip()
    token = str(st.secrets.get("APPS_SCRIPT_TOKEN", "")).strip()
    if not url or not token:
        return None
    return url, token


def ler_aba_como_lista(nome_aba: str) -> list[dict]:
    cfg = _config()
    if not cfg:
        return []
    url, token = cfg
    qs = urllib.parse.urlencode({"token": token, "aba": nome_aba})
    req = urllib.request.Request(f"{url}?{qs}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("ok") and isinstance(data.get("dados"), list):
            return data["dados"]
        return []
    except Exception as exc:
        st.warning(f"Falha ao ler '{nome_aba}' no Sheets: {exc}")
        return []


def sobrescrever_aba(nome_aba: str, cabecalho: list[str], linhas: list[dict]) -> bool:
    cfg = _config()
    if not cfg:
        return False
    url, token = cfg
    body = json.dumps({
        "token": token,
        "aba": nome_aba,
        "cabecalho": cabecalho,
        "linhas": linhas,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok"):
            st.warning(f"Sheets retornou erro em '{nome_aba}': {data.get('erro')}")
            return False
        return True
    except Exception as exc:
        st.warning(f"Falha ao salvar '{nome_aba}' no Sheets: {exc}")
        return False


def salvar_ajustes_retorno(ajustes: dict[str, float]) -> bool:
    linhas = [{"procurador": k, "valor": v} for k, v in ajustes.items()]
    return sobrescrever_aba("ajustes_retorno", CABECALHOS_PADRAO["ajustes_retorno"], linhas)


def carregar_escalas_salvas() -> dict[str, dict]:
    linhas = ler_aba_como_lista("escalas_salvas")
    mapa: dict[str, dict] = {}
    for r in linhas:
        chave = str(r.get("chave_mes", "")).strip()
        if not chave:
            continue
        raw_json = r.get("dados_json", "{}")
        try:
            dados = json.loads(raw_json) if isinstance(raw_json, str) and raw_json.strip() else {}
        except Exception:
            dados = {}
        mapa[chave] = {
            "chave_mes": chave,
            "ano": int(float(r.get("ano", 0) or 0)),
            "mes": int(float(r.get("mes", 0) or 0)),
            "salvo_em": str(r.get("salvo_em", "")),
            "ultima_semana": str(r.get("ultima_semana", "")),
            "observacao": str(r.get("observacao", "")),
            "dados": dados,
        }
    return mapa


def salvar_escala_mes(
    chave_mes: str,
    ano: int,
    mes: int,
    dados_escala: dict,
    ultima_semana: str = "",
    observacao: str = "",
) -> bool:
    atual = carregar_escalas_salvas()
    atual[chave_mes] = {
        "chave_mes": chave_mes,
        "ano": ano,
        "mes": mes,
        "salvo_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ultima_semana": ultima_semana,
        "observacao": observacao,
        "dados": dados_escala,
    }
    linhas = [
        {
            "chave_mes": v["chave_mes"],
            "ano": v["ano"],
            "mes": v["mes"],
            "salvo_em": v["salvo_em"],
            "ultima_semana": v["ultima_semana"],
            "observacao": v["observacao"],
            "dados_json": json.dumps(v["dados"], ensure_ascii=False),
        }
        for v in atual.values()
    ]
    return sobrescrever_aba("escalas_salvas", CABECALHOS_PADRAO["escalas_salvas"], linhas)
