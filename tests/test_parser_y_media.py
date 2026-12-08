from susurro.chat_parser import contexto, parse_chat, tipo_por_nombre
from susurro.media import audios, inventario


def test_parse_basico(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    assert ms[0].fecha.day == 26 and ms[-1].fecha.day == 28           # orden cronológico estable
    assert {m.emisor for m in ms} == {"Ana", "Beto"}             # mapeo de participantes
    multi = next(m for m in ms if "Lana del Rey" in m.texto)
    assert "Olivia Rodrigo" in multi.texto                               # líneas de continuación
    assert next(m for m in ms if "cifrados" in m.texto).tipo == "sistema"


def test_adjuntos_omitidos_editados(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    aud = [m for m in ms if m.tipo == "audio"]
    assert [m.adjunto for m in aud if m.adjunto] == ["00000001-AUDIO-2026-07-26-15-50-00.opus",
                                                    "00000002-AUDIO-2026-07-26-15-53-00.opus"]
    assert sum(m.omitido for m in aud) == 1
    ed = next(m for m in ms if m.texto.startswith("Odio"))
    assert ed.editado and "<Se editó" not in ed.texto
    assert next(m for m in ms if m.tipo == "imagen").omitido


def test_formato_android(tmp_path):
    p = tmp_path / "c.txt"
    p.write_text("26/7/26, 15:47 - Ana: hola\n26/7/26, 15:48 - Beto: PTT-1.opus (archivo adjunto)\n", encoding="utf-8")
    ms = parse_chat(p)
    assert ms[1].adjunto == "PTT-1.opus" and ms[1].tipo == "audio"


def test_tipo_por_nombre():
    assert tipo_por_nombre("00000013-PHOTO-2026.jpg") == "imagen"
    assert tipo_por_nombre("x.m4a") == "audio"
    assert tipo_por_nombre("00000002-STICKER-x.webp") == "sticker"


def test_inventario_vincula_emisor_y_contexto(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    inv = inventario(ms, cfg.export_dir, 2)
    a = audios(inv, ["opus"])
    assert [(x["emisor"], x["existe"]) for x in a] == [("Ana", True), ("Beto", True)]
    ctx = a[0]["contexto"]
    assert ctx["anteriores"][-1]["texto"].startswith("Me encanta Lana")
    assert ctx["posteriores"][0]["emisor"] == "Beto"
    assert inv["omitidos"]["audio"] == {"Ana": 1}


def test_contexto_salta_sistema(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    c = contexto(ms, 1, 3)
    assert all(x["texto"] != "" for x in c["anteriores"])
