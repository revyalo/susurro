"""Transcripción local con Faster-Whisper, con caché persistente, reanudación y control de calidad."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

from . import gazetteer
from .audio import decodificar

log = logging.getLogger(__name__)


def sha256(path: Path, bloque: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(bloque):
            h.update(chunk)
    return h.hexdigest()


def _escribir_atomico(path: Path, data: dict | str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        if isinstance(data, str):
            fh.write(data)
        else:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def fmt_ts(seg: float) -> str:
    m, s = divmod(seg, 60)
    return f"{int(m):02d}:{s:05.2f}"


MOTIVOS_REFINAR = ("baja_confianza", "muchas_palabras_dudosas", "posible_error_en_nombre", "nombre_propio_poco_seguro")


@dataclass
class Ajustes:
    modelo: str
    dispositivo: str
    compute_type: str
    beam_size: int = 5
    vad: bool = True
    prompt_inicial: str | None = None
    idiomas_permitidos: tuple[str, ...] = ("es", "en")
    idioma_por_defecto: str = "es"
    umbral_prob_idioma: float = 0.6
    # --- rendimiento ---
    modo_idioma: str = "auto"           # auto | fijo | fijo_con_respaldo
    modelo_refinado: str | None = None  # segunda pasada solo en segmentos dudosos (p. ej. large-v3)
    lote: int = 1                       # >1: BatchedInferencePipeline en audios largos
    respaldo_logprob: float = -1.0      # fijo_con_respaldo: si la media cae por debajo, se detecta idioma

    def clave(self) -> str:
        """Identifica la configuración: si cambia, la caché no se reutiliza.
        (Los campos nuevos solo entran en la clave si no tienen su valor por defecto, para no invalidar cachés antiguas.)"""
        base = [self.modelo, self.compute_type, self.beam_size, self.vad, self.prompt_inicial,
                list(self.idiomas_permitidos), self.idioma_por_defecto, self.umbral_prob_idioma]
        extra = {k: v for k, v in (("modo", self.modo_idioma), ("refinado", self.modelo_refinado), ("lote", self.lote))
                 if v not in ("auto", None, 1)}
        if extra:
            base.append(sorted(extra.items()))
        return hashlib.sha1(json.dumps(base).encode()).hexdigest()[:10]


def evaluar_calidad(segmentos: list[dict], umbrales: dict) -> list[str]:
    """Marca segmentos dudosos in-place y devuelve motivos globales."""
    motivos_globales = set()
    for s in segmentos:
        motivos = []
        if s["avg_logprob"] < umbrales.get("logprob_min", -0.8):
            motivos.append("baja_confianza")
        if s["no_speech_prob"] > umbrales.get("no_speech_max", 0.6):
            motivos.append("posible_ruido_o_silencio")
        if s["compression_ratio"] > umbrales.get("compresion_max", 2.4):
            motivos.append("posible_repeticion_alucinada")
        dudosas = [w for w in s.get("palabras", []) if w["prob"] < umbrales.get("prob_palabra_min", 0.4)]
        if dudosas:
            s["palabras_dudosas"] = [f'{w["palabra"].strip()} ({w["prob"]:.2f}) @{fmt_ts(w["ini"])}' for w in dudosas]
            if len(dudosas) >= 3 or len(dudosas) / max(1, len(s.get("palabras", []))) > 0.25:
                motivos.append("muchas_palabras_dudosas")
        sug = gazetteer.sugerencias_fuzzy(s["texto"], umbrales.get("fuzzy_umbral", 0.8))
        if sug:
            s["posibles_errores_nombre"] = sug
            motivos.append("posible_error_en_nombre")
        exactas = [c for c, *_ in gazetteer.buscar_exactas(s["texto"])]
        if exactas:
            s["entidades"] = sorted(set(exactas))
            # Un nombre propio dicho con baja probabilidad merece revisión manual
            low = [w for w in s.get("palabras", []) if w["prob"] < 0.6
                   and gazetteer.normalizar(w["palabra"]) in {gazetteer.normalizar(p) for e in exactas for p in e.split()}]
            if low:
                motivos.append("nombre_propio_poco_seguro")
        s["dudoso"] = bool(motivos)
        s["motivos"] = motivos
        motivos_globales.update(motivos)
    return sorted(motivos_globales)


class Transcriptor:
    def __init__(self, ajustes: Ajustes, cache_dir: Path, transcripts_dir: Path, umbrales: dict):
        self.aj = ajustes
        self.cache_dir = cache_dir / "transcripciones"
        self.transcripts_dir = transcripts_dir
        self.umbrales = umbrales
        self._modelos: dict[str, object] = {}

    # --- modelos (carga diferida; se reutilizan entre archivos) ---
    def _cargar(self, nombre: str):
        if nombre not in self._modelos:
            from faster_whisper import WhisperModel
            t = time.time()
            log.info("Cargando modelo %s (%s, %s)…", nombre, self.aj.dispositivo, self.aj.compute_type)
            self._modelos[nombre] = WhisperModel(nombre, device=self.aj.dispositivo, compute_type=self.aj.compute_type,
                                                 cpu_threads=os.cpu_count() or 4)
            log.info("Modelo %s cargado en %.1fs", nombre, time.time() - t)
        return self._modelos[nombre]

    @property
    def modelo(self):
        return self._cargar(self.aj.modelo)

    @modelo.setter
    def modelo(self, valor):  # usado en pruebas para inyectar un modelo simulado
        self._modelos[self.aj.modelo] = valor

    @property
    def _modelo(self):
        return self._modelos.get(self.aj.modelo)

    @_modelo.setter
    def _modelo(self, valor):
        self._modelos[self.aj.modelo] = valor

    def ruta_cache(self, digest: str) -> Path:
        return self.cache_dir / f"{digest}_{self.aj.clave()}.json"

    def en_cache(self, path: Path) -> dict | None:
        p = self.ruta_cache(sha256(path))
        if p.exists():
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        return None

    def _run(self, audio, idioma: str | None, modelo=None):
        modelo = modelo or self.modelo
        kw = dict(language=idioma, beam_size=self.aj.beam_size, vad_filter=self.aj.vad, word_timestamps=True,
                  condition_on_previous_text=False, initial_prompt=self.aj.prompt_inicial or None)
        if self.aj.lote > 1 and len(audio) > 16000 * 60 and modelo is self.modelo:
            from faster_whisper import BatchedInferencePipeline
            kw.pop("condition_on_previous_text")
            segs, info = BatchedInferencePipeline(model=modelo).transcribe(audio, batch_size=self.aj.lote, **kw)
        else:
            segs, info = modelo.transcribe(audio, **kw)
        return list(segs), info

    @staticmethod
    def _segmentos(segs, offset: float = 0.0) -> list[dict]:
        return [{
            "ini": round(s.start + offset, 2), "fin": round(s.end + offset, 2), "texto": s.text.strip(),
            "avg_logprob": round(s.avg_logprob, 3), "no_speech_prob": round(s.no_speech_prob, 3),
            "compression_ratio": round(s.compression_ratio, 2),
            "palabras": [{"palabra": w.word, "ini": round(w.start + offset, 2), "fin": round(w.end + offset, 2),
                          "prob": round(w.probability, 3)} for w in (s.words or [])],
        } for s in segs]

    def _idioma(self, audio, nombre: str):
        """Devuelve (segmentos_crudos, info, idioma_detectado, prob, candidatos, forzado)."""
        modo, defecto = self.aj.modo_idioma, self.aj.idioma_por_defecto
        if modo in ("fijo", "fijo_con_respaldo"):
            segs, info = self._run(audio, defecto)
            if modo == "fijo" or not segs or (sum(s.avg_logprob for s in segs) / len(segs)) >= self.aj.respaldo_logprob:
                return segs, info, None, None, [], False
            log.info("%s: confianza baja con '%s' fijo → se detecta el idioma", nombre, defecto)
        segs, info = self._run(audio, None)
        idioma, prob = info.language, info.language_probability
        top = sorted((info.all_language_probs or []), key=lambda x: -x[1])[:3]
        if idioma not in self.aj.idiomas_permitidos or prob < self.aj.umbral_prob_idioma:
            log.info("%s: idioma detectado %s (%.2f) -> se repite con '%s'", nombre, idioma, prob, defecto)
            segs, info = self._run(audio, defecto)
            return segs, info, idioma, prob, top, True
        return segs, info, idioma, prob, top, False

    def _refinar(self, audio, segmentos: list[dict], idioma: str) -> int:
        """Re-transcribe con el modelo preciso solo los segmentos dudosos. Devuelve cuántos mejoraron."""
        if not self.aj.modelo_refinado or self.aj.modelo_refinado == self.aj.modelo:
            return 0
        mejorados = 0
        for s in segmentos:
            if not set(s.get("motivos", [])) & set(MOTIVOS_REFINAR):
                continue
            a, b = max(0.0, s["ini"] - 0.3), min(len(audio) / 16000, s["fin"] + 0.3)
            trozo = audio[int(a * 16000):int(b * 16000)]
            nuevos, _ = self._run(trozo, idioma, modelo=self._cargar(self.aj.modelo_refinado))
            if not nuevos:
                continue
            nuevo = self._segmentos(nuevos, offset=a)
            lp = sum(x["avg_logprob"] for x in nuevo) / len(nuevo)
            if lp > s["avg_logprob"]:
                s.update({"texto": " ".join(x["texto"] for x in nuevo).strip(), "avg_logprob": round(lp, 3),
                          "palabras": [w for x in nuevo for w in x["palabras"]],
                          "refinado_con": self.aj.modelo_refinado, "texto_rapido": s["texto"]})
                mejorados += 1
        return mejorados

    def transcribir(self, path: Path, meta: dict | None = None) -> dict:
        """Transcribe (o recupera de caché) un archivo de audio o vídeo."""
        digest = sha256(path)
        cache = self.ruta_cache(digest)
        if cache.exists():
            with open(cache, encoding="utf-8") as fh:
                res = json.load(fh)
            res["desde_cache"] = True
            if meta:
                res["meta"] = meta
            return res

        t0 = time.monotonic()  # no avanza si el equipo entra en reposo
        audio = decodificar(path, 16000)
        duracion = len(audio) / 16000
        segs, info, idioma, prob, top, forzado = self._idioma(audio, path.name)
        idioma_final = info.language if (forzado or idioma is None) else idioma
        segmentos = self._segmentos(segs)
        evaluar_calidad(segmentos, self.umbrales)
        refinados = self._refinar(audio, segmentos, idioma_final)
        motivos = evaluar_calidad(segmentos, self.umbrales)
        if not segmentos:
            motivos = ["sin_voz_detectada"]
        res = {
            "archivo": path.name, "sha256": digest, "duracion_s": round(duracion, 2),
            "modelo": self.aj.modelo, "modelo_refinado": self.aj.modelo_refinado, "segmentos_refinados": refinados,
            "compute_type": self.aj.compute_type, "clave_config": self.aj.clave(), "modo_idioma": self.aj.modo_idioma,
            "idioma_detectado": idioma, "prob_idioma": round(prob, 3) if prob is not None else None,
            "idiomas_candidatos": [[l, round(p, 3)] for l, p in top],
            "idioma_final": idioma_final, "idioma_forzado": forzado,
            "texto": " ".join(s["texto"] for s in segmentos).strip(),
            "segmentos": segmentos,
            "revision_manual": bool(motivos), "motivos_revision": motivos,
            "segundos_proceso": round(time.monotonic() - t0, 1),
            "transcrito_en": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        _escribir_atomico(cache, res)
        res["desde_cache"] = False
        if meta:
            res["meta"] = meta
        return res

    def guardar_transcripcion(self, res: dict) -> None:
        """Copia legible en data/transcripciones (JSON + TXT con marcas de tiempo)."""
        base = self.transcripts_dir / Path(res["archivo"]).stem
        _escribir_atomico(base.with_suffix(".json"), res)
        meta = res.get("meta", {})
        origen = (f"(detectado {res['idioma_detectado']} p={res['prob_idioma']})" if res.get("idioma_detectado")
                  else "(fijado por configuración)")
        refinado = (f" | segmentos refinados con {res.get('modelo_refinado')}: {res.get('segmentos_refinados')}"
                    if res.get("segmentos_refinados") else "")
        lineas = [
            f"# {res['archivo']}",
            f"# emisor: {meta.get('emisor', '?')} | fecha: {meta.get('fecha', '?')} | duración: {res['duracion_s']}s",
            f"# idioma: {res['idioma_final']} {origen}" + (" [forzado]" if res["idioma_forzado"] else "") + refinado,
            f"# revisión manual: {'SÍ — ' + ', '.join(res['motivos_revision']) if res['revision_manual'] else 'no'}",
            "",
        ]
        for s in res["segmentos"]:
            marca = " ⚠" if s.get("dudoso") else ""
            lineas.append(f"[{fmt_ts(s['ini'])} → {fmt_ts(s['fin'])}]{marca} {s['texto']}")
            for e in s.get("posibles_errores_nombre", []):
                lineas.append(f"      ¿'{e['fragmento']}' = {e['sugerencia']}? (similitud {e['similitud']})")
        _escribir_atomico(base.with_suffix(".txt"), "\n".join(lineas) + "\n")


def registrar_fallo(logs_dir: Path, archivo: str, error: BaseException) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    with open(logs_dir / "fallidos.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"archivo": archivo, "error": repr(error),
                             "traza": traceback.format_exc(limit=3),
                             "fecha": time.strftime("%Y-%m-%dT%H:%M:%S")}, ensure_ascii=False) + "\n")
