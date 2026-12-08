from susurro.benchmark import distancia, elegir_muestra, normalizar, wer
from susurro.extractor import redactar


def test_wer():
    assert normalizar("¡Qué TAL, Ñandú!") == ["que", "tal", "nandu"]   # sin tildes ni mayúsculas
    assert distancia("a b c".split(), "a x c d".split()) == 2          # 1 sustitución + 1 inserción
    assert wer("me gusta el gym", "me gusta el gym") == (0, 4)
    assert wer("quiero ir al concierto", "quiero ir al con cierto") == (2, 4)


def test_muestra_estratificada_y_determinista():
    trans = {str(i): {"duracion_s": float(i)} for i in range(100)}
    m = elegir_muestra(trans, 5)
    assert len(m) == 5 and [t["duracion_s"] for t in m] == sorted(t["duracion_s"] for t in m)
    assert m[0]["duracion_s"] == 0.0 and m[-1]["duracion_s"] == 99.0 and m == elegir_muestra(trans, 5)
    assert len(elegir_muestra(trans, 500)) == 100


def test_redaccion_de_datos_personales():
    s = redactar("Vivo en Calle Mayor 5, llámame al +34 612 345 678, escribe a a.b@c.es o mira https://x.y/z")
    for dato in ("Mayor 5", "612", "a.b@c.es", "https://"):
        assert dato not in s
    assert "[teléfono omitido]" in s and "[correo omitido]" in s
    assert redactar("Tengo 3 entradas para el 12 de mayo") == "Tengo 3 entradas para el 12 de mayo"
