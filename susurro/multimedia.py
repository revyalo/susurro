"""Imágenes y vídeos: OCR y detección de caras locales (Apple Vision), audio de vídeos con Faster-Whisper.

Política de privacidad aplicada:
  * Los stickers no se procesan (salvo configuración explícita).
  * Una imagen solo se considera "pertinente" si su texto (OCR) o el pie del mensaje contiene indicios
    de gustos/productos (música, tiendas, precios, accesorios...). Las demás se excluyen.
  * Las imágenes con caras y sin indicios se excluyen como "personal" (selfies, fotos privadas).
  * De las pertinentes solo se usa el texto extraído; nunca se describe a las personas.
"""
from __future__ import annotations

import json
import logging
import re
import tempfile
from pathlib import Path
from typing import Any

from . import gazetteer
from .config import Config
from .pipeline import cargar, comprobar_permiso, crear_transcriptor
from .transcriber import registrar_fallo

log = logging.getLogger(__name__)

INDICIOS = re.compile(
    r"spotify|wrapped|playlist|lista de reproducci|álbum|album|canci[oó]n|artista|oyentes|reproducciones|"
    r"minutos escuchad|top (?:canciones|artistas)|vinilo|vinyl|\bcd\b|tour|concierto|entradas?|ticket|"
    r"€|eur\b|precio|talla|añadir a la (?:cesta|bolsa)|carrito|cesta|comprar|pedido|env[ií]o|oferta|rebajas|"
    r"pulsera|bracelet|collar|necklace|anillo|ring\b|pendientes?|earrings?|perfume|colonia|eau de|"
    r"libro|novela|cap[ií]tulo|saga|anime|manga|serie|temporada|pel[ií]cula|netflix|hbo|disney|prime video|"
    r"merch|camiseta|sudadera|hoodie|bolso|tote|p[oó]ster|poster|taza",
    re.I,
)


def _vision_disponible() -> bool:
    try:
        import Vision  # noqa: F401
        return True
    except Exception:
        return False


def analizar_imagen(path: Path) -> dict:
    """OCR (es/en) + número de caras, todo local con Apple Vision."""
    import Vision
    from Foundation import NSURL

    url = NSURL.fileURLWithPath_(str(path))
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    texto = Vision.VNRecognizeTextRequest.alloc().init()
    texto.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    texto.setRecognitionLanguages_(["es-ES", "en-US"])
    texto.setUsesLanguageCorrection_(True)
    caras = Vision.VNDetectFaceRectanglesRequest.alloc().init()
    ok, err = handler.performRequests_error_([texto, caras], None)
    if not ok:
        raise RuntimeError(f"Vision falló: {err}")
    lineas = []
    for obs in texto.results() or []:
        cand = obs.topCandidates_(1)
        if cand:
            lineas.append({"texto": str(cand[0].string()), "conf": round(float(cand[0].confidence()), 2)})
    return {"ocr": lineas, "caras": len(caras.results() or [])}


def fotogramas(path: Path, cada_s: float = 2.0, max_n: int = 12) -> list[Path]:
    import av
    out: list[Path] = []
    tmpdir = Path(tempfile.mkdtemp(prefix="frames_"))
    with av.open(str(path)) as cont:
        if not cont.streams.video:
            return []
        st = cont.streams.video[0]
        siguiente = 0.0
        for frame in cont.decode(st):
            t = float(frame.pts * st.time_base) if frame.pts is not None else siguiente
            if t >= siguiente:
                p = tmpdir / f"f{len(out):03d}.jpg"
                frame.to_image().save(p, quality=85)
                out.append(p)
                siguiente = t + cada_s
                if len(out) >= max_n:
                    break
    return out


def indicios(texto: str) -> dict:
    ents = sorted({c for c, *_ in gazetteer.buscar_exactas(texto)})
    pals = sorted({m.group(0).lower() for m in INDICIOS.finditer(texto)})
    return {"entidades": ents, "palabras": pals}


def _decidir(ind: dict, caras: int, tipo: str) -> tuple[str, str]:
    hay = bool(ind["entidades"] or ind["palabras"])
    if hay:
        nota = " (contiene personas: solo se usa el texto)" if caras else ""
        return "pertinente", "texto/pie con indicios de gustos o productos" + nota
    if caras:
        return "excluida_personal", f"{caras} cara(s) detectada(s) y sin indicios de gustos"
    return "excluida_sin_indicios", f"{tipo} sin texto ni pie relacionados con gustos"


def procesar_multimedia(cfg: Config, forzar_permiso: bool = False, solo_imagenes: bool = False) -> dict:
    mensajes, inv = cargar(cfg)
    salida_dir = cfg.data_dir / "multimedia"
    salida_dir.mkdir(parents=True, exist_ok=True)
    cache_p = salida_dir / "resultados.json"
    cache = {}
    if cache_p.exists():
        cache = {r["archivo"]: r for r in json.loads(cache_p.read_text(encoding="utf-8"))["items"]}

    vision = _vision_disponible()
    if not vision:
        log.warning("Apple Vision no disponible: se omite el OCR (solo se usará el pie del mensaje).")
    procesar_stickers = cfg.sec("privacidad").get("procesar_stickers", False)
    tr = None
    resultados = []
    for it in inv["items"]:
        if it["tipo"] not in ("imagen", "video", "gif", "sticker") or not it["existe"]:
            continue
        nombre = it["archivo"]
        base = {"archivo": nombre, "tipo": it["tipo"], "emisor": it["emisor"], "fecha": it["fecha"],
                "msg_idx": it["msg_idx"], "pie": it["pie"]}
        if it["tipo"] == "sticker" and not procesar_stickers:
            resultados.append({**base, "decision": "omitida_sticker", "motivo": "los stickers no se analizan"})
            continue
        if solo_imagenes and it["tipo"] != "imagen":
            if nombre in cache:
                resultados.append(cache[nombre])
            continue
        if nombre in cache and cache[nombre].get("decision") not in (None, "fallido"):
            resultados.append(cache[nombre])
            continue
        try:
            path = Path(it["ruta"])
            if it["tipo"] == "imagen":
                an: dict[str, Any] = analizar_imagen(path) if vision else {"ocr": [], "caras": 0}
                texto = " ".join(l["texto"] for l in an["ocr"])
                ind = indicios(f"{it['pie']} {texto}")
                dec, mot = _decidir(ind, an["caras"], "imagen")
                r = {**base, "decision": dec, "motivo": mot, "caras": an["caras"], "indicios": ind,
                     "ocr": an["ocr"] if dec == "pertinente" else [],   # no se guarda OCR de lo excluido
                     "ocr_lineas_total": len(an["ocr"])}
            else:  # vídeo o gif
                frames = fotogramas(path) if vision else []
                ocr_lineas: list[dict] = []
                caras = 0
                for f in frames:
                    an = analizar_imagen(f)
                    caras = max(caras, an["caras"])
                    ocr_lineas += [l for l in an["ocr"] if l["texto"] not in {x["texto"] for x in ocr_lineas}]
                    f.unlink(missing_ok=True)
                transcripcion = None
                from .audio import decodificar, guardar_wav
                try:
                    audio = decodificar(path)
                except ValueError:
                    audio = None
                if audio is not None and len(audio) > 16000 * 0.5:
                    comprobar_permiso(cfg, forzar_permiso)
                    wav = salida_dir / "audio_videos" / (path.stem + ".wav")
                    guardar_wav(audio, wav)  # pista de audio extraída (local, ignorada por Git)
                    if tr is None:
                        tr, _ = crear_transcriptor(cfg)
                    res = tr.transcribir(wav, meta={"emisor": it["emisor"], "fecha": it["fecha"],
                                                    "msg_idx": it["msg_idx"], "origen": nombre})
                    transcripcion = {"texto": res["texto"], "idioma": res["idioma_final"],
                                     "segmentos": [{"ini": s["ini"], "fin": s["fin"], "texto": s["texto"],
                                                    "dudoso": s.get("dudoso", False)} for s in res["segmentos"]],
                                     "revision_manual": res["revision_manual"]}
                texto = " ".join(l["texto"] for l in ocr_lineas) + " " + (transcripcion or {}).get("texto", "")
                ind = indicios(f"{it['pie']} {texto}")
                dec, mot = _decidir(ind, caras, "vídeo")
                r = {**base, "decision": dec, "motivo": mot, "caras": caras, "indicios": ind,
                     "tiene_audio": transcripcion is not None,
                     "ocr": ocr_lineas if dec == "pertinente" else [],
                     "transcripcion": transcripcion if dec == "pertinente" else None}
            resultados.append(r)
            log.info("%s → %s (%s)", nombre, r["decision"], r["motivo"])
        except Exception as e:  # noqa: BLE001
            log.error("Fallo multimedia %s: %r", nombre, e)
            registrar_fallo(cfg.logs_dir, nombre, e)
            resultados.append({**base, "decision": "fallido", "motivo": repr(e)})
    datos = {"vision_disponible": vision, "items": resultados}
    cache_p.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return datos


def cargar_resultados(cfg: Config) -> dict:
    p = cfg.data_dir / "multimedia" / "resultados.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"items": []}
