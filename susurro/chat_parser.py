"""Parser de exportaciones de WhatsApp (formato iOS/Android en español).

Formatos soportados:
  [27/7/26, 21:24:21] Nombre: texto            (iOS)
  27/7/26, 21:24 - Nombre: texto               (Android)
Adjuntos:  <adjunto: 00000001-AUDIO-2026-01-01-12-00-00.opus>  /  <attached: ...>
           archivo.opus (archivo adjunto)
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

INVISIBLES = "‎‏‪‬﻿"

RE_IOS = re.compile(r"^\[(\d{1,2})/(\d{1,2})/(\d{2,4}),? (\d{1,2}):(\d{2})(?::(\d{2}))?\] ([^:]+?): ?(.*)$")
RE_ANDROID = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2,4}),? (\d{1,2}):(\d{2})(?::(\d{2}))? - ([^:]+?): ?(.*)$")
RE_ADJUNTO = re.compile(r"<(?:adjunto|attached|archivo adjunto): ([^>]+)>")
RE_ADJUNTO_ANDROID = re.compile(r"^(\S+\.\w{2,4}) \((?:archivo adjunto|file attached)\)")
RE_EDITADO = re.compile(r"\s*<(?:Se editó este mensaje\.|This message was edited)>\s*")

OMITIDOS = {
    "audio omitido": "audio",
    "imagen omitida": "imagen",
    "video omitido": "video",
    "sticker omitido": "sticker",
    "gif omitido": "gif",
    "documento omitido": "documento",
}

SISTEMA = (
    "Los mensajes y las llamadas están cifrados",
    "Esperando el mensaje",
    "Se eliminó este mensaje",
    "Eliminaste este mensaje",
    "Llamada de voz perdida",
    "Videollamada perdida",
)

EXT_TIPO = {
    "opus": "audio", "ogg": "audio", "m4a": "audio", "mp3": "audio", "wav": "audio", "aac": "audio",
    "jpg": "imagen", "jpeg": "imagen", "png": "imagen", "heic": "imagen",
    "webp": "sticker",
    "mp4": "video", "mov": "video", "3gp": "video",
    "pdf": "documento", "vcf": "contacto",
}


@dataclass
class Mensaje:
    idx: int
    fecha: datetime
    emisor_raw: str
    emisor: str
    texto: str
    adjunto: str | None = None
    tipo: str = "texto"          # texto | audio | imagen | video | gif | sticker | documento | sistema
    omitido: bool = False
    editado: bool = False
    lineas: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["fecha"] = self.fecha.isoformat()
        return d


def _limpiar(s: str) -> str:
    for ch in INVISIBLES:
        s = s.replace(ch, "")
    return s.rstrip("\r\n")


def _fecha(d, m, y, hh, mm, ss) -> datetime:
    y = int(y)
    if y < 100:
        y += 2000
    return datetime(y, int(m), int(d), int(hh), int(mm), int(ss or 0))


def tipo_por_nombre(nombre: str) -> str:
    up = nombre.upper()
    for marca, tipo in (("-AUDIO-", "audio"), ("-PHOTO-", "imagen"), ("-VIDEO-", "video"),
                        ("-GIF-", "gif"), ("-STICKER-", "sticker")):
        if marca in up:
            return tipo
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    return EXT_TIPO.get(ext, "documento")


def _clasificar(msg: Mensaje) -> None:
    texto = RE_EDITADO.sub(" ", msg.texto).strip()
    if texto != msg.texto.strip():
        msg.editado = True
    m = RE_ADJUNTO.search(texto) or RE_ADJUNTO_ANDROID.search(texto)
    if m:
        msg.adjunto = m.group(1).strip()
        msg.tipo = tipo_por_nombre(msg.adjunto)
        texto = (texto[: m.start()] + texto[m.end():]).strip()
    else:
        low = texto.lower()
        for marca, tipo in OMITIDOS.items():
            if low.endswith(marca):
                msg.tipo = tipo
                msg.omitido = True
                texto = texto[: len(texto) - len(marca)].strip()
                break
    if any(texto.startswith(s) for s in SISTEMA) and msg.tipo == "texto":
        msg.tipo = "sistema"
    msg.texto = texto


def parse_chat(path: str | Path, participantes: dict[str, str] | None = None) -> list[Mensaje]:
    participantes = participantes or {}
    mensajes: list[Mensaje] = []
    actual: Mensaje | None = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for n, linea in enumerate(fh, start=1):
            linea = _limpiar(linea)
            m = RE_IOS.match(linea) or RE_ANDROID.match(linea)
            if m:
                d, mo, y, hh, mi, ss, emisor, texto = m.groups()
                emisor = emisor.strip()
                actual = Mensaje(
                    idx=len(mensajes), fecha=_fecha(d, mo, y, hh, mi, ss), emisor_raw=emisor,
                    emisor=participantes.get(emisor, emisor), texto=texto, lineas=[n],
                )
                mensajes.append(actual)
            elif actual is not None:
                actual.texto += "\n" + linea
                actual.lineas.append(n)
    for msg in mensajes:
        _clasificar(msg)
    # Orden cronológico estable (los exports a veces traen el aviso de cifrado desordenado)
    mensajes.sort(key=lambda x: (x.fecha, x.idx))
    for i, msg in enumerate(mensajes):
        msg.idx = i
    return mensajes


def contexto(mensajes: list[Mensaje], idx: int, n: int = 3, max_chars: int = 200) -> dict:
    """Mensajes anteriores y posteriores (solo con contenido textual útil)."""
    def fmt(m: Mensaje) -> dict:
        t = m.texto if m.texto else f"[{m.tipo}]"
        return {"idx": m.idx, "fecha": m.fecha.isoformat(), "emisor": m.emisor, "texto": t[:max_chars]}

    antes: list[dict] = []
    despues: list[dict] = []
    i = idx - 1
    while i >= 0 and len(antes) < n:
        if mensajes[i].tipo != "sistema":
            antes.insert(0, fmt(mensajes[i]))
        i -= 1
    i = idx + 1
    while i < len(mensajes) and len(despues) < n:
        if mensajes[i].tipo != "sistema":
            despues.append(fmt(mensajes[i]))
        i += 1
    return {"anteriores": antes, "posteriores": despues}
