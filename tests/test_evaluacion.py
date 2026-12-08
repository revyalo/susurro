"""El conjunto etiquetado está bien formado y el extractor no empeora (prueba de regresión)."""
from susurro.evaluacion import RUTA_POR_DEFECTO, Caso, Resultado, _f1, cargar, ejecutar

POLARIDADES = {"positiva", "negativa", "deseo", "posesion", "carencia", "regalo_recibido", "neutra"}
ATRIBUCIONES = {"propia", "sobre_objetivo", "terceros", "del_emisor_no_objetivo", "incierta"}
PRUEBA = RUTA_POR_DEFECTO.with_name("frases_prueba.tsv")


def test_conjuntos_bien_formados():
    for ruta in (RUTA_POR_DEFECTO, PRUEBA):
        casos = cargar(ruta)
        assert len(casos) >= 30
        for c in casos:
            assert c.emisor in {"O", "X"} and c.tipo in {"normal", "dificil"} and c.texto
            if c.trampa:
                assert (c.polaridad, c.atribucion) == ("-", "-")
            else:
                assert c.polaridad in POLARIDADES and c.atribucion in ATRIBUCIONES
    # Ninguna frase del conjunto de prueba está en el de desarrollo
    assert not {c.texto for c in cargar(RUTA_POR_DEFECTO)} & {c.texto for c in cargar(PRUEBA)}


def test_f1_por_clase():
    c = lambda pol: Caso("O", "x", pol, "propia", "normal", "t")  # noqa: E731
    rs = [Resultado(c("positiva"), True, "positiva", "propia"), Resultado(c("positiva"), True, "neutra", "propia"),
          Resultado(c("neutra"), True, "neutra", "propia")]
    f = _f1(rs, "polaridad")
    assert f["positiva"]["precision"] == 1.0 and f["positiva"]["recall"] == 0.5
    assert f["neutra"]["precision"] == 0.5 and f["neutra"]["recall"] == 1.0


def test_regresion_desarrollo():
    _, m = ejecutar()
    # Umbrales algo por debajo de lo medido (84 % exacto): si una regla nueva rompe algo, falla aquí
    assert m["deteccion"] >= 0.95
    assert m["polaridad"] >= 0.80 and m["atribucion"] >= 0.85
    assert m["exacto"] >= 0.80 and m["falsos_positivos"] <= 0.20
    assert m["por_tipo"]["normal"]["aciertos"] == m["por_tipo"]["normal"]["n"]


def test_prueba_reservada_se_ejecuta():
    _, m = ejecutar(PRUEBA)
    assert m["casos"] == len(cargar(PRUEBA)) and 0 <= m["exacto"] <= 1
