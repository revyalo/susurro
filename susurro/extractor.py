"""Extracción de evidencias de gustos desde texto, transcripciones y OCR (todo local, basado en reglas).

Cada evidencia guarda: categoría, preferencia, fecha, emisor, fragmento, fuente, archivo, marca temporal,
contexto, polaridad, atribución, confianza y posible aplicación como regalo.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field

from . import gazetteer
from .chat_parser import Mensaje, contexto

# ---------------------------------------------------------------------------
# Léxico por categoría: (patrón, preferencia normalizada)
# ---------------------------------------------------------------------------
B = r"(?<![a-záéíóúñü])"  # borde izquierdo de palabra (acentos incluidos)
E = r"(?![a-záéíóúñü])"

LEXICO: dict[str, list[tuple[str, str]]] = {
    "musica_formato": [
        (rf"{B}vinilos?{E}|{B}vinyls?{E}", "vinilos"), (rf"{B}tocadiscos{E}", "tocadiscos"),
        (rf"{B}cds?{E}|{B}discos? compactos?", "CD"), (rf"{B}casetes?{E}|{B}cassettes?{E}", "casete"),
        (rf"{B}reproductor de (?:cd|música)", "reproductor de CD"),
    ],
    "concierto": [(rf"{B}conciertos?{E}", "conciertos"), (rf"{B}festival(?:es)?{E}", "festivales"),
                  (rf"{B}entradas? (?:para|de|del) ", "entradas"), (rf"{B}gira{E}|{B}tour{E}", "gira/tour")],
    "libros": [(rf"{B}libros?{E}", "libros"), (rf"{B}novelas?{E}", "novelas"), (rf"{B}sagas?{E}", "sagas"),
               (rf"{B}(?:leer|leyendo)(?! (?:tu|tus|el|los|mi|mis|su|sus) (?:mensajes?|whatsapps?|chats?|apuntes|correos?))|{B}lectura{E}", "lectura"), (rf"{B}poemas?{E}|{B}poes[ií]a{E}", "poesía"),
               (rf"{B}mangas?{E}(?! (?:corta|larga|francesa))", "manga"), (rf"{B}harry potter{E}", "Harry Potter"),
               (rf"{B}juego de tronos{E}|{B}game of thrones{E}|{B}canci[oó]n de hielo y fuego", "Juego de tronos"),
               (rf"{B}cómics?{E}|{B}comics?{E}", "cómics")],
    "anime_series_peliculas": [
        (rf"{B}animes?{E}", "anime"), (rf"{B}series?{E}(?! coreana)", "series"), (rf"{B}pel[ií]culas?{E}|{B}pelis?{E}", "películas"),
        (rf"{B}netflix{E}", "Netflix"), (rf"{B}hbo{E}|{B}max{E}", "HBO Max"), (rf"{B}disney\+?{E}", "Disney"),
        (rf"{B}temporada{E}", "temporadas de series"), (rf"{B}one piece{E}", "One Piece"), (rf"{B}naruto{E}", "Naruto"),
        (rf"{B}jujutsu{E}", "Jujutsu Kaisen"), (rf"{B}attack on titan|shingeki|ataque a los titanes", "Attack on Titan"),
        (rf"{B}series? coreanas?{E}|{B}k-?dramas?{E}|{B}doramas?{E}", "series coreanas"), (rf"{B}the office{E}", "The Office"),
        (rf"{B}totoro{E}", "Mi vecino Totoro"),
        (rf"{B}demon slayer|kimetsu", "Demon Slayer"), (rf"{B}ghibli{E}", "Studio Ghibli"),
        (rf"{B}chainsaw man{E}", "Chainsaw Man"), (rf"{B}death note{E}", "Death Note"), (rf"{B}haikyuu?{E}", "Haikyuu"),
        (rf"{B}spy ?x ?family{E}", "Spy x Family"), (rf"{B}dragon ball{E}", "Dragon Ball"),
        (rf"{B}gilmore{E}", "Las chicas Gilmore"), (rf"{B}friends{E}", "Friends"), (rf"{B}euphoria{E}", "Euphoria"),
        (rf"{B}stranger things{E}", "Stranger Things"), (rf"{B}wednesday|mi[eé]rcoles addams", "Wednesday"),
        (rf"{B}crep[uú]sculo|twilight", "Crepúsculo"), (rf"{B}pitufos{E}", "Los Pitufos"),
    ],
    "personajes": [(rf"{B}personaje favorito|{B}mi personaje", "personaje favorito")],
    "ropa_estilo": [
        (rf"{B}camisetas?{E}", "camisetas"), (rf"{B}sudaderas?{E}|{B}hoodies?{E}", "sudaderas"),
        (rf"{B}vestidos?{E}", "vestidos"), (rf"{B}faldas?{E}", "faldas"), (rf"{B}vaqueros?{E}|{B}jeans{E}", "vaqueros"),
        (rf"{B}chaquetas?{E}|{B}abrigos?{E}", "chaquetas/abrigos"), (rf"{B}bolsos?{E}|{B}tote ?bags?{E}", "bolsos"),
        (rf"{B}zapatillas?{E}|{B}botas{E}|{B}zapatos{E}", "calzado"), (rf"{B}calcetines{E}", "calcetines"),
        (rf"{B}pijamas?{E}", "pijamas"), (rf"{B}gorros?{E}|{B}bufandas?{E}", "gorros/bufandas"),
        (rf"{B}coquette{E}|{B}lazos?{E}", "estética coquette"), (rf"{B}vintage{E}|{B}retro{E}", "estilo vintage"),
        (rf"{B}old money{E}", "estética old money"), (rf"{B}aesthetic{E}|{B}est[eé]tica{E}", "estética"),
        (rf"{B}ropa{E}|{B}outfits?{E}|{B}modelitos?{E}", "ropa"),
    ],
    "colores": [
        (rf"{B}granates?{E}|{B}burdeos{E}|{B}vino tinto{E}|{B}burgundy{E}|{B}cherry red{E}", "granate/burdeos"),
        (rf"{B}marr[oó]n(?:es)?{E}|{B}chocolate{E}|{B}camel{E}", "marrón"), (rf"{B}negros?{E}|{B}negras?{E}", "negro"),
        (rf"{B}blancos?{E}|{B}blancas?{E}", "blanco"), (rf"{B}rosas?{E}|{B}rosita{E}|{B}pink{E}", "rosa"),
        (rf"{B}rojos?{E}|{B}rojas?{E}", "rojo"), (rf"{B}azul(?:es)?{E}", "azul"), (rf"{B}verdes?{E}", "verde"),
        (rf"{B}morados?{E}|{B}lilas?{E}|{B}lavanda{E}", "morado/lila"), (rf"{B}beige{E}|{B}crema{E}", "beige"),
        (rf"{B}dorad[oa]s?{E}|{B}gold{E}", "dorado"), (rf"{B}platead[oa]s?{E}|{B}silver{E}", "plateado"),
        (rf"{B}colou?r(?:es)? favorit", "color favorito"),
    ],
    "joyeria": [
        (rf"{B}pulseras?{E}|{B}bracelets?{E}", "pulseras"), (rf"{B}pendientes{E}|{B}aros{E}|{B}earrings?{E}", "pendientes"),
        (rf"{B}anillos?{E}|{B}sortijas?{E}", "anillos"), (rf"{B}collares?{E}|{B}colgantes?{E}|{B}necklaces?{E}", "collares"),
        (rf"{B}tobilleras?{E}", "tobilleras"), (rf"{B}charms?{E}|{B}abalorios?{E}", "charms"),
        (rf"{B}joyas?{E}|{B}bisuter[ií]a{E}|{B}joyer[ií]a{E}", "joyería"),
    ],
    "materiales_accesorios": [
        (rf"{B}oro{E}|{B}dorad[oa]s?{E}|{B}chapad[oa] en oro", "dorado"),
        (rf"{B}plata{E}|{B}platead[oa]s?{E}|{B}acero{E}", "plateado/plata"),
        (rf"{B}cuero{E}|{B}piel{E}", "cuero"), (rf"{B}cord[oó]n(?:es)?{E}|{B}hilo{E}|{B}trenzad[oa]s?{E}", "cordón/hilo"),
        (rf"{B}de cuentas{E}|{B}perlas?{E}|{B}abalorios{E}", "cuentas/perlas"), (rf"{B}cadenas?{E}|{B}cadenitas?{E}", "cadena"),
        (rf"{B}minimalistas?{E}|{B}finit[oa]s?{E}|{B}sencill[oa]s?{E}|{B}discret[oa]s?{E}", "minimalista"),
        (rf"{B}llamativ[oa]s?{E}|{B}grandes?{E} y |{B}chunky{E}", "llamativo"),
        (rf"{B}alergia{E}|{B}al[eé]rgica{E}|{B}n[ií]quel{E}", "alergia a metales"),
    ],
    "perfumes_cosmetica": [
        (rf"{B}perfumes?{E}|{B}colonias?{E}|{B}fragancias?{E}", "perfumes"),
        (rf"{B}maquillaje{E}|{B}pintalabios{E}|{B}labiales?{E}|{B}gloss{E}|{B}m[aá]scara de pesta[ñn]as{E}|{B}rimel{E}", "maquillaje"),
        (rf"{B}cremas?{E}|{B}skin ?care{E}|{B}s[eé]rums?{E}|{B}mascarillas?{E}", "cuidado de la piel"),
        (rf"{B}uñas{E}|{B}esmaltes?{E}|{B}manicura{E}|{B}pintau[ñn]as{E}", "uñas"), (rf"{B}velas?{E}", "velas"),
    ],
    "animales": [
        (rf"{B}gat[oa]s?{E}|{B}gatit[oa]s?{E}|{B}michis?{E}", "gatos"), (rf"{B}perr[oa]s?{E}|{B}perrit[oa]s?{E}", "perros"),
        (rf"{B}conejos?{E}", "conejos"), (rf"{B}caballos?{E}", "caballos"), (rf"{B}gallinas?{E}|{B}pollos?{E}|{B}gallos?{E}", "gallos/gallinas"),
        (rf"{B}tortugas?{E}", "tortugas"), (rf"{B}h[aá]msters?{E}", "hámsters"), (rf"{B}mariposas?{E}", "mariposas"),
        (rf"{B}rocky{E}", "Rocky (mascota)"),
    ],
    "comida_bebida": [
        (rf"{B}chocolates?{E}|{B}kinder{E}|{B}nutella{E}", "chocolate"), (rf"{B}gominolas?{E}|{B}chuches?{E}|{B}golosinas?{E}", "gominolas"),
        (rf"{B}caf[eé]s?{E}|{B}caf[eé] con leche{E}|{B}starbucks{E}|{B}latte{E}|{B}frapp", "café"),
        (rf"{B}té{E}|{B}tés{E}|{B}matcha{E}|{B}infusi[oó]n", "té/matcha"), (rf"{B}pizzas?{E}", "pizza"), (rf"{B}sushi{E}", "sushi"),
        (rf"{B}gyozas?{E}|{B}gyosas?{E}", "gyozas"), (rf"{B}ramen{E}", "ramen"), (rf"{B}comida japonesa{E}", "comida japonesa"),
        (rf"{B}a[cç]a[ií]{E}", "açaí"), (rf"{B}kebab{E}", "kebab"),
        (rf"{B}hamburguesas?{E}|{B}burger{E}|{B}mcdonald|{B}burger king", "hamburguesas"), (rf"{B}helados?{E}", "helado"),
        (rf"{B}galletas?{E}|{B}cookies?{E}", "galletas"), (rf"{B}tartas?{E}|{B}pasteles?{E}|{B}cheesecake{E}", "tartas"),
        (rf"{B}palomitas{E}", "palomitas"), (rf"{B}patatas{E}", "patatas"), (rf"{B}fresas?{E}", "fresas"),
        (rf"{B}cerezas?{E}", "cerezas"), (rf"{B}redbull|{B}monster{E}", "bebidas energéticas"),
        (rf"{B}coca[ -]?cola{E}|{B}fanta{E}", "refrescos"), (rf"{B}vino{E}|{B}cerveza{E}|{B}tinto de verano", "alcohol"),
        (rf"{B}bubble tea{E}|{B}boba{E}", "bubble tea"), (rf"{B}churros?{E}", "churros"), (rf"{B}donuts?{E}|{B}dónuts?{E}", "dónuts"),
        (rf"{B}pasta{E}|{B}macarrones{E}|{B}espaguetis{E}", "pasta"), (rf"{B}tacos?{E}|{B}burritos?{E}|{B}nachos{E}", "comida mexicana"),
    ],
    "deporte": [
        (rf"{B}gym{E}|{B}gimnasio{E}", "gimnasio"), (rf"{B}f[uú]tbol{E}", "fútbol"), (rf"{B}baloncesto{E}|{B}basket{E}", "baloncesto"),
        (rf"{B}voleibol{E}|{B}voley{E}", "voleibol"), (rf"{B}p[aá]del{E}|{B}tenis{E}", "pádel/tenis"),
        (rf"{B}correr{E}|{B}running{E}", "correr"), (rf"{B}yoga{E}|{B}pilates{E}", "yoga/pilates"),
        (rf"{B}nataci[oó]n{E}|{B}nadar{E}|{B}piscina{E}", "natación"), (rf"{B}bailar{E}|{B}baile{E}|{B}danza{E}", "baile"),
        (rf"{B}patinaje{E}|{B}patinar{E}", "patinaje"), (rf"{B}real madrid{E}|{B}bar[cç]a{E}|{B}atl[eé]tico{E}|{B}betis{E}|{B}sevilla fc{E}", "equipos de fútbol"),
    ],
    "aficiones": [
        (rf"{B}dibujar{E}|{B}dibujo{E}|{B}pintar{E}", "dibujo/pintura"), (rf"{B}fotograf[ií]a{E}|{B}c[aá]mara de fotos{E}|{B}polaroid{E}", "fotografía"),
        (rf"{B}videojuegos?{E}|{B}play ?station{E}|{B}nintendo{E}|{B}switch{E}|{B}minecraft{E}|{B}sims{E}", "videojuegos"),
        (rf"{B}cocinar{E}|{B}reposter[ií]a{E}|{B}hornear{E}", "cocina"), (rf"{B}viajar{E}|{B}viajes?{E}", "viajar"),
        (rf"{B}duolingo{E}|{B}idiomas?{E}", "idiomas"), (rf"{B}manualidades{E}|{B}diy{E}|{B}croch[eé]t{E}|{B}tejer{E}", "manualidades"),
        (rf"{B}tiktok{E}", "TikTok"), (rf"{B}instagram{E}|{B}insta{E}", "Instagram"), (rf"{B}pinterest{E}", "Pinterest"),
        (rf"{B}diario{E}|{B}journal{E}|{B}agenda{E}|{B}libreta{E}|{B}papeler[ií]a{E}", "papelería"),
    ],
}

GIFT_APP = {
    "musica_artista": "merch, CD/vinilo, póster o libro relacionado con el/la artista",
    "musica_album": "edición física del álbum (CD/vinilo) o lámina con la portada",
    "musica_cancion": "regalo personalizado con la letra o el título de la canción",
    "musica_formato": "soporte físico de música (comprobar reproductor)",
    "musica_plataforma": "pistas sobre artistas más escuchados",
    "concierto": "merch de la gira / recuerdo del concierto",
    "libros": "libro o accesorio de lectura (marcapáginas, funda)",
    "anime_series_peliculas": "merch o producto temático",
    "personajes": "figura, llavero o póster del personaje",
    "ropa_estilo": "prenda o accesorio en su estilo",
    "colores": "elegir el color del regalo",
    "joyeria": "accesorio",
    "materiales_accesorios": "material/acabado del accesorio",
    "perfumes_cosmetica": "cosmética / perfume (alto riesgo de gusto personal)",
    "animales": "detalle temático (llavero, taza, calcetines)",
    "comida_bebida": "complemento comestible pequeño",
    "deporte": "accesorio deportivo",
    "aficiones": "accesorio para la afición",
    "marca": "tienda/marca de referencia para comprar",
    "deseo_compra": "regalo directo si encaja en presupuesto",
    "regalo_recibido": "tipo de regalo que le hace ilusión",
    "posesion": "EVITAR duplicar",
}

# ---------------------------------------------------------------------------
# Señales de polaridad, intención y atribución
# ---------------------------------------------------------------------------
RE_POS = re.compile(r"me encanta|me encantan|me gusta|me gustan|me flipa|me flipan|me mola|me molan|amo\b|adoro|"
                    r"\bfavorit[oa]s?\b|obsesionad|me chifla|me pirra|qu[eé] bonit|precios[oa]|me vuelve loca|"
                    r"mi (?:artista|canci[oó]n|[aá]lbum|grupo|serie|libro|color|anime) (?:favorit|preferid)|lo mejor del mundo|"
                    r"i love|love it|\bobsessed\b|me muero|de mis favorit|\bin love\b|enganchad|voy a ir al concierto|"
                    r"tengo (?:las )?entradas|me tiene loca|me vuelven? loc[ao]|\bprefiero\b|\bsoy (?:muy )?fan\b|\bfan de\b|"
                    r"\b(?:te|le|les|nos) (?:encanta|gusta|flipa|mola|chifla)n?\b", re.I)
RE_NEG = re.compile(r"no me gusta|no me gustan|odio|qu[eé] asco|no soporto|horrible|me da asco|no me mola|fe[ií]sim|"
                    r"no me pega|ni de broma|no lo aguanto|me da grima|no me hace gracia|lo detesto|cutre|"
                    r"\bno (?:lo|la|los|las) (?:soporto|aguanto)\b|\bnunca me (?:ha|han) gustado\b", re.I)
RE_DESEO = re.compile(r"\bquiero\b|me quiero comprar|me lo quiero|me la quiero|ojal[aá]|necesito|me pido|me lo pido|"
                      r"me comprar[ií]a|me encantar[ií]a\b|me gustar[ií]a\b|lo quiero|la quiero|me voy a comprar|wishlist|"
                      r"cuando cobre|me hace falta|estoy mirando", re.I)
RE_POSESION = re.compile(r"\b(?:ya )?tengo\b(?! que)(?! pocas)(?! poco)|me he comprado|me compr[eé]|me lo compr[eé]|me la compr[eé]|me han regalado|"
                         r"me regalaron|mi (?:pulsera|collar|anillo|vinilo|cd|tocadiscos|libro|perfume)|llevo puest|"
                         r"\bcompro\b|\bcomprado\b", re.I)
RE_CARENCIA = re.compile(r"\bno tengo\b|\bnunca he tenido\b|\bno me he comprado\b|\b(?:así que|entonces|por eso)\s+[\w ]{1,25}\s+no\b",
                         re.I)
RE_REGALO = re.compile(r"me regal|me han regalado|me regalaron|regalazo|qu[eé] ilusi[oó]n|me ha hecho ilusi", re.I)
RE_PRIMERA = re.compile(r"\b(?:me|mi|mis|yo|conmigo|tengo|quiero|odio|adoro|amo|necesito|prefiero|llevo|uso|"
                        r"escucho|veo|leo|compro|compré|voy|estoy|soy|suelo|tenía|quería|i|i'm|my)\b", re.I)
RE_TERCEROS = re.compile(r"\ba (?:mi|tu|su) (?:madre|padre|hermana|hermano|prima|primo|amiga|amigo|abuela|abuelo|t[ií]a|novio|novia)\b[^.?!]{0,30}\ble\b|"
                         r"\bmi (?:madre|padre|hermana|hermano|prima|primo|amiga|amigo|abuela|abuelo)\b|"
                         r"\ba (?:ella|[eé]l|ellos|ellas) les?\b|\ble (?:gusta|encanta|flipa)n?\b", re.I)
RE_SOBRE_TI = re.compile(r"\bte (?:gusta|encanta|flipa|mola|chifla|compr|regal|pega|queda)|\btu (?:artista|canci[oó]n|[aá]lbum|color|serie|favorit)|"
                         r"\btus? favorit|\bt[uú] que eres|\bcomo a ti\b", re.I)


@dataclass
class Evidencia:
    id: str
    categoria: str
    preferencia: str
    fecha: str
    emisor: str
    fragmento: str
    tipo_fuente: str                  # texto | audio | imagen | video
    archivo: str | None = None
    marca_temporal: str | None = None
    contexto: dict = field(default_factory=dict)
    polaridad: str = "neutra"         # positiva | negativa | deseo | posesion | carencia | regalo_recibido | neutra
    atribucion: str = "incierta"      # propia | sobre_objetivo | terceros | del_emisor_no_objetivo | incierta
    transcripcion_dudosa: bool = False
    confianza: float = 0.0
    aplicacion_regalo: str = ""
    coincidencia: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


RE_DIRECCION = re.compile(r"\b(?:calle|c/|avda\.?|avenida|plaza|paseo)\s+[^\n,.;]{2,40}?\s*\d+[^\n,.;]{0,8}", re.I)
RE_TEL = re.compile(r"(?<!\d)(?:\+34\s?)?[6789]\d{2}[\s.-]?\d{3}[\s.-]?\d{3}(?!\d)")
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RE_URL = re.compile(r"https?://\S+")


def redactar(s: str) -> str:
    s = RE_DIRECCION.sub("[dirección omitida]", s)
    s = RE_TEL.sub("[teléfono omitido]", s)
    s = RE_EMAIL.sub("[correo omitido]", s)
    return RE_URL.sub("[enlace omitido]", s)


def _ventana(texto: str, ini: int, fin: int, radio: int = 140) -> str:
    a = max(0, ini - radio)
    b = min(len(texto), fin + radio)
    frag = texto[a:b].replace("\n", " ").strip()
    return ("…" if a > 0 else "") + frag + ("…" if b < len(texto) else "")


def _oracion(texto: str, ini: int, fin: int) -> str:
    """Oración (o línea) que contiene la coincidencia, para evaluar polaridad local."""
    cortes = [m.end() for m in re.finditer(r"[.!?\n]+", texto[:ini])]
    a = cortes[-1] if cortes else 0
    m = re.search(r"[.!?\n]", texto[fin:])
    b = fin + m.start() if m else len(texto)
    return texto[max(0, a - 0):b]


def polaridad(oracion: str) -> str:
    if oracion.lstrip(" ,;:¡\"'").startswith("¿"):
        return "neutra"       # una pregunta no dice si algo gusta («¿cuál es tu color favorito?»)
    if RE_NEG.search(oracion):
        return "negativa"
    if RE_CARENCIA.search(oracion):
        return "carencia"
    if RE_REGALO.search(oracion):
        return "regalo_recibido"
    if RE_DESEO.search(oracion):
        return "deseo"
    if RE_POS.search(oracion):
        return "positiva"
    if RE_POSESION.search(oracion):
        return "posesion"
    return "neutra"


def atribucion(oracion: str, emisor: str, objetivo: str) -> str:
    if RE_TERCEROS.search(oracion):
        return "terceros"
    if emisor == objetivo:
        # Una valoración del objetivo es suya aunque no use la primera persona («el rosa es horrible»)
        if RE_PRIMERA.search(oracion) or polaridad(oracion) not in ("neutra", "posesion"):
            return "propia"
        return "incierta"
    if RE_SOBRE_TI.search(oracion):
        return "sobre_objetivo"
    return "del_emisor_no_objetivo"


def confianza(pol: str, atr: str, fuente: str, dudosa: bool, entidad_exacta: bool) -> float:
    c = 0.3
    c += {"positiva": 0.35, "deseo": 0.35, "negativa": 0.35, "carencia": 0.3, "regalo_recibido": 0.3, "posesion": 0.25, "neutra": 0.0}[pol]
    c += {"propia": 0.25, "sobre_objetivo": 0.15, "incierta": 0.05, "terceros": -0.2, "del_emisor_no_objetivo": -0.2}[atr]
    if entidad_exacta:
        c += 0.05
    if fuente in ("imagen", "video"):
        c -= 0.05
    if dudosa:
        c -= 0.15
    return round(max(0.05, min(0.99, c)), 2)


def _id(*partes) -> str:
    return hashlib.sha1("|".join(map(str, partes)).encode()).hexdigest()[:12]


@dataclass
class Fragmento:
    """Unidad mínima de análisis: un mensaje de texto, un segmento de audio o texto OCR."""
    texto: str
    fecha: str
    emisor: str
    tipo_fuente: str
    msg_idx: int | None
    archivo: str | None = None
    ini: float | None = None
    fin: float | None = None
    dudoso: bool = False


def _ts(ini, fin) -> str | None:
    if ini is None:
        return None
    from .transcriber import fmt_ts
    return f"{fmt_ts(ini)}–{fmt_ts(fin)}"


def detectar(frag: Fragmento, objetivo: str, ctx: dict, lexico: dict | None = None) -> list[Evidencia]:
    texto = frag.texto
    low = texto.lower()
    out: list[Evidencia] = []
    vistos = set()

    def add(cat, pref, ini, fin, exacta, coincidencia):
        clave = (cat, pref)
        if clave in vistos:
            return
        vistos.add(clave)
        ora = _oracion(texto, ini, fin)
        pol = polaridad(ora)
        atr = atribucion(ora, frag.emisor, objetivo)
        ev = Evidencia(
            id=_id(frag.tipo_fuente, frag.msg_idx, frag.archivo, frag.ini, cat, pref),
            categoria=cat, preferencia=pref, fecha=frag.fecha, emisor=frag.emisor,
            fragmento=redactar(_ventana(texto, ini, fin)), tipo_fuente=frag.tipo_fuente, archivo=frag.archivo,
            marca_temporal=_ts(frag.ini, frag.fin), contexto=ctx, polaridad=pol, atribucion=atr,
            transcripcion_dudosa=frag.dudoso,
            confianza=confianza(pol, atr, frag.tipo_fuente, frag.dudoso, exacta),
            aplicacion_regalo=GIFT_APP.get(cat, ""), coincidencia=coincidencia,
        )
        out.append(ev)
        # Derivadas: deseo / posesión / regalo recibido también como categorías propias
        if pol == "deseo" and atr in ("propia", "sobre_objetivo"):
            out.append(Evidencia(**{**ev.to_dict(), "id": ev.id + "d", "categoria": "deseo_compra",
                                    "aplicacion_regalo": GIFT_APP["deseo_compra"]}))
        elif pol == "posesion" and atr in ("propia", "sobre_objetivo"):
            out.append(Evidencia(**{**ev.to_dict(), "id": ev.id + "p", "categoria": "posesion",
                                    "aplicacion_regalo": GIFT_APP["posesion"]}))
        elif pol == "regalo_recibido" and atr in ("propia", "sobre_objetivo"):
            out.append(Evidencia(**{**ev.to_dict(), "id": ev.id + "r", "categoria": "regalo_recibido",
                                    "aplicacion_regalo": GIFT_APP["regalo_recibido"]}))

    # Entidades del diccionario (artistas, álbumes, canciones, marcas...)
    norm = gazetteer.normalizar(texto)
    for canon, alias, a, _b in gazetteer.buscar_exactas(texto):
        cat = gazetteer.categoria(canon)
        if alias in gazetteer.AMBIGUOS:
            # Alias ambiguos solo cuentan si hay contexto musical/comercial en el mismo fragmento
            ctx_musica = r"canci|album|álbum|disco|escuch|cantante|concierto|spotify|tour|vinilo|m[uú]sica|playlist"
            ctx_tienda = r"tienda|compr|ropa|pedido|web|rebajas|probador|talla"
            if not re.search(ctx_tienda if cat == "marca" else ctx_musica, low):
                continue
        # posición aproximada en el texto original
        m = re.search(re.escape(alias).replace(r"\ ", r"\W+"), gazetteer.normalizar(texto))
        ini = int(a * len(texto) / max(1, len(norm))) if not m else m.start()
        add(cat, canon, ini, ini + len(alias), True, alias)

    for cat, reglas in (lexico or LEXICO).items():
        for patron, pref in reglas:
            m = re.search(patron, low)
            if m:
                add(cat, pref, m.start(), m.end(), False, m.group(0))
    return out


def fragmentos_texto(mensajes: list[Mensaje]) -> list[Fragmento]:
    out = []
    for m in mensajes:
        if m.tipo == "sistema" or not m.texto.strip():
            continue
        out.append(Fragmento(texto=m.texto, fecha=m.fecha.isoformat(), emisor=m.emisor,
                             tipo_fuente="texto", msg_idx=m.idx))
    return out


def fragmentos_audio(transcripciones: dict[str, dict]) -> list[Fragmento]:
    out = []
    for nombre, t in transcripciones.items():
        meta = t.get("meta", {})
        for s in t["segmentos"]:
            out.append(Fragmento(texto=s["texto"], fecha=meta.get("fecha", ""), emisor=meta.get("emisor", "?"),
                                 tipo_fuente="audio", msg_idx=meta.get("msg_idx"), archivo=nombre,
                                 ini=s["ini"], fin=s["fin"], dudoso=s.get("dudoso", False)))
    return out


def fragmentos_multimedia(resultados: dict) -> list[Fragmento]:
    out = []
    for r in resultados.get("items", []):
        if r.get("decision") != "pertinente":
            continue
        tipo = "video" if r["tipo"] in ("video", "gif") else "imagen"
        ocr = " ".join(l["texto"] for l in r.get("ocr", []))
        if ocr.strip():
            out.append(Fragmento(texto=ocr, fecha=r["fecha"], emisor=r["emisor"], tipo_fuente=tipo,
                                 msg_idx=r["msg_idx"], archivo=r["archivo"]))
        tr = r.get("transcripcion") or {}
        for s in tr.get("segmentos", []):
            out.append(Fragmento(texto=s["texto"], fecha=r["fecha"], emisor=r["emisor"], tipo_fuente="video",
                                 msg_idx=r["msg_idx"], archivo=r["archivo"], ini=s["ini"], fin=s["fin"],
                                 dudoso=s.get("dudoso", False)))
    return out


def extraer(mensajes: list[Mensaje], transcripciones: dict, multimedia: dict, objetivo: str,
            n_ctx: int = 2, lexico: dict | None = None) -> list[Evidencia]:
    frags = fragmentos_texto(mensajes) + fragmentos_audio(transcripciones) + fragmentos_multimedia(multimedia)
    evs: list[Evidencia] = []
    for f in frags:
        ctx = contexto(mensajes, f.msg_idx, n_ctx, 160) if f.msg_idx is not None else {}
        for c in ("anteriores", "posteriores"):
            for x in ctx.get(c, []):
                x["texto"] = redactar(x["texto"])
        evs.extend(detectar(f, objetivo, ctx, lexico))
    evs.sort(key=lambda e: (e.fecha, e.id))
    return evs
