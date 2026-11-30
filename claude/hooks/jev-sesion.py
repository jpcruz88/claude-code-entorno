#!/usr/bin/env python3
"""UserPromptSubmit: en modo sombra, Jev dice qué modelo y esfuerzo usaría en la sesión principal.

Solo anota: no cambia el modelo, no imprime nada y corre en segundo plano (`async`). Sirve
para medir, antes de encenderlo, si Jev acertaría al elegir el modelo de la sesión.

Apagado por omisión, porque manda los mensajes del usuario a Jev por OpenRouter. Se activa
con `"sesion": "sombra"` en ~/.claude/jev/config.json.

Jev recibe el mensaje y los tres anteriores del usuario. Antes de salir se quita el texto
pegado y se tapan las claves reconocibles. No salen las respuestas de Claude ni los archivos.
En ~/.claude/jev/decisiones.jsonl queda una línea `sesion` por mensaje, sin su texto.

Cualquier fallo propio sale con código 0 y sin texto.
"""
import datetime
import json
import os
import re
import sys

sys.dont_write_bytecode = True
MODELOS = ["haiku", "sonnet", "opus"]
ESFUERZOS = ["low", "medium", "high", "xhigh"]
MENSAJES_ANTERIORES = 3
MENSAJE_MAX = 4000
PEGADO = re.compile(r"<pasted_content\b.*?(?:</pasted_content[^>]*>|\Z)", re.S)
CLAVES = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S),
    re.compile(r"\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|glpat|xox[a-z])[-_][\w-]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]+\.[\w-]+"),
    re.compile(r"(?i)\b(?:contraseña|password|passwd|clave|token|secret|api[_-]?key)\b[\"']?\s*(?:es|is|[:=])\s*\S+"),
    re.compile(r"(?<![\w/+-])(?=[\w/+-]*\d)[\w/+-]{32,}={0,2}"),
]


def limpiar(texto):
    texto = PEGADO.sub("[texto pegado]", texto)
    for patron in CLAVES:
        texto = patron.sub("[clave]", texto)
    return texto[:MENSAJE_MAX]


def leer_transcripcion(hilo, ruta):
    """(mensajes del usuario, modelo, esfuerzo, tokens de contexto) de la sesión principal."""
    mensajes, modelo, esfuerzo, contexto = [], None, None, None
    for d in hilo._lineas(ruta):
        if d.get("isSidechain"):
            continue
        if d["type"] == "user":
            texto = hilo._mensaje_del_usuario(d)
            if texto:
                mensajes.append(texto)
            continue
        mensaje = d.get("message") or {}
        uso = mensaje.get("usage")
        if isinstance(uso, dict) and mensaje.get("model") != "<synthetic>":
            modelo, esfuerzo = mensaje.get("model"), d.get("effort")
            contexto = sum(uso.get(c) or 0 for c in (
                "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return mensajes, modelo, esfuerzo, contexto


def main():
    entrada = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    prompt = (entrada.get("prompt") or "").strip()
    if not prompt or prompt.startswith(("/", "<task-notification", "<agent-message")):
        return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hilo
    import jev_cliente

    if prompt.startswith(hilo.NO_ES_DEL_USUARIO):
        return
    home = os.path.expanduser("~")
    config = jev_cliente.cargar_config(home)
    if config.get("sesion") != "sombra":
        return
    clave = jev_cliente.leer_clave(home, os.environ)
    if not clave:
        return
    ruta = entrada.get("transcript_path")
    mensajes, modelo, esfuerzo, contexto = (
        leer_transcripcion(hilo, ruta) if ruta else ([], None, None, None))
    if mensajes and mensajes[-1] == prompt:  # corre en segundo plano: puede estar ya escrito
        mensajes.pop()
    encargo = "Mensaje:\n" + limpiar(prompt)
    if mensajes:
        encargo += "\n\nMensajes anteriores:\n" + "\n".join(
            "- " + limpiar(m) for m in mensajes[-MENSAJES_ANTERIORES:])
    m = jev_cliente.decidir("modelo", encargo, MODELOS, config, clave) or {}
    e = jev_cliente.decidir("esfuerzo", encargo, ESFUERZOS, config, clave) or {}
    jev_cliente.registrar(home, {
        "hora": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "session_id": entrada.get("session_id"), "tipo": "sesion", "aplicada": False,
        "modelo_actual": modelo, "esfuerzo_actual": esfuerzo, "contexto": contexto,
        "modelo": m.get("opcion"), "confianza_modelo": m.get("confianza"),
        "esfuerzo": e.get("opcion"), "confianza_esfuerzo": e.get("confianza"),
        "costo": (m.get("costo") or 0) + (e.get("costo") or 0),
    })


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # un error propio nunca debe frenar el trabajo normal
