"""Decodificación de audio con PyAV (independiente de la versión: evita `metadata_errors`, eliminado en PyAV 15)."""
from __future__ import annotations

import wave
from pathlib import Path

import av
import numpy as np


def decodificar(path: str | Path, sr: int = 16000) -> np.ndarray:
    """Devuelve audio mono float32 a `sr` Hz desde cualquier contenedor que soporte FFmpeg/PyAV
    (opus, ogg, m4a, mp3, wav, mp4...). Lanza ValueError si no hay pista de audio."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=sr)
    trozos = []
    with av.open(str(path), mode="r") as cont:
        if not cont.streams.audio:
            raise ValueError("el archivo no tiene pista de audio")
        stream = cont.streams.audio[0]
        for frame in cont.decode(stream):
            for f in resampler.resample(frame):
                trozos.append(f.to_ndarray().reshape(-1))
        for f in resampler.resample(None):  # vaciar
            trozos.append(f.to_ndarray().reshape(-1))
    if not trozos:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(trozos).astype(np.float32) / 32768.0


def guardar_wav(audio: np.ndarray, destino: Path, sr: int = 16000) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
