"""Inventario multimedia: vincula cada archivo con su mensaje, emisor, fecha y contexto."""
from __future__ import annotations

from pathlib import Path

from .chat_parser import Mensaje, contexto, tipo_por_nombre


def inventario(mensajes: list[Mensaje], export_dir: Path, n_contexto: int = 3) -> dict:
    """Devuelve {'items': [...], 'huerfanos': [...], 'omitidos': {tipo: {emisor: n}}}."""
    items = []
    referenciados = set()
    omitidos: dict[str, dict[str, int]] = {}
    for m in mensajes:
        if m.omitido:
            omitidos.setdefault(m.tipo, {}).setdefault(m.emisor, 0)
            omitidos[m.tipo][m.emisor] += 1
        if not m.adjunto:
            continue
        referenciados.add(m.adjunto)
        ruta = export_dir / m.adjunto
        items.append({
            "archivo": m.adjunto,
            "ruta": str(ruta),
            "existe": ruta.exists(),
            "tipo": m.tipo,
            "msg_idx": m.idx,
            "emisor": m.emisor,
            "fecha": m.fecha.isoformat(),
            "pie": m.texto,  # texto que acompaña al adjunto (caption)
            "contexto": contexto(mensajes, m.idx, n_contexto),
        })
    huerfanos: list[dict] = []
    if export_dir.exists():
        for p in sorted(export_dir.iterdir()):
            if p.is_file() and p.name not in referenciados and not p.name.startswith(("_chat", ".")):
                huerfanos.append({"archivo": p.name, "ruta": str(p), "tipo": tipo_por_nombre(p.name),
                                  "emisor": "desconocido", "fecha": None, "pie": "", "existe": True,
                                  "contexto": {"anteriores": [], "posteriores": []}, "msg_idx": None})
    return {"items": items, "huerfanos": huerfanos, "omitidos": omitidos}


def audios(inv: dict, formatos: list[str]) -> list[dict]:
    fmts = {f.lower() for f in formatos}
    out = []
    for it in inv["items"] + inv["huerfanos"]:
        ext = it["archivo"].rsplit(".", 1)[-1].lower()
        if it["tipo"] == "audio" or (ext in fmts and it["tipo"] != "video"):
            out.append(it)
    return out
