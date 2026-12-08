"""Benchmark de configuraciones de transcripción: velocidad (RTF) y diferencia frente a una referencia (WER).

La referencia son las transcripciones ya guardadas en data/transcripciones (normalmente large-v3 con
detección de idioma). El WER mide cuánto se aleja cada variante de esa referencia, no del texto real:
sirve para comparar configuraciones, no como precisión absoluta.
"""
from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

from .config import Config
from .pipeline import cargar_transcripciones, crear_transcriptor

log = logging.getLogger(__name__)

VARIANTES_POR_DEFECTO = [
    {"nombre": "large-v3 · idioma fijo", "modelo": "large-v3", "modo_idioma": "fijo"},
    {"nombre": "turbo · idioma fijo", "modelo": "large-v3-turbo", "modo_idioma": "fijo"},
    {"nombre": "turbo · fijo + refinado large-v3", "modelo": "large-v3-turbo", "modo_idioma": "fijo",
     "modelo_refinado": "large-v3"},
]


def normalizar(texto: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9ñ]+", t)


def distancia(a: list[str], b: list[str]) -> int:
    """Distancia de edición por palabras (Levenshtein)."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, y in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y))
        prev = cur
    return prev[-1]


def wer(referencia: str, hipotesis: str) -> tuple[int, int]:
    r, h = normalizar(referencia), normalizar(hipotesis)
    return distancia(r, h), len(r)


def elegir_muestra(trans: dict[str, dict], n: int) -> list[dict]:
    """Muestra estratificada por duración (cortos, medios y largos), determinista."""
    orden = sorted(trans.values(), key=lambda t: t["duracion_s"])
    if n >= len(orden):
        return orden
    paso = (len(orden) - 1) / max(1, n - 1)
    return [orden[round(i * paso)] for i in range(n)]


def ejecutar(cfg: Config, n: int = 8, variantes: list[dict] | None = None) -> dict:
    trans = cargar_transcripciones(cfg)
    if not trans:
        raise RuntimeError("No hay transcripciones de referencia: ejecuta antes `susurro transcribir`.")
    muestra = elegir_muestra(trans, n)
    ref_cfg = muestra[0].get("modelo", "?")
    filas = [{
        "nombre": f"{ref_cfg} · detección de idioma (referencia)",
        "audio_s": sum(t["duracion_s"] for t in muestra),
        "proceso_s": sum(t["segundos_proceso"] for t in muestra),
        "errores": 0, "palabras": sum(len(normalizar(t["texto"])) for t in muestra),
        "dudosos": sum(t["revision_manual"] for t in muestra), "refinados": 0, "referencia": True,
    }]
    for v in variantes or VARIANTES_POR_DEFECTO:
        ajustes = {k: v.get(k) for k in ("modelo", "modo_idioma", "modelo_refinado", "lote")}
        tr, _ = crear_transcriptor(cfg, **ajustes)
        tr.modelo  # noqa: B018 — precarga para no contar la carga del modelo en el tiempo
        if tr.aj.modelo_refinado:
            tr._cargar(tr.aj.modelo_refinado)
        fila: dict[str, Any] = {"nombre": v["nombre"], "audio_s": 0.0, "proceso_s": 0.0, "errores": 0, "palabras": 0,
                "dudosos": 0, "refinados": 0, "referencia": False, "detalle": []}
        for ref in muestra:
            path = cfg.export_dir / ref["archivo"]
            res = tr.transcribir(path)
            e, p = wer(ref["texto"], res["texto"])
            fila["audio_s"] += res["duracion_s"]
            fila["proceso_s"] += res["segundos_proceso"]
            fila["errores"] += e
            fila["palabras"] += p
            fila["dudosos"] += int(res["revision_manual"])
            fila["refinados"] += res.get("segmentos_refinados", 0) or 0
            fila["detalle"].append({"archivo": ref["archivo"], "duracion_s": res["duracion_s"],
                                    "proceso_s": res["segundos_proceso"], "wer": round(e / max(1, p), 3)})
            log.info("[%s] %s: %.1fs audio → %.1fs (WER %.1f%%)", v["nombre"], ref["archivo"], res["duracion_s"],
                     res["segundos_proceso"], 100 * e / max(1, p))
        filas.append(fila)
    for f in filas:
        f["rtf"] = round(f["proceso_s"] / max(0.01, f["audio_s"]), 2)
        f["wer"] = round(f["errores"] / max(1, f["palabras"]), 3)
    ref = filas[0]
    for f in filas:
        f["aceleracion"] = round(ref["proceso_s"] / max(0.01, f["proceso_s"]), 2)
    return {"muestra": [t["archivo"] for t in muestra], "n": len(muestra), "variantes": filas,
            "fecha": time.strftime("%Y-%m-%dT%H:%M:%S")}


def wer_txt(f: dict) -> str:
    return "—" if f["referencia"] else f"{100 * f['wer']:.1f} %"


def informe(res: dict, hw: dict) -> str:
    L = ["# Benchmark de transcripción", "",
         f"_{res['fecha'][:16].replace('T', ' ')} · {res['n']} audios (muestra estratificada por duración) · "
         f"{hw.get('cpu')} · {hw.get('ram_gb')} GB RAM · GPU CUDA: {hw.get('gpus_cuda')}_", "",
         "| Configuración | Audio | Cómputo | RTF ↓ | Aceleración | WER vs referencia ↓ | Audios dudosos | Segm. refinados |",
         "|---|---|---|---|---|---|---|---|"]
    for f in res["variantes"]:
        L.append(f"| {f['nombre']} | {f['audio_s']:.0f} s | {f['proceso_s']:.0f} s | {f['rtf']} | ×{f['aceleracion']} | "
                 f"{wer_txt(f)} | {f['dudosos']} | {f['refinados']} |")
    L += ["", "- **RTF** (real-time factor) = tiempo de cómputo / duración del audio. "
              "Menos es mejor; < 1 es más rápido que tiempo real.",
          "- **WER vs referencia**: palabras distintas respecto a la transcripción de referencia. No es precisión absoluta.",
          "- El tiempo de carga del modelo no se incluye en las variantes; en la referencia, el primer audio sí lo incluía.", ""]
    return "\n".join(L)


def guardar(cfg: Config, res: dict, hw: dict) -> list[Path]:
    out = cfg.output_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "benchmark.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "benchmark.md").write_text(informe(res, hw), encoding="utf-8")
    return [out / "benchmark.json", out / "benchmark.md"]
