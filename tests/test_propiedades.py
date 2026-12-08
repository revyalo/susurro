"""Pruebas basadas en propiedades (Hypothesis): en lugar de ejemplos fijos, se generan cientos de entradas
aleatorias y se comprueban invariantes que deben cumplirse siempre."""
import itertools
from datetime import datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from susurro.benchmark import distancia, wer
from susurro.chat_parser import parse_chat
from susurro.extractor import RE_EMAIL, RE_TEL, confianza, redactar
from susurro.gifts import _grupos, combinaciones

ALFABETO = st.characters(codec="utf-8", categories=["L", "N", "Zs"], exclude_characters="‎  ") | \
    st.sampled_from(list(".,;:/!?¿¡()-'\"…😀🐓[]"))
TEXTO = st.text(ALFABETO, min_size=1, max_size=80).map(str.strip).filter(bool)
PALABRAS = st.lists(st.sampled_from(["me", "gusta", "lana", "del", "rey", "la", "pulsera", "granate", "y", "no"]),
                    max_size=12).map(" ".join)


# --- Parser -------------------------------------------------------------------------------------------
@settings(max_examples=60, deadline=None)
@given(st.lists(st.tuples(st.sampled_from(["Ana 🌙", "Leo"]), st.lists(TEXTO, min_size=1, max_size=3)),
                min_size=1, max_size=15),
       st.sampled_from(["ios", "android"]))
def test_parser_recupera_emisor_y_texto(tmp_path_factory, mensajes, formato):
    """Cualquier conversación escrita en formato WhatsApp (con mensajes de varias líneas) se lee igual."""
    t0 = datetime(2026, 1, 1, 9, 0, 0)
    lineas = []
    for n, (emisor, partes) in enumerate(mensajes):
        f = t0 + timedelta(minutes=n)
        cab = (f"[{f.day}/{f.month}/{f:%y}, {f:%H:%M:%S}] {emisor}: " if formato == "ios"
               else f"{f.day}/{f.month}/{f:%y}, {f:%H:%M} - {emisor}: ")
        lineas.append(cab + "\n".join(partes))
    ruta = tmp_path_factory.mktemp("chat") / "_chat.txt"
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    leidos = [m for m in parse_chat(ruta, {"Ana 🌙": "Ana", "Leo": "Leo"}) if m.tipo == "texto"]
    assert [m.emisor for m in leidos] == [{"Ana 🌙": "Ana"}.get(e, e) for e, _ in mensajes]
    assert [m.texto for m in leidos] == ["\n".join(p) for _, p in mensajes]
    assert all(a.fecha <= b.fecha for a, b in itertools.pairwise(leidos))


# --- Privacidad ---------------------------------------------------------------------------------------
TELEFONO = st.builds(lambda pre, a, b, c, sep: f"{pre}{a}{sep}{b}{sep}{c}",
                     st.sampled_from(["", "+34 ", "+34"]), st.integers(600, 999).map(str),
                     st.integers(0, 999).map("{:03d}".format), st.integers(0, 999).map("{:03d}".format),
                     st.sampled_from(["", " ", "-", "."]))
CORREO = st.builds(lambda u, d: f"{u}@{d}.com", st.from_regex(r"[a-z][a-z0-9.]{0,10}", fullmatch=True),
                   st.from_regex(r"[a-z]{2,10}", fullmatch=True))


@given(TEXTO, st.one_of(TELEFONO, CORREO), TEXTO)
def test_redaccion_no_deja_datos_personales(antes, dato, despues):
    s = redactar(f"{antes} {dato} {despues}")
    assert dato not in s and not RE_TEL.search(s) and not RE_EMAIL.search(s)


@given(st.text(max_size=200))
def test_redaccion_idempotente(s):
    assert redactar(redactar(s)) == redactar(s)


@given(st.text(st.characters(categories=["L", "Zs"]), max_size=200))
def test_texto_sin_datos_no_se_toca(s):
    assert redactar(s) == s


# --- Métricas -----------------------------------------------------------------------------------------
@given(PALABRAS, PALABRAS, PALABRAS)
def test_distancia_es_metrica(a, b, c):
    A, B, C = a.split(), b.split(), c.split()
    assert distancia(A, A) == 0
    assert distancia(A, B) == distancia(B, A)
    assert distancia(A, C) <= distancia(A, B) + distancia(B, C)
    assert abs(len(A) - len(B)) <= distancia(A, B) <= max(len(A), len(B))


@given(PALABRAS)
def test_wer_de_una_transcripcion_identica_es_cero(a):
    assert wer(a, a) == (0, len(a.split()))


@given(st.sampled_from(["positiva", "deseo", "negativa", "carencia", "regalo_recibido", "posesion", "neutra"]),
       st.sampled_from(["propia", "sobre_objetivo", "incierta", "terceros", "del_emisor_no_objetivo"]),
       st.sampled_from(["texto", "audio", "imagen", "video"]), st.booleans(), st.booleans())
def test_confianza_acotada_y_monotona(pol, atr, fuente, dudosa, exacta):
    c = confianza(pol, atr, fuente, dudosa, exacta)
    assert 0.05 <= c <= 0.99
    assert confianza(pol, atr, fuente, True, exacta) <= confianza(pol, atr, fuente, False, exacta)
    assert confianza(pol, "terceros", fuente, dudosa, exacta) <= confianza(pol, "propia", fuente, dudosa, exacta)


# --- Combinaciones de regalos ---------------------------------------------------------------------------
GRUPOS = ["lana", "pulsera", "olivia"]
IDEA = st.builds(lambda g, pmin, extra, punt: {"grupo": "+".join(g), "precio_min": pmin, "precio_max": pmin + extra,
                                               "puntuacion": punt},
                 st.lists(st.sampled_from(GRUPOS), min_size=1, max_size=2, unique=True),
                 st.integers(1, 30), st.integers(0, 20), st.floats(0, 100))


@settings(deadline=None)
@given(st.lists(IDEA, max_size=8), st.integers(5, 60),
       st.lists(st.sampled_from(GRUPOS), min_size=1, max_size=3, unique=True))
def test_combinaciones_minimas_y_dentro_de_presupuesto(ideas, presupuesto, grupos):
    for n, i in enumerate(ideas):
        i.update(id=f"i{n}", nombre=f"idea {n}")
    por_id = {i["id"]: i for i in ideas}
    combos = combinaciones(ideas, presupuesto, [{"nombre": "r", "grupos": grupos}])
    objetivo = set(grupos)
    for c in combos:
        conj = [por_id[x] for x in c["items"]]
        cubre = lambda xs: set().union(*(_grupos(x) & objetivo for x in xs))  # noqa: E731
        assert cubre(conj) == objetivo                                   # cubre todos los grupos
        assert all(cubre([y for y in conj if y is not x]) != objetivo for x in conj if len(conj) > 1)  # mínima
        assert sum(x["precio_min"] for x in conj) <= presupuesto         # cabe al menos con precio mínimo
    assert len({frozenset(c["items"]) for c in combos}) == len(combos)  # sin duplicados
    assert [c["puntuacion"] for c in combos] == sorted((c["puntuacion"] for c in combos), reverse=True)
