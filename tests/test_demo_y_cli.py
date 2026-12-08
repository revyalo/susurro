"""Extremo a extremo: la demo completa por la CLI, sin modelos, y el borrado de datos."""
import json
import shutil
from pathlib import Path

import pytest

from susurro.cli import main

RAIZ = Path(__file__).resolve().parent.parent
CAMPOS = {"id", "categoria", "preferencia", "fecha", "emisor", "fragmento", "tipo_fuente", "archivo",
          "marca_temporal", "contexto", "polaridad", "atribucion", "transcripcion_dudosa", "confianza",
          "aplicacion_regalo"}


@pytest.fixture
def demo(tmp_path):
    shutil.copytree(RAIZ / "ejemplos" / "demo" / "config", tmp_path / "ejemplos" / "demo" / "config")
    shutil.copytree(RAIZ / "ejemplos" / "demo" / "export", tmp_path / "ejemplos" / "demo" / "export")
    shutil.copytree(RAIZ / "perfiles", tmp_path / "perfiles")
    chat = tmp_path / "ejemplos" / "demo" / "export" / "_chat.txt"
    with chat.open("a", encoding="utf-8") as f:   # datos personales que NO deben llegar a los informes
        f.write("\n[15/11/26, 10:00:00] Ana 🌙: Me encantan los vinilos, escríbeme al 612 345 678 o a ana@example.com")
    return tmp_path / "ejemplos" / "demo"


def test_demo_completa(demo, capsys):
    main(["--config", str(demo / "config" / "config.toml"), "analizar"])
    sal = demo / "salida"
    assert {p.name for p in sal.iterdir()} >= {"evidencias.json", "preferencias.json", "informe_gustos.md",
                                               "propuestas_regalos.md", "informe_procesamiento.md"}
    evs = json.loads((sal / "evidencias.json").read_text(encoding="utf-8"))["evidencias"]
    assert evs and all(CAMPOS <= e.keys() for e in evs)
    prefs = {p["preferencia"]: p for p in json.loads((sal / "preferencias.json").read_text(encoding="utf-8"))["preferencias"]}
    assert prefs["Lana del Rey"]["clasificacion"] in {"Confirmado explícitamente", "Respaldado por varias menciones"}
    assert prefs["morado/lila"]["clasificacion"] == "Preferencia negativa"
    # El perfume es de la madre de Leo: no debe atribuirse a Ana
    assert all(e["atribucion"] == "terceros" for e in evs if e["preferencia"] == "perfumes")
    # Ningún informe contiene la dirección, el teléfono ni el correo
    todo = "".join(p.read_text(encoding="utf-8") for p in sal.iterdir())
    for dato in ("Inventada 12", "612 345 678", "ana@example.com"):
        assert dato not in todo
    assert "Lana" in (sal / "propuestas_regalos.md").read_text(encoding="utf-8")


def test_purgar_borra_lo_procesado(demo):
    cfg = str(demo / "config" / "config.toml")
    main(["--config", cfg, "analizar"])
    assert (demo / "salida").exists() and (demo / "datos").exists()
    main(["--config", cfg, "purgar", "--si"])
    assert not (demo / "salida").exists()
    assert not [f for f in (demo / "datos").rglob("*") if f.is_file()]
    assert (demo / "export" / "_chat.txt").exists()      # el export solo se borra con --incluir-export


def test_cli_evaluar_y_ayuda(tmp_path, capsys):
    main(["evaluar", "--conjunto", "prueba", "--salida", str(tmp_path / "ev.md")])
    assert "Detección" in (tmp_path / "ev.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    assert "evaluar" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["--version"])
    from susurro import __version__
    assert capsys.readouterr().out.strip() == f"susurro {__version__}"
