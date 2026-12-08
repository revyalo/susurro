"""Diccionario de entidades (artistas, obras, marcas...) para detección y corrección de nombres.

Cada entrada: nombre canónico -> (categoría, [alias / variantes típicas de transcripción]).
"""
from __future__ import annotations

import difflib
import re
import unicodedata

ENTIDADES: dict[str, tuple[str, list[str]]] = {
    # --- Artistas ---
    "Lana del Rey": ("musica_artista", ["lana del rey", "lana del rei", "lana delrey", "lanadelrey", "lana", "lana de rey", "lana del ray"]),
    "Olivia Rodrigo": ("musica_artista", ["olivia rodrigo", "olivia rodrigues", "olivia rodriguez", "olivia"]),
    "Taylor Swift": ("musica_artista", ["taylor swift", "taylor", "tay lor swift"]),
    "Billie Eilish": ("musica_artista", ["billie eilish", "billie", "billy eilish", "bili eilish"]),
    "Sabrina Carpenter": ("musica_artista", ["sabrina carpenter", "sabrina"]),
    "Chappell Roan": ("musica_artista", ["chappell roan", "chapel roan"]),
    "Gracie Abrams": ("musica_artista", ["gracie abrams"]),
    "Conan Gray": ("musica_artista", ["conan gray"]),
    "Ariana Grande": ("musica_artista", ["ariana grande"]),
    "Lady Gaga": ("musica_artista", ["lady gaga"]),
    "Harry Styles": ("musica_artista", ["harry styles"]),
    "The Weeknd": ("musica_artista", ["the weeknd", "the weekend"]),
    "Arctic Monkeys": ("musica_artista", ["arctic monkeys"]),
    "Mitski": ("musica_artista", ["mitski"]),
    "Laufey": ("musica_artista", ["laufey"]),
    "Lorde": ("musica_artista", ["lorde"]),
    "Melanie Martinez": ("musica_artista", ["melanie martinez"]),
    "Dua Lipa": ("musica_artista", ["dua lipa"]),
    "Bad Bunny": ("musica_artista", ["bad bunny"]),
    "Rosalía": ("musica_artista", ["rosalia", "rosalía"]),
    "Aitana": ("musica_artista", ["aitana"]),
    "Quevedo": ("musica_artista", ["quevedo"]),
    "Rels B": ("musica_artista", ["rels b", "rels"]),
    "Karol G": ("musica_artista", ["karol g"]),
    "Mora": ("musica_artista", ["mora"]),
    "Feid": ("musica_artista", ["feid"]),
    "Bizarrap": ("musica_artista", ["bizarrap"]),
    "Lola Índigo": ("musica_artista", ["lola indigo", "lola índigo"]),
    "Morat": ("musica_artista", ["morat"]),
    "Melendi": ("musica_artista", ["melendi"]),
    "Estopa": ("musica_artista", ["estopa"]),
    "Saiko": ("musica_artista", ["saiko"]),
    "Myke Towers": ("musica_artista", ["myke towers"]),
    "Eladio Carrión": ("musica_artista", ["eladio carrion"]),
    "Amaia": ("musica_artista", ["amaia"]),
    "Ed Sheeran": ("musica_artista", ["ed sheeran"]),
    "Coldplay": ("musica_artista", ["coldplay"]),
    "Beyoncé": ("musica_artista", ["beyonce", "beyoncé"]),
    "Rihanna": ("musica_artista", ["rihanna"]),
    "Michael Jackson": ("musica_artista", ["michael jackson"]),
    "Queen": ("musica_artista", ["queen"]),
    "BTS": ("musica_artista", ["bts"]),
    # --- Lana del Rey: álbumes ---
    "Born to Die": ("musica_album", ["born to die"]),
    "Paradise": ("musica_album", ["paradise"]),
    "Ultraviolence": ("musica_album", ["ultraviolence", "ultra violence"]),
    "Honeymoon": ("musica_album", ["honeymoon"]),
    "Lust for Life": ("musica_album", ["lust for life"]),
    "Norman Fucking Rockwell!": ("musica_album", ["norman fucking rockwell", "nfr"]),
    "Chemtrails over the Country Club": ("musica_album", ["chemtrails over the country club", "chemtrails"]),
    "Blue Banisters": ("musica_album", ["blue banisters"]),
    "Did You Know That There's a Tunnel Under Ocean Blvd": ("musica_album", ["ocean blvd", "ocean boulevard", "tunnel under ocean"]),
    "The Right Person Will Stay": ("musica_album", ["the right person will stay"]),
    # --- Lana del Rey: canciones ---
    "Summertime Sadness": ("musica_cancion", ["summertime sadness"]),
    "Young and Beautiful": ("musica_cancion", ["young and beautiful"]),
    "Video Games": ("musica_cancion", ["video games", "videogames"]),
    "West Coast": ("musica_cancion", ["west coast"]),
    "Brooklyn Baby": ("musica_cancion", ["brooklyn baby"]),
    "Cinnamon Girl": ("musica_cancion", ["cinnamon girl"]),
    "Doin' Time": ("musica_cancion", ["doin time", "doing time"]),
    "Diet Mountain Dew": ("musica_cancion", ["diet mountain dew"]),
    "Dark Paradise": ("musica_cancion", ["dark paradise"]),
    "Born to Die (canción)": ("musica_cancion", []),
    "Blue Jeans": ("musica_cancion", ["blue jeans"]),
    "National Anthem": ("musica_cancion", ["national anthem"]),
    "Radio": ("musica_cancion", []),
    "Off to the Races": ("musica_cancion", ["off to the races"]),
    "Ride": ("musica_cancion", []),
    "Cola": ("musica_cancion", []),
    "Gods & Monsters": ("musica_cancion", ["gods and monsters", "gods & monsters"]),
    "Love": ("musica_cancion", []),
    "Say Yes to Heaven": ("musica_cancion", ["say yes to heaven"]),
    "A&W": ("musica_cancion", ["a&w", "a and w"]),
    "Chemtrails (canción)": ("musica_cancion", []),
    "Mariners Apartment Complex": ("musica_cancion", ["mariners apartment complex"]),
    "Venice Bitch": ("musica_cancion", ["venice bitch"]),
    "The Greatest": ("musica_cancion", ["the greatest"]),
    "Happiness Is a Butterfly": ("musica_cancion", ["happiness is a butterfly"]),
    "Pretty When You Cry": ("musica_cancion", ["pretty when you cry"]),
    "Sad Girl": ("musica_cancion", ["sad girl"]),
    "Old Money": ("musica_cancion", ["old money"]),
    "Salvatore": ("musica_cancion", ["salvatore"]),
    "Tulsa Jesus Freak": ("musica_cancion", ["tulsa jesus freak"]),
    "Lolita": ("musica_cancion", ["lolita"]),
    "Carmen": ("musica_cancion", ["carmen"]),
    "Henry, Come On": ("musica_cancion", ["henry come on"]),
    # --- Olivia Rodrigo ---
    "SOUR": ("musica_album", ["sour"]),
    "GUTS": ("musica_album", ["guts"]),
    "Unraveled Tour": ("concierto", ["unraveled tour", "the unraveled tour", "unraveled"]),
    "GUTS World Tour": ("concierto", ["guts world tour", "guts tour"]),
    "drivers license": ("musica_cancion", ["drivers license", "driver's license", "drivers licence"]),
    "good 4 u": ("musica_cancion", ["good 4 u", "good for you"]),
    "vampire": ("musica_cancion", ["vampire"]),
    "traitor": ("musica_cancion", ["traitor"]),
    "deja vu": ("musica_cancion", ["deja vu", "déjà vu"]),
    "happier": ("musica_cancion", ["happier"]),
    "favorite crime": ("musica_cancion", ["favorite crime"]),
    "get him back!": ("musica_cancion", ["get him back"]),
    "bad idea right?": ("musica_cancion", ["bad idea right"]),
    "all-american bitch": ("musica_cancion", ["all american bitch"]),
    "logical": ("musica_cancion", ["logical"]),
    "obsessed": ("musica_cancion", ["obsessed"]),
    "the grudge": ("musica_cancion", ["the grudge"]),
    "teenage dream": ("musica_cancion", ["teenage dream"]),
    "enough for you": ("musica_cancion", ["enough for you"]),
    "jealousy, jealousy": ("musica_cancion", ["jealousy jealousy"]),
    "lacy": ("musica_cancion", ["lacy"]),
    "ballad of a homeschooled girl": ("musica_cancion", ["ballad of a homeschooled girl"]),
    # --- Plataformas / formatos ---
    "Spotify": ("musica_plataforma", ["spotify", "spoti", "esportify"]),
    "Spotify Wrapped": ("musica_plataforma", ["spotify wrapped", "wrapped", "resumen de spotify"]),
    # --- Tiendas / marcas ---
    "Zara": ("marca", ["zara"]),
    "Shein": ("marca", ["shein", "she in"]),
    "Bershka": ("marca", ["bershka", "berska"]),
    "Pull&Bear": ("marca", ["pull and bear", "pull&bear", "pull"]),
    "Stradivarius": ("marca", ["stradivarius", "stradi"]),
    "Mango": ("marca", ["mango"]),
    "Primark": ("marca", ["primark"]),
    "Lefties": ("marca", ["lefties"]),
    "Parfois": ("marca", ["parfois"]),
    "Pandora": ("marca", ["pandora"]),
    "Tous": ("marca", ["tous"]),
    "Uno de 50": ("marca", ["uno de 50", "unode50"]),
    "Singularu": ("marca", ["singularu"]),
    "Lovisa": ("marca", ["lovisa"]),
    "Claire's": ("marca", ["claires", "claire's"]),
    "Brandy Melville": ("marca", ["brandy melville", "brandy"]),
    "Sephora": ("marca", ["sephora"]),
    "Druni": ("marca", ["druni"]),
    "Primor": ("marca", ["primor"]),
    "Rituals": ("marca", ["rituals"]),
    "Lush": ("marca", ["lush"]),
    "Vinted": ("marca", ["vinted"]),
    "Wallapop": ("marca", ["wallapop"]),
    "Etsy": ("marca", ["etsy"]),
    "Amazon": ("marca", ["amazon"]),
    "AliExpress": ("marca", ["aliexpress", "ali express"]),
    "Temu": ("marca", ["temu"]),
    "Fnac": ("marca", ["fnac"]),
    "Casa del Libro": ("marca", ["casa del libro"]),
    "Tiger": ("marca", ["tiger", "flying tiger"]),
    "Normal": ("marca", []),
    "Duolingo": ("app", ["duolingo"]),
}


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9&' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# alias normalizado -> canónico. Se ignoran alias de 1 palabra muy cortos para el fuzzy.
_ALIAS: dict[str, str] = {}
for canon, (_cat, alias) in ENTIDADES.items():
    for a in [canon, *alias]:
        if a:
            _ALIAS[normalizar(a)] = canon

# Alias demasiado ambiguos como palabra suelta en español: se exigen como coincidencia exacta y
# además no se usan para fuzzy (p. ej. "radio", "love", "mora", "lana" (de tejer), "pull", "normal").
AMBIGUOS = {"radio", "love", "ride", "cola", "mora", "lana", "pull", "normal", "carmen", "paradise",
            "queen", "olivia", "taylor", "billie", "sabrina", "rels", "tiger", "vampire", "logical",
            "obsessed", "happier", "traitor", "lacy", "guts", "sour", "mango", "brandy", "tous",
            "wrapped", "spoti", "honeymoon", "lolita", "salvatore", "the greatest", "deja vu", "amaia",
            "aitana", "quevedo", "zara", "lush", "lorde", "feid"}


def registrar(canon: str, categoria: str, alias: list[str] | None = None) -> None:
    """Añade una entidad en tiempo de ejecución (desde un perfil)."""
    ENTIDADES[canon] = (categoria, list(alias or []))
    for a in [canon, *(alias or [])]:
        _ALIAS[normalizar(a)] = canon


def categoria(canon: str) -> str:
    return ENTIDADES[canon][0]


def buscar_exactas(texto: str) -> list[tuple[str, str, int, int]]:
    """Coincidencias exactas (normalizadas) por palabra completa. Devuelve (canónico, alias, ini, fin)."""
    norm = normalizar(texto)
    res = []
    ocupado: list[tuple[int, int]] = []
    for alias in sorted(_ALIAS, key=len, reverse=True):
        for m in re.finditer(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", norm):
            if any(not (m.end() <= a or m.start() >= b) for a, b in ocupado):
                continue
            ocupado.append((m.start(), m.end()))
            res.append((_ALIAS[alias], alias, m.start(), m.end()))
    return res


def sugerencias_fuzzy(texto: str, umbral: float = 0.8) -> list[dict]:
    """Posibles errores de transcripción en nombres: n-gramas parecidos (no idénticos) a un alias conocido."""
    palabras = normalizar(texto).split()
    candidatos = {a: c for a, c in _ALIAS.items() if a not in AMBIGUOS and len(a) >= 5}
    out, vistos = [], set()
    for n in (1, 2, 3, 4):
        for i in range(len(palabras) - n + 1):
            frag = " ".join(palabras[i:i + n])
            if len(frag) < 5 or frag in _ALIAS:
                continue
            for alias, canon in candidatos.items():
                if abs(len(alias) - len(frag)) > 3 or alias.count(" ") != frag.count(" "):
                    continue
                r = difflib.SequenceMatcher(None, frag, alias).ratio()
                if r >= umbral and (frag, canon) not in vistos:
                    vistos.add((frag, canon))
                    out.append({"fragmento": frag, "sugerencia": canon, "similitud": round(r, 2)})
    return out
