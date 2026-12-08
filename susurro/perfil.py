"""Perfiles de análisis: qué buscar, qué priorizar y cómo presentarlo, definidos en TOML."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import gazetteer


@dataclass
class Perfil:
    nombre: str
    carpeta: Path
    descripcion: str = ""
    catalogo: Path | None = None
    prioridades: set[str] = field(default_factory=set)
    combinaciones: list[dict] = field(default_factory=list)
    secciones: list[dict] = field(default_factory=list)
    lexico_extra: dict[str, list[tuple[str, str]]] = field(default_factory=dict)

    def lexico(self, base: dict[str, list[tuple[str, str]]]) -> dict[str, list[tuple[str, str]]]:
        """Léxico base + reglas del perfil (las del perfil van primero)."""
        out = {k: list(v) for k, v in base.items()}
        for cat, reglas in self.lexico_extra.items():
            out[cat] = [*reglas, *out.get(cat, [])]
        return out


def cargar(carpeta: str | Path) -> Perfil:
    carpeta = Path(carpeta)
    with open(carpeta / "perfil.toml", "rb") as fh:
        raw = tomllib.load(fh)
    meta = raw.get("perfil", {})
    cat = meta.get("catalogo")
    lex = {c: [tuple(r) for r in d.get("reglas", [])] for c, d in raw.get("lexico", {}).items()}
    for nombre, d in raw.get("entidades", {}).items():
        gazetteer.registrar(nombre, d["categoria"], d.get("alias", []))
    return Perfil(
        nombre=meta.get("nombre", carpeta.name), carpeta=carpeta, descripcion=meta.get("descripcion", ""),
        catalogo=(carpeta / cat) if cat else None,
        prioridades=set(raw.get("prioridades", {}).get("claves", [])),
        combinaciones=raw.get("combinacion", []), secciones=raw.get("seccion", []), lexico_extra=lex,
    )
