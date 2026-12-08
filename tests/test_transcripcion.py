"""Pruebas del transcriptor con un modelo simulado (no descarga Whisper)."""
import json
from types import SimpleNamespace

import pytest

from susurro import pipeline
from susurro.audio import decodificar
from susurro.transcriber import Ajustes, Transcriptor, evaluar_calidad


class ModeloFalso:
    def __init__(self, idioma="es", prob=0.95, falla=False):
        self.llamadas = []
        self.idioma, self.prob, self.falla = idioma, prob, falla

    def transcribe(self, audio, language=None, **kw):
        self.llamadas.append(language)
        if self.falla:
            raise RuntimeError("fallo simulado")
        w = SimpleNamespace(word=" Lana", start=0.1, end=0.5, probability=0.3)
        seg = SimpleNamespace(start=0.0, end=1.0, text=" me encanta lana del rei", avg_logprob=-0.2,
                              no_speech_prob=0.01, compression_ratio=1.1, words=[w])
        info = SimpleNamespace(language=language or self.idioma, language_probability=self.prob,
                               all_language_probs=[(self.idioma, self.prob)])
        return iter([seg]), info


def _tr(cfg, modelo):
    t = Transcriptor(Ajustes(modelo="falso", dispositivo="cpu", compute_type="int8"),
                     cfg.cache_dir, cfg.transcripts_dir, cfg.sec("calidad"))
    t._modelo = modelo
    return t


def test_decodificar_wav_disfrazado(cfg):
    a = decodificar(cfg.export_dir / "00000001-AUDIO-2026-07-26-15-50-00.opus")
    assert a.dtype.name == "float32" and abs(len(a) / 16000 - 1.0) < 0.05


def test_cache_evita_retranscribir(cfg):
    m = ModeloFalso()
    t = _tr(cfg, m)
    p = cfg.export_dir / "00000001-AUDIO-2026-07-26-15-50-00.opus"
    r1 = t.transcribir(p)
    r2 = t.transcribir(p)
    assert len(m.llamadas) == 1 and r2["desde_cache"] and not r1["desde_cache"]
    assert r1["segmentos"][0]["ini"] == 0.0 and r1["segmentos"][0]["fin"] == 1.0


def test_idioma_inesperado_se_fuerza(cfg):
    m = ModeloFalso(idioma="pt", prob=0.4)
    r = _tr(cfg, m).transcribir(cfg.export_dir / "00000001-AUDIO-2026-07-26-15-50-00.opus")
    assert m.llamadas == [None, "es"] and r["idioma_forzado"]


def test_marca_dudosos_y_errores_de_nombre(cfg):
    r = _tr(cfg, ModeloFalso()).transcribir(cfg.export_dir / "00000001-AUDIO-2026-07-26-15-50-00.opus")
    s = r["segmentos"][0]
    assert r["revision_manual"] and "posible_error_en_nombre" in s["motivos"]
    assert s["posibles_errores_nombre"][0]["sugerencia"] == "Lana del Rey"


def test_evaluar_calidad_umbrales():
    segs = [{"texto": "hola", "avg_logprob": -1.5, "no_speech_prob": 0.9, "compression_ratio": 3.0, "palabras": []}]
    motivos = evaluar_calidad(segs, {})
    assert {"baja_confianza", "posible_ruido_o_silencio", "posible_repeticion_alucinada"} <= set(motivos)


def _parchear(monkeypatch, cfg, modelo):
    def crear(c):
        return _tr(c, modelo), {"modelo": "falso", "dispositivo": "cpu", "compute_type": "int8", "hardware": {}}
    monkeypatch.setattr(pipeline, "crear_transcriptor", crear)


def test_pipeline_reanuda_y_registra(monkeypatch, cfg):
    m = ModeloFalso()
    _parchear(monkeypatch, cfg, m)
    est = pipeline.procesar_audios(cfg, limite=1)
    estados = [v["estado"] for v in est["archivos"].values()]
    assert estados.count("transcrito") == 1
    # Segunda ejecución: continúa con el pendiente y reutiliza la caché del primero
    est = pipeline.procesar_audios(cfg)
    assert [v["estado"] for v in est["archivos"].values()].count("transcrito") == 2
    assert len(m.llamadas) == 2
    txt = next(cfg.transcripts_dir.glob("00000001*.txt")).read_text(encoding="utf-8")
    assert "emisor: Ana" in txt and "[00:00.00 → 00:01.00]" in txt


def test_pipeline_fallos_al_log(monkeypatch, cfg):
    _parchear(monkeypatch, cfg, ModeloFalso(falla=True))
    est = pipeline.procesar_audios(cfg)
    assert all(v["estado"] == "fallido" for v in est["archivos"].values())
    lineas = (cfg.logs_dir / "fallidos.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 2 and "fallo simulado" in json.loads(lineas[0])["error"]


def test_permiso_y_emisores_autorizados(monkeypatch, cfg):
    _parchear(monkeypatch, cfg, ModeloFalso())
    cfg.raw["privacidad"]["permiso_audios"] = False
    with pytest.raises(pipeline.PermisoDenegado):
        pipeline.procesar_audios(cfg)
    cfg.raw["privacidad"]["permiso_audios"] = True
    cfg.raw["privacidad"]["emisores_autorizados"] = ["Ana"]
    est = pipeline.procesar_audios(cfg)
    otro = next(v for v in est["archivos"].values() if v["emisor"] == "Beto")
    assert otro["estado"] == "omitido" and otro["motivo"] == "emisor no autorizado"


def test_clave_de_cache_compatible_y_sensible():
    """ADR-0004: los ajustes nuevos con su valor por defecto no invalidan cachés antiguas; cambiarlos sí."""
    import hashlib
    import json

    from susurro.transcriber import Ajustes
    a = Ajustes(modelo="large-v3", dispositivo="cpu", compute_type="int8", prompt_inicial="hola")
    formato_v1 = [a.modelo, a.compute_type, a.beam_size, a.vad, a.prompt_inicial, list(a.idiomas_permitidos),
                  a.idioma_por_defecto, a.umbral_prob_idioma]
    assert a.clave() == hashlib.sha1(json.dumps(formato_v1).encode()).hexdigest()[:10]
    distintas = {a.clave()} | {Ajustes(**{**a.__dict__, k: v}).clave() for k, v in
                               [("modelo", "large-v3-turbo"), ("modo_idioma", "fijo"), ("modelo_refinado", "large-v3"),
                                ("lote", 8), ("beam_size", 1)]}
    assert len(distintas) == 6
    assert Ajustes(**{**a.__dict__, "dispositivo": "cuda"}).clave() == a.clave()   # no cambia el resultado
