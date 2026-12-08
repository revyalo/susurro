"""Agregación de evidencias en preferencias clasificadas + validación manual (curación)."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .extractor import Evidencia

CLASES = [
    "Confirmado explícitamente",
    "Respaldado por varias menciones",
    "Preferencia probable",
    "Información insuficiente",
    "Preferencia negativa",
]
PESO_CLASE = {CLASES[0]: 1.0, CLASES[1]: 0.8, CLASES[2]: 0.5, CLASES[3]: 0.15, CLASES[4]: -1.0}
RELEVANTES = {"propia", "sobre_objetivo"}


def cargar_curacion(path: Path) -> dict:
    """Formato de config/curacion.json:
    {
      "descartar": {"<id_evidencia>": "motivo"},                 # falsos positivos
      "atribucion": {"<id_evidencia>": "propia|terceros|..."},   # corregir a quién pertenece
      "polaridad": {"<id_evidencia>": "positiva|negativa|..."},
      "preferencias": {"<categoria>|<preferencia>": {"clasificacion": "...", "nota": "..."}},
      "evidencias_manuales": [ {...campos de Evidencia...} ]    # hallazgos verificados a mano (p. ej. imágenes)
    }"""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def aplicar_curacion(evs: list[Evidencia], cur: dict) -> tuple[list[Evidencia], list[dict]]:
    descartar = cur.get("descartar", {})
    atr = cur.get("atribucion", {})
    pol = cur.get("polaridad", {})
    activas, descartadas = [], []
    for e in evs:
        base_id = e.id.rstrip("dpr") if e.id[-1] in "dpr" and len(e.id) == 13 else e.id
        if e.id in descartar or base_id in descartar:
            descartadas.append({"id": e.id, "categoria": e.categoria, "preferencia": e.preferencia,
                                "motivo": descartar.get(e.id) or descartar.get(base_id)})
            continue
        if e.id in atr:
            e.atribucion = atr[e.id]
        if e.id in pol:
            e.polaridad = pol[e.id]
        activas.append(e)
    for m in cur.get("evidencias_manuales", []):
        activas.append(Evidencia(**m))
    return activas, descartadas


def clasificar(evs: list[Evidencia]) -> tuple[str, str]:
    """Devuelve (clase, justificación) según las evidencias atribuibles a la persona objetivo."""
    rel = [e for e in evs if e.atribucion in RELEVANTES]
    if not rel:
        return CLASES[3], "solo menciones de terceros, de otra persona o sin atribución clara"
    neg = [e for e in rel if e.polaridad in ("negativa", "carencia")]
    pos = [e for e in rel if e.polaridad in ("positiva", "deseo", "regalo_recibido")]
    if neg and len(neg) >= len(pos):
        car = sum(e.polaridad == "carencia" for e in neg)
        detalle = f" ({car} indican que no lo tiene)" if car else ""
        return CLASES[4], f"{len(neg)} expresión(es) negativa(s){detalle} frente a {len(pos)} positiva(s)"
    explicitas = [e for e in pos if e.atribucion == "propia" and e.confianza >= 0.6]
    if explicitas:
        return CLASES[0], f"{len(explicitas)} afirmación(es) explícita(s) en primera persona"
    fechas = {e.fecha[:10] for e in rel}
    if len(rel) >= 3 and len(fechas) >= 2:
        return CLASES[1], f"{len(rel)} menciones en {len(fechas)} días distintos"
    if pos or max(e.confianza for e in rel) >= 0.5:
        return CLASES[2], "indicios favorables, pero sin confirmación explícita"
    return CLASES[3], f"{len(rel)} mención(es) casual(es) sin valoración"


def agregar(evs: list[Evidencia], cur: dict | None = None) -> list[dict]:
    cur = cur or {}
    grupos: dict[tuple[str, str], list[Evidencia]] = defaultdict(list)
    for e in evs:
        grupos[(e.categoria, e.preferencia)].append(e)
    prefs: list[dict[str, Any]] = []
    for (cat, pref), lista in grupos.items():
        clase, just = clasificar(lista)
        manual = cur.get("preferencias", {}).get(f"{cat}|{pref}")
        if manual:
            clase = manual.get("clasificacion", clase)
            just = f"{just}. Validación manual: {manual.get('nota', '')}".strip()
        rel = [e for e in lista if e.atribucion in RELEVANTES]
        fuentes = sorted({e.tipo_fuente for e in lista})
        prefs.append({
            "categoria": cat,
            "preferencia": pref,
            "clasificacion": clase,
            "justificacion": just,
            "menciones_totales": len(lista),
            "menciones_atribuibles": len(rel),
            "menciones_terceros_u_otros": len(lista) - len(rel),
            "polaridades": {p: sum(1 for e in rel if e.polaridad == p) for p in
                            sorted({e.polaridad for e in rel})},
            "confianza_max": max((e.confianza for e in rel), default=0.0),
            "confianza_media": round(sum(e.confianza for e in rel) / len(rel), 2) if rel else 0.0,
            "fuentes": fuentes,
            "primera_fecha": min(e.fecha for e in lista),
            "ultima_fecha": max(e.fecha for e in lista),
            "evidencias": [e.id for e in sorted(lista, key=lambda x: -x.confianza)],
            "aplicacion_regalo": lista[0].aplicacion_regalo,
            "nota_manual": (manual or {}).get("nota"),
        })
    orden = {c: i for i, c in enumerate(CLASES)}
    prefs.sort(key=lambda p: (orden[p["clasificacion"]], -p["menciones_atribuibles"], -p["confianza_max"]))
    return prefs
