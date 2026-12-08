"""Generación de preferencias.json, evidencias.json y los informes Markdown."""
from __future__ import annotations

import json
import logging
import time
from collections import Counter
from pathlib import Path

from . import hardware
from .aggregate import CLASES, agregar, aplicar_curacion, cargar_curacion
from .config import Config
from .extractor import extraer
from .gifts import cargar_catalogo, proponer
from .multimedia import cargar_resultados
from .pipeline import cargar, cargar_transcripciones, leer_estado

log = logging.getLogger(__name__)

NOMBRE_CAT = {
    "musica_artista": "Música · artistas", "musica_album": "Música · álbumes", "musica_cancion": "Música · canciones",
    "musica_formato": "Música · formatos físicos", "musica_plataforma": "Música · plataformas", "concierto": "Conciertos",
    "libros": "Libros y lectura", "anime_series_peliculas": "Anime, series y películas", "personajes": "Personajes",
    "ropa_estilo": "Ropa y estética", "colores": "Colores", "joyeria": "Joyería y accesorios",
    "materiales_accesorios": "Materiales y estilo de accesorios", "perfumes_cosmetica": "Perfumes y cosmética",
    "animales": "Animales", "comida_bebida": "Comida y bebida", "deporte": "Deporte", "aficiones": "Aficiones",
    "marca": "Marcas y tiendas", "app": "Apps", "deseo_compra": "Productos que quiere", "regalo_recibido": "Regalos que le hicieron ilusión",
    "posesion": "Objetos que ya tiene",
}


def _md_escape(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def _fecha(s: str) -> str:
    return s[:16].replace("T", " ") if s else "—"


def _tabla_evidencias(ids: list[str], por_id: dict, maximo: int = 4) -> list[str]:
    filas = ["| Fecha | Emisor | Fuente | Fragmento | Atribución · polaridad | Conf. |", "|---|---|---|---|---|---|"]
    for i in ids[:maximo]:
        e = por_id[i]
        fuente = e["tipo_fuente"] + (f" `{e['archivo']}` {e['marca_temporal'] or ''}" if e["archivo"] else "")
        frag = _md_escape(e["fragmento"])[:260]
        if e["transcripcion_dudosa"]:
            frag += " ⚠️"
        filas.append(f"| {_fecha(e['fecha'])} | {e['emisor']} | {fuente} | {frag} | {e['atribucion']} · {e['polaridad']} | {e['confianza']} |")
    return filas


def informe_gustos(cfg: Config, prefs: list[dict], evs: list[dict], cur: dict, secciones: list[dict] | None = None) -> str:
    por_id = {e["id"]: e for e in evs}
    obj = cfg.objetivo
    notas = cur.get("notas_informe", {})
    L = [f"# Informe de gustos de {obj}", "",
         f"_Generado el {time.strftime('%d/%m/%Y %H:%M')} a partir del chat, {sum(1 for e in evs if e['tipo_fuente']=='audio')} "
         "evidencias de audio y el OCR de imágenes pertinentes. Solo se recogen gustos; no se hace análisis sentimental ni psicológico._", ""]
    if notas.get("resumen"):
        L += ["## Resumen validado", "", notas["resumen"], ""]
    L += ["## Leyenda de clasificación", "",
          "- **Confirmado explícitamente**: lo afirma la propia persona en primera persona (me encanta, quiero, mi favorito…).",
          "- **Respaldado por varias menciones**: ≥3 menciones atribuibles en ≥2 días distintos.",
          "- **Preferencia probable**: indicios favorables sin afirmación explícita.",
          "- **Información insuficiente**: menciones casuales, de terceros o sin valoración.",
          "- **Preferencia negativa**: lo rechaza expresamente.", ""]

    def seccion(titulo: str, cats: set[str] | None, nota_clave: str | None):
        nonlocal L
        L.append(f"## {titulo}")
        L.append("")
        if nota_clave and notas.get(nota_clave):
            L += [notas[nota_clave], ""]
        sel = [p for p in prefs if (cats is None or p["categoria"] in cats) and p["menciones_atribuibles"] > 0]
        if not sel:
            L += ["_Sin evidencias atribuibles en el material disponible._", ""]
            return
        for clase in CLASES:
            grupo = [p for p in sel if p["clasificacion"] == clase]
            if not grupo:
                continue
            L.append(f"### {clase}")
            L.append("")
            for p in grupo:
                L.append(f"**{NOMBRE_CAT.get(p['categoria'], p['categoria'])} → {p['preferencia']}** · "
                         f"{p['menciones_atribuibles']} mención(es) atribuible(s) de {p['menciones_totales']} · "
                         f"confianza máx. {p['confianza_max']} · fuentes: {', '.join(p['fuentes'])}  ")
                L.append(f"_{p['justificacion']}_ · Aplicación: {p['aplicacion_regalo']}")
                if p.get("nota_manual"):
                    L.append(f"> Validación manual: {p['nota_manual']}")
                L.append("")
                rel = [i for i in p["evidencias"] if por_id[i]["atribucion"] in ("propia", "sobre_objetivo")]
                L += _tabla_evidencias(rel, por_id)
                L.append("")

    usadas: set[str] = set()
    for sec in secciones or []:
        cats = set(sec.get("categorias", []))
        usadas |= cats
        seccion(sec["titulo"], cats, sec.get("nota"))
    resto = {p["categoria"] for p in prefs} - usadas
    seccion("Otros gustos" if secciones else "Gustos", resto, "otros")

    otros = [p for p in prefs if p["menciones_atribuibles"] == 0 and p["menciones_totales"] >= 2]
    if otros:
        L += ["## Menciones que NO son preferencias suyas", "",
              "Temas que aparecen en el chat pero atribuidos a terceros o al otro participante; se excluyen del análisis:", ""]
        for p in otros[:25]:
            L.append(f"- {NOMBRE_CAT.get(p['categoria'], p['categoria'])} → {p['preferencia']} ({p['menciones_totales']} menciones)")
        L.append("")
    if notas.get("limitaciones"):
        L += ["## Limitaciones", "", notas["limitaciones"], ""]
    return "\n".join(L)


def informe_regalos(cfg: Config, prop: dict, cur: dict) -> str:
    a = cfg.sec("analisis")
    notas = cur.get("notas_informe", {})
    L = [f"# Propuestas de regalo para {cfg.objetivo}", "",
         f"Presupuesto del grupo: **{a['presupuesto_grupo']:.0f} €** · máximo orientativo: **{a['presupuesto_max']:.0f} €**. "
         "Los precios son rangos orientativos; verifícalos antes de comprar. La herramienta **no realiza compras**.", ""]
    if notas.get("regalos"):
        L += ["## Recomendación validada", "", notas["regalos"], ""]
    reglas = list(dict.fromkeys(c["regla"] for c in prop["combinaciones"]))
    for regla in reglas:
        L += [f"## Combinaciones: {regla}", "",
              "| # | Combinación | Precio estimado | ¿≤ máximo? | Puntuación |", "|---|---|---|---|---|"]
        for n, c in enumerate([c for c in prop["combinaciones"] if c["regla"] == regla][:8], 1):
            L.append(f"| {n} | {' + '.join(c['nombres'])} | {c['precio_estimado'][0]}–{c['precio_estimado'][1]} € | "
                     f"{'sí' if c['cabe_en_maximo'] else 'no'} | {c['puntuacion']} |")
        L.append("")
    L += ["", "## Ranking de ideas individuales", ""]
    for n, i in enumerate(prop["ideas"], 1):
        comp = ", ".join(f"{k} {v}" for k, v in i["componentes"].items())
        L += [f"### {n}. {i['nombre']} — {i['puntuacion']} pts", "",
              f"- Precio orientativo: {i['precio_min']}–{i['precio_max']} €",
              f"- Evidencias que la respaldan: {'; '.join(i['apoyos']) if i['apoyos'] else 'ninguna en el chat'}",
              f"- Preferencias previas indicadas por quien regala: {', '.join(i['prioridad_previa']) or '—'}",
              "- Riesgos: " + ("; ".join(
                  ([f"falta evidencia de {', '.join(i['falta_requisito'])}"] if i["falta_requisito"] else []) +
                  ([f"puede que ya lo tenga ({', '.join(i['posible_ya_lo_tiene'])})"] if i["posible_ya_lo_tiene"] else [])) or "bajos"),
              f"- Desglose: {comp}", f"- Nota: {i['notas']}", ""]
    L += ["## Criterios y pesos", "", ", ".join(f"{k}: {v:.0%}" for k, v in prop["pesos"].items()), ""]
    return "\n".join(L)


def informe_procesamiento(cfg: Config, inv: dict, estado: dict, trans: dict, multi: dict, evs: list[dict],
                          descartadas: list[dict], n_mensajes: int, rango: tuple[str, str], cur: dict) -> str:
    arch = estado.get("archivos", {})
    est = Counter(v["estado"] for v in arch.values())
    audios_presentes = [it for it in inv["items"] if it["tipo"] == "audio"]
    om = inv["omitidos"].get("audio", {})
    total_aud = sum(v.get("duracion_s", 0) for v in arch.values() if v["estado"] == "transcrito")
    proc = sum(v.get("segundos_proceso", 0) for v in arch.values() if v["estado"] == "transcrito" and not v.get("cache"))
    revisar = [(k, v) for k, v in sorted(arch.items()) if v.get("revision_manual")]
    por_emisor = Counter(v["emisor"] for v in arch.values() if v["estado"] == "transcrito")
    idiomas = Counter(t["idioma_final"] for t in trans.values())
    forzados = [t["archivo"] for t in trans.values() if t.get("idioma_forzado")]
    sel = estado.get("modelo", {})
    md = Counter(r["decision"] for r in multi.get("items", []))
    fallos = []
    fp = cfg.logs_dir / "fallidos.jsonl"
    if fp.exists():
        fallos = [json.loads(l) for l in fp.read_text(encoding="utf-8").splitlines() if l.strip()]
    hw = sel.get("hardware") or hardware.info()
    L = ["# Informe de procesamiento", "", f"_Generado el {time.strftime('%d/%m/%Y %H:%M')}_", "",
         "## Entrada", "",
         f"- Mensajes analizados: **{n_mensajes}** ({rango[0][:10]} → {rango[1][:10]})",
         f"- Hardware: {hw.get('cpu')} · {hw.get('nucleos_logicos')} hilos · {hw.get('ram_gb')} GB RAM · GPU CUDA: {hw.get('gpus_cuda')}",
         f"- Modelo de transcripción: **{sel.get('modelo')}** ({sel.get('dispositivo')}, {sel.get('compute_type')}) con Faster-Whisper, VAD, beam 5, marcas por palabra", "",
         "## Audios", "",
         "| Concepto | Nº |", "|---|---|",
         f"| Audios referenciados en el chat (presentes en el export) | {len(audios_presentes)} |",
         f"| Audios encontrados en disco | {sum(1 for it in audios_presentes if it['existe'])} |",
         f"| Transcritos correctamente | {est.get('transcrito', 0)} |",
         f"| Omitidos (no autorizados / ausentes) | {est.get('omitido', 0)} |",
         f"| Fallidos | {est.get('fallido', 0)} |",
         f"| Marcados para revisión manual | {len(revisar)} |",
         f"| Audios «omitidos» por WhatsApp al exportar (no recuperables) | {sum(om.values())} ({', '.join(f'{k}: {v}' for k, v in om.items())}) |",
         "", f"- Transcritos por emisor: {dict(por_emisor)}",
         f"- Duración total transcrita: {total_aud/60:.1f} min · tiempo de cómputo (sin caché): {proc/60:.1f} min",
         f"- Idioma final: {dict(idiomas)}" + (f" · idioma forzado a '{cfg.sec('transcripcion').get('idioma_por_defecto')}' en: {', '.join(forzados)}" if forzados else ""),
         "- Identificación de emisor: cada audio se asocia al mensaje `<adjunto: …>` del historial, que indica emisor y fecha; "
         "se adjuntan los mensajes anteriores y posteriores como contexto.", ""]
    if revisar:
        L += ["### Transcripciones para revisión manual", "", "| Archivo | Emisor | Motivos |", "|---|---|---|"]
        for k, v in revisar:
            L.append(f"| `{k}` | {v['emisor']} | {', '.join(v.get('motivos', []))} |")
        L.append("")
    nombres = []
    for t in trans.values():
        for s in t["segmentos"]:
            for e in s.get("posibles_errores_nombre", []):
                nombres.append((t["archivo"], s["ini"], e))
    if nombres:
        L += ["### Posibles errores de transcripción en nombres", "", "| Archivo | Seg. | Transcrito | ¿Quería decir? | Similitud |", "|---|---|---|---|---|"]
        for a, ini, e in nombres[:40]:
            L.append(f"| `{a}` | {ini:.1f}s | {e['fragmento']} | {e['sugerencia']} | {e['similitud']} |")
        L.append("")
    if fallos:
        L += ["### Registro de fallos", ""]
        for f in fallos:
            L.append(f"- `{f['archivo']}` ({f['fecha']}): {f['error']}")
        L.append("")
    L += ["## Imágenes y vídeos", "",
          "| Decisión | Nº |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(md.items())] + [
          "", "- OCR y detección de caras con Apple Vision (local). Se excluyen stickers, fotos con personas sin indicios "
          "de gustos y fotos sin texto relevante; de las pertinentes solo se usa el texto.",
          f"- Imágenes/vídeos «omitidos» por WhatsApp al exportar: {sum(inv['omitidos'].get('imagen', {}).values())} imágenes, "
          f"{sum(inv['omitidos'].get('video', {}).values())} vídeos.", "",
          "## Extracción", "",
          f"- Evidencias generadas: **{len(evs)}** · descartadas en validación manual: **{len(descartadas)}**",
          f"- Por fuente: {dict(Counter(e['tipo_fuente'] for e in evs))}",
          f"- Por atribución: {dict(Counter(e['atribucion'] for e in evs))}", ""]
    if cur.get("notas_informe", {}).get("procesamiento"):
        L += ["## Incidencias y limitaciones", "", cur["notas_informe"]["procesamiento"], ""]
    return "\n".join(L)


def generar_todo(cfg: Config) -> list[Path]:
    from .extractor import LEXICO
    from .perfil import cargar as cargar_perfil
    perfil = cargar_perfil(cfg.perfil_dir)
    mensajes, inv = cargar(cfg)
    trans = cargar_transcripciones(cfg)
    multi = cargar_resultados(cfg)
    evs = extraer(mensajes, trans, multi, cfg.objetivo, n_ctx=2, lexico=perfil.lexico(LEXICO))
    cur = cargar_curacion(cfg.curacion_path)
    evs, descartadas = aplicar_curacion(evs, cur)
    prefs = agregar(evs, cur)
    a = cfg.sec("analisis")
    catalogo = cargar_catalogo(perfil.catalogo) if perfil.catalogo else []
    prop = proponer(prefs, catalogo, a["presupuesto_grupo"], a["presupuesto_max"], perfil.prioridades,
                    perfil.combinaciones)
    evd = [e.to_dict() for e in evs]

    out = cfg.output_dir
    out.mkdir(parents=True, exist_ok=True)
    rutas = []

    def w(nombre, contenido):
        p = out / nombre
        p.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido, ensure_ascii=False, indent=2),
                     encoding="utf-8")
        rutas.append(p)

    w("evidencias.json", {"objetivo": cfg.objetivo, "generado": time.strftime("%Y-%m-%dT%H:%M:%S"),
                          "total": len(evd), "evidencias": evd, "descartadas_validacion": descartadas})
    w("preferencias.json", {"objetivo": cfg.objetivo, "generado": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "clases": CLASES, "preferencias": prefs,
                            "propuestas": {"combinaciones": prop["combinaciones"][:10],
                                           "ideas": [{k: i[k] for k in ("id", "nombre", "puntuacion", "precio_min", "precio_max",
                                                                         "componentes", "apoyos", "falta_requisito")}
                                                     for i in prop["ideas"]]}})
    w("informe_gustos.md", informe_gustos(cfg, prefs, evd, cur, perfil.secciones))
    w("propuestas_regalos.md", informe_regalos(cfg, prop, cur))
    w("informe_procesamiento.md", informe_procesamiento(
        cfg, inv, leer_estado(cfg), trans, multi, evd, descartadas, len(mensajes),
        (mensajes[0].fecha.isoformat(), mensajes[-1].fecha.isoformat()), cur))
    log.info("Informes generados en %s", out)
    return rutas
