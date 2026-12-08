"""Fixtures: proyecto temporal con un chat sintético (sin datos reales)."""
from __future__ import annotations

import shutil
import wave
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent

CHAT = (
    "‎[27/7/26, 21:24:21] Ana 🐓: ‎Los mensajes y las llamadas están cifrados de extremo a extremo.\r\n"
    "[26/7/26, 15:47:12] Ana 🐓: Hola!\r\n"
    "[26/7/26, 15:48:00] Beto: ¿Qué música escuchas?\r\n"
    "[26/7/26, 15:49:00] Ana 🐓: Me encanta Lana del Rey, sobre todo Born to Die\r\n"
    "y también escucho a Olivia Rodrigo\r\n"
    "‎[26/7/26, 15:50:00] Ana 🐓: ‎<adjunto: 00000001-AUDIO-2026-07-26-15-50-00.opus>\r\n"
    "[26/7/26, 15:51:00] Beto: Te gusta el color granate?\r\n"
    "[26/7/26, 15:52:00] Ana 🐓: ‎audio omitido\r\n"
    "[26/7/26, 15:53:00] Beto: ‎<adjunto: 00000002-AUDIO-2026-07-26-15-53-00.opus>\r\n"
    "[27/7/26, 10:00:00] Ana 🐓: Odio los perfumes fuertes <Se editó este mensaje.>\r\n"
    "[27/7/26, 10:01:00] Ana 🐓: A mi madre le encanta el perfume de vainilla\r\n"
    "[27/7/26, 10:02:00] Ana 🐓: Vivo en la calle Falsa 123 y mi tel es 612 345 678\r\n"
    "[28/7/26, 10:02:00] Ana 🐓: ‎imagen omitida\r\n"
)


def _wav(path: Path, segundos: float = 1.0, sr: int = 16000, freq: float = 440) -> None:
    t = np.linspace(0, segundos, int(sr * segundos), endpoint=False)
    pcm = (0.3 * np.sin(2 * np.pi * freq * t) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "config").mkdir()
    exp = tmp_path / "data" / "raw" / "export"
    exp.mkdir(parents=True)
    (exp / "_chat.txt").write_text(CHAT, encoding="utf-8")
    # Audios: WAV con extensión .opus (FFmpeg detecta el formato por contenido)
    _wav(exp / "00000001-AUDIO-2026-07-26-15-50-00.opus")
    _wav(exp / "00000002-AUDIO-2026-07-26-15-53-00.opus", freq=660)
    shutil.copytree(RAIZ / "perfiles", tmp_path / "perfiles")
    cfg = (RAIZ / "config" / "config.toml").read_text(encoding="utf-8")
    (tmp_path / "config" / "config.toml").write_text(cfg, encoding="utf-8")
    (tmp_path / "config" / "local.toml").write_text(
        '[participantes]\n"Ana 🐓" = "Ana"\n"Beto" = "Beto"\n[analisis]\nobjetivo = "Ana"\n'
        '[privacidad]\npermiso_audios = true\nemisores_autorizados = ["Ana", "Beto"]\n', encoding="utf-8")
    return tmp_path


@pytest.fixture
def cfg(proyecto: Path):
    from susurro.config import cargar
    return cargar(proyecto / "config" / "config.toml")
