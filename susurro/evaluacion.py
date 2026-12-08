"""Evaluación del extractor con un conjunto de frases etiquetadas a mano.

Mide tres cosas, por separado, para saber dónde falla:
- **Detección**: ¿encuentra la preferencia esperada? (exhaustividad / recall)
- **Falsos positivos**: en frases trampa («leo tu mensaje», «jersey de lana»), ¿se abstiene?
- **Polaridad y atribución**: de lo detectado, ¿acierta si gusta/rechaza/quiere/tiene y a quién se refiere?
"""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .extractor import Fragmento, detectar

RUTA_POR_DEFECTO = Path(__file__).resolve().parent.parent / "evaluacion" / "frases_etiquetadas.tsv"
OBJETIVO, OTRO = "Ana", "Beto"


@dataclass
class Caso:
    emisor: str
    preferencia: str
    polaridad: str
    atribucion: str
    tipo: str
    texto: str

    @property
    def trampa(self) -> bool:
        return self.preferencia.startswith("!")


@dataclass
class Resultado:
    caso: Caso
    detectado: bool
    polaridad: str | None = None
    atribucion: str | None = None

    @property
    def acierto(self) -> bool:
        if self.caso.trampa:
            return not self.detectado
        return self.detectado and self.polaridad == self.caso.polaridad and self.atribucion == self.caso.atribucion


def cargar(ruta: Path = RUTA_POR_DEFECTO) -> list[Caso]:
    lineas = [ln for ln in Path(ruta).read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    filas = csv.DictReader(lineas, delimiter="\t")
    return [Caso(**{k: v.strip() for k, v in f.items()}) for f in filas]


def evaluar_caso(c: Caso, lexico: dict | None = None) -> Resultado:
    emisor = OBJETIVO if c.emisor == "O" else OTRO
    evs = detectar(Fragmento(texto=c.texto, fecha="2026-01-01T12:00:00", emisor=emisor, tipo_fuente="texto",
                             msg_idx=0), OBJETIVO, {}, lexico)
    buscada = c.preferencia.lstrip("!")
    # Las derivadas (deseo_compra, posesion…) repiten la preferencia: se evalúa la evidencia original
    e = next((x for x in evs if x.preferencia == buscada
              and x.categoria not in ("deseo_compra", "posesion", "regalo_recibido")), None)
    if e is None:
        return Resultado(c, False)
    return Resultado(c, True, e.polaridad, e.atribucion)


def _f1(resultados: list[Resultado], campo: str) -> dict[str, dict]:
    """Precisión, exhaustividad y F1 por clase, solo sobre lo detectado."""
    pares = [(getattr(r.caso, campo), getattr(r, campo)) for r in resultados if r.detectado and not r.caso.trampa]
    clases = sorted({esperado for esperado, _ in pares})
    out = {}
    for k in clases:
        vp = sum(1 for e, p in pares if e == k and p == k)
        fp = sum(1 for e, p in pares if e != k and p == k)
        fn = sum(1 for e, p in pares if e == k and p != k)
        prec = vp / (vp + fp) if vp + fp else 0.0
        rec = vp / (vp + fn) if vp + fn else 0.0
        out[k] = {"n": vp + fn, "precision": prec, "recall": rec,
                  "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0}
    return out


def metricas(resultados: list[Resultado]) -> dict:
    pos = [r for r in resultados if not r.caso.trampa]
    trampas = [r for r in resultados if r.caso.trampa]
    det = [r for r in pos if r.detectado]
    por_tipo = {}
    for t in sorted({r.caso.tipo for r in resultados}):
        sub = [r for r in resultados if r.caso.tipo == t]
        por_tipo[t] = {"n": len(sub), "aciertos": sum(r.acierto for r in sub)}
    f1_pol = _f1(resultados, "polaridad")
    return {
        "casos": len(resultados),
        "deteccion": len(det) / len(pos) if pos else 0.0,
        "falsos_positivos": sum(r.detectado for r in trampas) / len(trampas) if trampas else 0.0,
        "polaridad": sum(r.polaridad == r.caso.polaridad for r in det) / len(det) if det else 0.0,
        "atribucion": sum(r.atribucion == r.caso.atribucion for r in det) / len(det) if det else 0.0,
        "polaridad_macro_f1": sum(v["f1"] for v in f1_pol.values()) / len(f1_pol) if f1_pol else 0.0,
        "exacto": sum(r.acierto for r in resultados) / len(resultados) if resultados else 0.0,
        "por_tipo": por_tipo,
        "polaridad_por_clase": f1_pol,
        "confusion_polaridad": Counter((r.caso.polaridad, r.polaridad) for r in det if r.polaridad != r.caso.polaridad),
    }


def ejecutar(ruta: Path = RUTA_POR_DEFECTO, lexico: dict | None = None) -> tuple[list[Resultado], dict]:
    resultados = [evaluar_caso(c, lexico) for c in cargar(ruta)]
    return resultados, metricas(resultados)


def _pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def informe(resultados: list[Resultado], m: dict) -> str:
    L = ["# Evaluación del extractor", "",
         f"{m['casos']} frases etiquetadas a mano (`evaluacion/frases_etiquetadas.tsv`).", "",
         "| Métrica | Valor |", "|---|---|",
         f"| Detección de la preferencia (recall) | {_pct(m['deteccion'])} |",
         f"| Falsos positivos en frases trampa ↓ | {_pct(m['falsos_positivos'])} |",
         f"| Polaridad correcta (de lo detectado) | {_pct(m['polaridad'])} |",
         f"| Polaridad, F1 macro | {m['polaridad_macro_f1']:.2f} |",
         f"| Atribución correcta (de lo detectado) | {_pct(m['atribucion'])} |",
         f"| Frase completamente correcta | {_pct(m['exacto'])} |", ""]
    for t, v in m["por_tipo"].items():
        L.append(f"- Frases «{t}»: {v['aciertos']}/{v['n']} completamente correctas.")
    L += ["", "## Polaridad por clase", "", "| Clase | n | Precisión | Exhaustividad | F1 |", "|---|---|---|---|---|"]
    for k, v in m["polaridad_por_clase"].items():
        L.append(f"| {k} | {v['n']} | {v['precision']:.2f} | {v['recall']:.2f} | {v['f1']:.2f} |")
    fallos = [r for r in resultados if not r.acierto]
    if fallos:
        L += ["", "## Fallos", "", "| Frase | Esperado | Obtenido |", "|---|---|---|"]
        for r in fallos:
            c = r.caso
            esperado = "no detectar" if c.trampa else f"{c.polaridad} · {c.atribucion}"
            obtenido = ("no detectado" if not r.detectado else
                        "detectado" if c.trampa else f"{r.polaridad} · {r.atribucion}")
            L.append(f"| {c.texto} | {esperado} | {obtenido} |")
    return "\n".join(L) + "\n"
