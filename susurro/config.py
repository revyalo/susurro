"""Carga de configuración (TOML) con sobrescritura local opcional."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class Config:
    raw: dict[str, Any]
    raiz: Path = field(default=RAIZ)

    # --- rutas ---
    def ruta(self, clave: str) -> Path:
        p = Path(self.raw["rutas"][clave]).expanduser()
        return p if p.is_absolute() else self.raiz / p

    @property
    def export_dir(self) -> Path:
        return self.ruta("export_dir")

    @property
    def chat_path(self) -> Path:
        return self.export_dir / self.raw["rutas"]["chat_file"]

    @property
    def data_dir(self) -> Path:
        return self.ruta("data_dir")

    @property
    def output_dir(self) -> Path:
        return self.ruta("output_dir")

    @property
    def curacion_path(self) -> Path:
        return self.ruta("curacion")

    @property
    def perfil_dir(self) -> Path:
        p = Path(self.raw["analisis"].get("perfil", "perfiles/regalo")).expanduser()
        return p if p.is_absolute() else self.raiz / p

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def transcripts_dir(self) -> Path:
        return self.data_dir / "transcripciones"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    # --- secciones ---
    @property
    def participantes(self) -> dict[str, str]:
        return dict(self.raw.get("participantes", {}))

    @property
    def objetivo(self) -> str:
        return self.raw["analisis"]["objetivo"]

    def sec(self, nombre: str) -> dict[str, Any]:
        return self.raw.get(nombre, {})


def cargar(path: str | Path | None = None) -> Config:
    path = Path(path) if path else RAIZ / "config" / "config.toml"
    with open(path, "rb") as fh:
        raw = tomllib.load(fh)
    local = path.parent / "local.toml"
    if local.exists():
        with open(local, "rb") as fh:
            raw = _merge(raw, tomllib.load(fh))
    return Config(raw=raw, raiz=path.parent.parent)
