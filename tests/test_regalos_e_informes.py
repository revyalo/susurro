import json

from susurro import hardware
from susurro.cli import main
from susurro.gifts import cargar_catalogo, proponer


def _pref(cat, pref, clase, conf=0.8):
    return {"categoria": cat, "preferencia": pref, "clasificacion": clase, "confianza_media": conf,
            "menciones_atribuibles": 2}


def test_elegir_modelo():
    assert hardware.elegir_modelo({"ram_gb": 16, "gpus_cuda": 0}) == {"modelo": "large-v3", "dispositivo": "cpu",
                                                                       "compute_type": "int8"}
    assert hardware.elegir_modelo({"ram_gb": 4, "gpus_cuda": 0})["modelo"] == "small"
    assert hardware.elegir_modelo({"ram_gb": 4, "gpus_cuda": 1})["compute_type"] == "float16"


def test_propuestas_priorizan_y_respetan_presupuesto(cfg):
    cat = cargar_catalogo(cfg.perfil_dir / "catalogo.toml")
    prefs = [_pref("musica_artista", "Lana del Rey", "Confirmado explícitamente"),
             _pref("colores", "granate/burdeos", "Confirmado explícitamente"),
             _pref("posesion", "pulseras", "Preferencia probable")]
    prop = proponer(prefs, cat, 20, 30, set())
    ids = [i["id"] for i in prop["ideas"]]
    assert ids.index("pulsera_letras_lana") < ids.index("vinilo_lana")
    vin = next(i for i in prop["ideas"] if i["id"] == "vinilo_lana")
    assert vin["falta_requisito"]                                  # sin tocadiscos confirmado
    assert all(c["precio_estimado"][0] <= 30 for c in prop["combinaciones"])
    assert next(i for i in prop["ideas"] if i["id"] == "pulsera_cordon_granate")["posible_ya_lo_tiene"]


def test_preferencia_negativa_anula(cfg):
    cat = cargar_catalogo(cfg.perfil_dir / "catalogo.toml")
    prefs = [_pref("musica_artista", "Lana del Rey", "Preferencia negativa")]
    prop = proponer(prefs, cat, 20, 30, set())
    assert next(i for i in prop["ideas"] if i["id"] == "cd_lana")["componentes"]["adecuacion"] == 0.0


def test_cli_analizar_y_purgar(cfg, proyecto):
    conf = str(proyecto / "config" / "config.toml")
    main(["--config", conf, "analizar"])
    out = proyecto / "output"
    for f in ("preferencias.json", "evidencias.json", "informe_gustos.md", "propuestas_regalos.md", "informe_procesamiento.md"):
        assert (out / f).exists(), f
    ev = json.loads((out / "evidencias.json").read_text(encoding="utf-8"))
    campos = {"categoria", "preferencia", "fecha", "emisor", "fragmento", "tipo_fuente", "archivo",
              "marca_temporal", "contexto", "confianza", "aplicacion_regalo"}
    assert campos <= set(ev["evidencias"][0])
    assert "Lana del Rey" in (out / "informe_gustos.md").read_text(encoding="utf-8")
    main(["--config", conf, "purgar", "--si"])
    assert not out.exists() and not (proyecto / "data" / "logs").exists()
    assert (proyecto / "data" / "raw" / "export" / "_chat.txt").exists()   # el export se conserva


def test_combinaciones_por_reglas_sin_redundancias():
    from susurro.gifts import combinaciones
    ideas = [
        {"id": "a", "nombre": "A", "grupo": "musica", "precio_min": 10, "precio_max": 15, "puntuacion": 80},
        {"id": "b", "nombre": "B", "grupo": "pulsera", "precio_min": 5, "precio_max": 10, "puntuacion": 70},
        {"id": "ab", "nombre": "AB", "grupo": "musica+pulsera", "precio_min": 8, "precio_max": 12, "puntuacion": 90},
        {"id": "caro", "nombre": "C", "grupo": "musica", "precio_min": 40, "precio_max": 50, "puntuacion": 99},
    ]
    combos = combinaciones(ideas, 30, [{"nombre": "r", "grupos": ["musica", "pulsera"]}])
    sets = [set(c["items"]) for c in combos]
    assert {"ab"} in sets and {"a", "b"} in sets
    assert not any({"ab", "a"} <= s or {"ab", "b"} <= s for s in sets)   # sin ideas sobrantes
    assert not any("caro" in s for s in sets)                            # fuera de presupuesto


def test_perfil_amplia_lexico_y_entidades(tmp_path):
    from susurro import gazetteer
    from susurro.extractor import LEXICO, Fragmento, detectar
    from susurro.perfil import cargar
    (tmp_path / "perfil.toml").write_text(
        '[perfil]\nnombre = "x"\n[lexico.joyeria]\nreglas = [["gargantillas?", "gargantillas"]]\n'
        '[entidades."Grupo Inventado"]\ncategoria = "musica_artista"\nalias = ["grupo inventado"]\n', encoding="utf-8")
    p = cargar(tmp_path)
    f = Fragmento(texto="Me encantan las gargantillas y Grupo Inventado", fecha="2026-01-01T00:00", emisor="Ana",
                  tipo_fuente="texto", msg_idx=0)
    prefs = {e.preferencia for e in detectar(f, "Ana", {}, p.lexico(LEXICO))}
    assert {"gargantillas", "Grupo Inventado"} <= prefs
    gazetteer.ENTIDADES.pop("Grupo Inventado")
