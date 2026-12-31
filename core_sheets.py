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
