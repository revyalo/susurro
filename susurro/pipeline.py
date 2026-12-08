"""Orquestación de las fases: carga, audios, multimedia, análisis e informes."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from . import hardware
from .chat_parser import parse_chat
from .config import Config
from .media import audios, inventario
from .transcriber import Ajustes, Transcriptor, registrar_fallo

log = logging.getLogger(__name__)


class PermisoDenegado(RuntimeError):
    pass


def cargar(cfg: Config):
    mensajes = parse_chat(cfg.chat_path, cfg.participantes)
    inv = inventario(mensajes, cfg.export_dir, cfg.sec("analisis").get("contexto_mensajes", 3))
    return mensajes, inv


def comprobar_permiso(cfg: Config, forzar: bool = False) -> None:
    priv = cfg.sec("privacidad")
    if not (priv.get("permiso_audios") or forzar):
        raise PermisoDenegado(
            "No consta permiso para procesar grabaciones. Activa [privacidad].permiso_audios en la "
            "configuración (o usa --tengo-permiso) solo si tienes autorización.")


def crear_transcriptor(cfg: Config, **sobrescribir) -> tuple[Transcriptor, dict]:
    t = {**cfg.sec("transcripcion"), **{k: v for k, v in sobrescribir.items() if v is not None}}
    hw = hardware.info()
    sel = hardware.elegir_modelo(hw, t.get("modelo", "auto"), t.get("dispositivo", "auto"), t.get("compute_type", "auto"))
    aj = Ajustes(
        modelo=sel["modelo"], dispositivo=sel["dispositivo"], compute_type=sel["compute_type"],
        beam_size=t.get("beam_size", 5), vad=t.get("vad", True), prompt_inicial=t.get("prompt_inicial"),
        idiomas_permitidos=tuple(t.get("idiomas_permitidos", ["es", "en"])),
        idioma_por_defecto=t.get("idioma_por_defecto", "es"),
        umbral_prob_idioma=t.get("umbral_prob_idioma", 0.6),
        modo_idioma=t.get("modo_idioma", "auto"),
        modelo_refinado=t.get("modelo_refinado") or None,
        lote=int(t.get("lote", 1)),
        respaldo_logprob=t.get("respaldo_logprob", -1.0),
    )
    sel["modelo_refinado"] = aj.modelo_refinado
    sel["modo_idioma"] = aj.modo_idioma
    return Transcriptor(aj, cfg.cache_dir, cfg.transcripts_dir, cfg.sec("calidad")), {"hardware": hw, **sel}


def _estado_path(cfg: Config) -> Path:
    return cfg.cache_dir / "estado_audios.json"


def leer_estado(cfg: Config) -> dict:
    p = _estado_path(cfg)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _guardar_estado(cfg: Config, estado: dict) -> None:
    p = _estado_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def procesar_audios(cfg: Config, limite: int | None = None, archivos: list[str] | None = None,
                    forzar_permiso: bool = False) -> dict:
    """Transcribe audios autorizados. Reanudable: lo ya cacheado no se repite."""
    comprobar_permiso(cfg, forzar_permiso)
    _, inv = cargar(cfg)
    lista = audios(inv, cfg.sec("transcripcion").get("formatos", ["opus", "ogg", "m4a", "mp3", "wav"]))
    autorizados = set(cfg.sec("privacidad").get("emisores_autorizados", []))
    objetivo = cfg.objetivo
    # Prioridad: audios de la persona objetivo primero, luego cronológico
    lista.sort(key=lambda it: (it["emisor"] != objetivo, it["fecha"] or ""))
    if archivos:
        lista = [it for it in lista if it["archivo"] in set(archivos)]

    tr, sel = crear_transcriptor(cfg)
    estado = leer_estado(cfg)
    estado.setdefault("archivos", {})
    estado["modelo"] = sel
    hechos = 0
    for it in lista:
        nombre = it["archivo"]
        reg = {"emisor": it["emisor"], "fecha": it["fecha"], "msg_idx": it["msg_idx"]}
        if not it["existe"]:
            estado["archivos"][nombre] = {**reg, "estado": "omitido", "motivo": "archivo no presente en el export"}
            continue
        if autorizados and it["emisor"] not in autorizados:
            estado["archivos"][nombre] = {**reg, "estado": "omitido", "motivo": "emisor no autorizado"}
            continue
        if limite is not None and hechos >= limite:
            break
        try:
            res = tr.transcribir(Path(it["ruta"]), meta={"emisor": it["emisor"], "fecha": it["fecha"],
                                                         "msg_idx": it["msg_idx"], "pie": it["pie"],
                                                         "contexto": it["contexto"]})
            tr.guardar_transcripcion(res)
            estado["archivos"][nombre] = {**reg, "estado": "transcrito", "cache": res["desde_cache"],
                                          "duracion_s": res["duracion_s"], "segundos_proceso": res["segundos_proceso"],
                                          "idioma": res["idioma_final"], "revision_manual": res["revision_manual"],
                                          "motivos": res["motivos_revision"]}
            log.info("%s [%s] %.1fs audio, %.1fs proceso%s%s", nombre, it["emisor"], res["duracion_s"],
                     res["segundos_proceso"], " (caché)" if res["desde_cache"] else "",
                     " ⚠ revisar" if res["revision_manual"] else "")
            if not res["desde_cache"]:
                hechos += 1
        except KeyboardInterrupt:
            log.warning("Interrumpido: el progreso queda guardado; vuelve a ejecutar para continuar.")
            _guardar_estado(cfg, estado)
            raise
        except Exception as e:  # noqa: BLE001
            hechos += 1  # los fallos también cuentan para --limite
            log.error("Fallo en %s: %r", nombre, e)
            registrar_fallo(cfg.logs_dir, nombre, e)
            estado["archivos"][nombre] = {**reg, "estado": "fallido", "error": repr(e)}
        _guardar_estado(cfg, estado)
    estado["actualizado"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _guardar_estado(cfg, estado)
    return estado


def cargar_transcripciones(cfg: Config) -> dict[str, dict]:
    out = {}
    if cfg.transcripts_dir.exists():
        for p in sorted(cfg.transcripts_dir.glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            out[d["archivo"]] = d
    return out
