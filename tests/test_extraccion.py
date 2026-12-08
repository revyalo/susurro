from susurro import gazetteer
from susurro.aggregate import CLASES, agregar, aplicar_curacion, clasificar
from susurro.chat_parser import parse_chat
from susurro.extractor import Fragmento, detectar, extraer, redactar


def _ev(texto, emisor="Ana", fuente="texto", dudoso=False):
    return detectar(Fragmento(texto=texto, fecha="2026-07-26T10:00:00", emisor=emisor, tipo_fuente=fuente,
                              msg_idx=0, dudoso=dudoso), "Ana", {})


def test_gazetteer_exacto_y_ambiguos():
    assert [c for c, *_ in gazetteer.buscar_exactas("me encanta lana del rey")] == ["Lana del Rey"]
    # "lana" sola es ambigua (lana de tejer): no se acepta sin contexto musical
    evs = _ev("Me he comprado un jersey de lana")
    assert not any(e.preferencia == "Lana del Rey" for e in evs)


def test_fuzzy_detecta_errores_de_nombre():
    sug = gazetteer.sugerencias_fuzzy("escuché lana del rei y olivia rodriges")
    canon = {s["sugerencia"] for s in sug}
    assert {"Lana del Rey", "Olivia Rodrigo"} <= canon


def test_polaridad_y_atribucion():
    e = next(x for x in _ev("Me encantan las pulseras granates") if x.preferencia == "pulseras")
    assert (e.polaridad, e.atribucion) == ("positiva", "propia") and e.confianza >= 0.8
    e = next(x for x in _ev("¿Te gusta Lana del Rey?", emisor="Beto") if x.preferencia == "Lana del Rey")
    assert e.atribucion == "sobre_objetivo"
    e = next(x for x in _ev("A mi madre le encanta el perfume") if x.preferencia == "perfumes")
    assert e.atribucion == "terceros"
    e = next(x for x in _ev("No me gusta nada el dorado") if x.categoria == "colores")
    assert e.polaridad == "negativa"
    e = next(x for x in _ev("Me encanta Lana del Rey", emisor="Beto") if x.preferencia == "Lana del Rey")
    assert e.atribucion == "del_emisor_no_objetivo"


def test_derivadas_deseo_y_posesion():
    cats = {e.categoria for e in _ev("Me quiero comprar un vinilo")}
    assert "deseo_compra" in cats
    cats = {e.categoria for e in _ev("Ya tengo una pulsera")}
    assert "posesion" in cats


def test_transcripcion_dudosa_baja_confianza():
    a = next(x for x in _ev("me encanta Lana del Rey", fuente="audio") if x.preferencia == "Lana del Rey")
    b = next(x for x in _ev("me encanta Lana del Rey", fuente="audio", dudoso=True) if x.preferencia == "Lana del Rey")
    assert b.confianza < a.confianza and b.transcripcion_dudosa


def test_redaccion():
    r = redactar("Vivo en la calle Falsa 123 y mi tel es 612 345 678, mail a@b.com https://open.spotify.com/user/x")
    assert "Falsa" not in r and "612" not in r and "a@b.com" not in r and "spotify.com" not in r


def test_extraer_y_clasificar(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    evs = extraer(ms, {}, {"items": []}, "Ana")
    prefs = {(p["categoria"], p["preferencia"]): p for p in agregar(evs)}
    assert prefs[("musica_artista", "Lana del Rey")]["clasificacion"] == CLASES[0]
    assert prefs[("perfumes_cosmetica", "perfumes")]["clasificacion"] == CLASES[4]
    # la dirección no debe aparecer en ninguna evidencia
    assert not any("Falsa" in e.fragmento for e in evs)


def test_curacion_descarta_y_corrige(cfg):
    ms = parse_chat(cfg.chat_path, cfg.participantes)
    evs = extraer(ms, {}, {"items": []}, "Ana")
    lana = next(e for e in evs if e.preferencia == "Lana del Rey")
    activas, desc = aplicar_curacion(evs, {"descartar": {lana.id: "prueba"}})
    assert lana.id not in {e.id for e in activas} and desc[0]["motivo"] == "prueba"


def test_clasificar_varias_menciones():
    from susurro.extractor import Evidencia
    base = dict(categoria="c", preferencia="p", emisor="Ana", fragmento="x", tipo_fuente="texto",
                polaridad="neutra", atribucion="propia", confianza=0.4)
    evs = [Evidencia(id=str(i), fecha=f"2026-07-2{i}T10:00", **base) for i in range(3)]
    assert clasificar(evs)[0] == CLASES[1]
    assert clasificar(evs[:1])[0] == CLASES[3]


def test_carencia_y_entusiasmo():
    evs = _ev("No tengo tocadiscos, así que vinilos no")
    toca = next(e for e in evs if e.preferencia == "tocadiscos")
    assert toca.polaridad == "carencia" and not any(e.categoria == "posesion" for e in evs)
    assert clasificar([toca])[0] == CLASES[4]
    e = next(x for x in _ev("Estoy leyendo Juego de tronos y me tiene enganchadísima") if x.preferencia == "Juego de tronos")
    assert e.polaridad == "positiva"
    e = next(x for x in _ev("Voy a ir al concierto de Olivia Rodrigo") if x.preferencia == "Olivia Rodrigo")
    assert e.polaridad == "positiva"
