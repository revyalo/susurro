"""Puntuación de ideas de regalo y combinaciones (nunca compra nada)."""
from __future__ import annotations

import itertools
import tomllib
from pathlib import Path

from .aggregate import CLASES, PESO_CLASE

PESOS = {  # suman 1.0
    "adecuacion": 0.35, "calidad_evidencias": 0.15, "presupuesto": 0.15, "utilidad": 0.10,
    "originalidad": 0.10, "personalizacion": 0.10, "riesgo": 0.05,
}


def cargar_catalogo(path: Path) -> list[dict]:
    with open(path, "rb") as fh:
        return tomllib.load(fh)["idea"]


def _indice(prefs: list[dict]) -> dict[str, dict]:
    return {f"{p['categoria']}|{p['preferencia']}": p for p in prefs}


def _buscar(idx: dict, clave: str) -> list[dict]:
    if clave.endswith("|*"):
        cat = clave[:-2]
        return [p for k, p in idx.items() if k.startswith(cat + "|")]
    return [idx[clave]] if clave in idx else []


def puntuar(idea: dict, prefs: list[dict], presupuesto_grupo: float, presupuesto_max: float,
            prioritarias: set[str]) -> dict:
    idx = _indice(prefs)
    apoyos, pesos, confs = [], [], []
    for clave in idea["afinidad"]:
        for p in _buscar(idx, clave):
            w = PESO_CLASE[p["clasificacion"]]
            pesos.append(w)
            confs.append(p["confianza_media"])
            apoyos.append(f"{p['preferencia']} → {p['clasificacion']} ({p['menciones_atribuibles']} menc.)")
    # Preferencias prioritarias indicadas por quien regala (conocimiento previo, no evidencia del chat)
    previas = [c for c in idea["afinidad"] if c in prioritarias]
    adec = max(pesos) if pesos else 0.0
    if pesos:
        adec = min(1.0, adec + 0.1 * (sum(1 for w in pesos if w > 0.4) - 1))
    adec = max(adec, 0.6 if previas else 0.0)
    if any(w < 0 for w in pesos):
        adec = min(adec, 0.0)
    falta = [c for c in idea.get("requiere", []) if not any(PESO_CLASE[p["clasificacion"]] >= 0.5 for p in _buscar(idx, c))]
    posee = [c for c in idea.get("riesgo_posesion", []) if _buscar(idx, c)]
    riesgo = 1.0 - 0.5 * bool(falta) - 0.4 * bool(posee)
    pm = idea["precio_max"]
    presu = 1.0 if pm <= presupuesto_grupo else 0.7 if pm <= presupuesto_max else 0.2
    calidad = sum(confs) / len(confs) if confs else (0.3 if previas else 0.0)
    comp = {
        "adecuacion": round(adec, 2), "calidad_evidencias": round(calidad, 2), "presupuesto": presu,
        "utilidad": idea["utilidad"] / 5, "originalidad": idea["originalidad"] / 5,
        "personalizacion": idea["personalizacion"] / 5, "riesgo": round(max(0.0, riesgo), 2),
    }
    total = sum(PESOS[k] * v for k, v in comp.items())
    return {**idea, "puntuacion": round(total * 100, 1), "componentes": comp, "apoyos": apoyos,
            "prioridad_previa": previas, "falta_requisito": falta, "posible_ya_lo_tiene": posee}


def _grupos(idea: dict) -> set[str]:
    return {g.strip() for g in str(idea.get("grupo", "")).split("+") if g.strip()}


def combinaciones(ideas: list[dict], presupuesto_max: float, reglas: list[dict] | None = None) -> list[dict]:
    """Conjuntos mínimos de ideas que cubren los grupos de cada regla del perfil (p. ej. ["musica", "pulsera"]).

    Una idea puede cubrir varios grupos a la vez (grupo = "musica+pulsera"). Se descartan los conjuntos
    redundantes (si sobra una idea, no se propone) y los que no caben ni con el precio mínimo."""
    combos, vistos = [], set()
    for regla in reglas or []:
        objetivo = set(regla["grupos"])
        candidatas = [i for i in ideas if _grupos(i) & objetivo]
        for k in range(1, len(objetivo) + 1):
            for conj in itertools.combinations(candidatas, k):
                cubre = set().union(*(_grupos(i) & objetivo for i in conj))
                if cubre != objetivo:
                    continue
                if any(set().union(*(_grupos(j) & objetivo for j in conj if j is not i)) >= objetivo for i in conj if k > 1):
                    continue  # alguna idea sobra
                pmin = sum(i["precio_min"] for i in conj)
                pmax = sum(i["precio_max"] for i in conj)
                clave = frozenset(i["id"] for i in conj)
                if pmin > presupuesto_max or clave in vistos:
                    continue
                vistos.add(clave)
                media = sum(i["puntuacion"] for i in conj) / k
                combos.append({"regla": regla.get("nombre", " + ".join(regla["grupos"])),
                               "items": [i["id"] for i in conj], "nombres": [i["nombre"] for i in conj],
                               "precio_estimado": [pmin, pmax], "cabe_en_maximo": pmax <= presupuesto_max,
                               "puntuacion": round(media + (3 if pmax <= presupuesto_max else -5), 1)})
    combos.sort(key=lambda c: -c["puntuacion"])
    return combos


def proponer(prefs: list[dict], catalogo: list[dict], presupuesto_grupo: float, presupuesto_max: float,
             prioritarias: set[str], reglas: list[dict] | None = None) -> dict:
    ideas = [puntuar(i, prefs, presupuesto_grupo, presupuesto_max, prioritarias) for i in catalogo]
    ideas.sort(key=lambda x: -x["puntuacion"])
    return {"ideas": ideas, "combinaciones": combinaciones(ideas, presupuesto_max, reglas), "pesos": PESOS, "clases": CLASES}
