"""Detección de hardware y elección del modelo Whisper más preciso viable."""
from __future__ import annotations

import os
import platform
import subprocess


def ram_gb() -> float:
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True)
            return int(out.stdout.strip()) / 1024**3
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except Exception:
        return 0.0


def cpu_nombre() -> str:
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
            if out.stdout.strip():
                return out.stdout.strip()
    except Exception:
        pass
    return platform.processor() or platform.machine()


def cuda_disponible() -> int:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count()
    except Exception:
        return 0


def info() -> dict:
    return {
        "sistema": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "cpu": cpu_nombre(),
        "nucleos_logicos": os.cpu_count(),
        "ram_gb": round(ram_gb(), 1),
        "gpus_cuda": cuda_disponible(),
    }


def elegir_modelo(hw: dict, modelo: str = "auto", dispositivo: str = "auto", compute: str = "auto") -> dict:
    """Devuelve modelo, dispositivo y compute_type.

    Criterio: large-v3 es el modelo multilingüe más preciso de Whisper. Con CUDA se usa en
    float16; en CPU con >= 8 GB de RAM cabe en int8 (~3 GB) con calidad prácticamente igual.
    Con menos memoria se baja a medium/small.
    """
    gpu = hw.get("gpus_cuda", 0) > 0
    if dispositivo == "auto":
        dispositivo = "cuda" if gpu else "cpu"
    if modelo == "auto":
        ram = hw.get("ram_gb", 0)
        if dispositivo == "cuda" or ram >= 8:
            modelo = "large-v3"
        elif ram >= 5:
            modelo = "medium"
        else:
            modelo = "small"
    if compute == "auto":
        compute = "float16" if dispositivo == "cuda" else "int8"
    return {"modelo": modelo, "dispositivo": dispositivo, "compute_type": compute}
