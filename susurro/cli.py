"""CLI: python -m susurro <comando> [opciones]"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path

from . import __version__, hardware
from .config import cargar as cargar_config


def configurar_logs(cfg, verbose: bool) -> Path:
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    ruta = cfg.logs_dir / f"ejecucion-{time.strftime('%Y%m%d-%H%M%S')}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    fh = logging.FileHandler(ruta, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    root.handlers[:] = [fh, sh]
    for ruidoso in ("faster_whisper", "httpx", "httpx2", "huggingface_hub", "urllib3", "filelock"):
        logging.getLogger(ruidoso).setLevel(logging.WARNING)
    return ruta


def cmd_extraer(cfg, args):
    zp = Path(args.zip or cfg.raw["rutas"].get("export_zip", "")).expanduser()
    if not zp.is_file():
        sys.exit("Indica el ZIP con --zip o en [rutas].export_zip")
    dest = cfg.export_dir
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        for info in z.infolist():
            destino = (dest / info.filename).resolve()
            if not str(destino).startswith(str(dest.resolve())):  # protección zip-slip
                raise RuntimeError(f"Ruta sospechosa en el ZIP: {info.filename}")
        z.extractall(dest)
    print(f"Extraído en {dest}")


def cmd_inspeccionar(cfg, args):
    from .pipeline import cargar
    mensajes, inv = cargar(cfg)
    print(json.dumps(hardware.info(), ensure_ascii=False, indent=2))
    print(f"Mensajes: {len(mensajes)}  ({mensajes[0].fecha:%d/%m/%Y} → {mensajes[-1].fecha:%d/%m/%Y})")
    print("Por emisor:", dict(Counter(m.emisor for m in mensajes)))
    tipos = Counter((it["tipo"], it["emisor"]) for it in inv["items"] if it["existe"])
    print("Adjuntos presentes:", {f"{t}/{e}": n for (t, e), n in sorted(tipos.items())})
    print("Omitidos en el export:", inv["omitidos"])
    if inv["huerfanos"]:
        print("Archivos sin mensaje asociado:", len(inv["huerfanos"]))


def cmd_transcribir(cfg, args):
    from .pipeline import PermisoDenegado, procesar_audios
    try:
        est = procesar_audios(cfg, limite=args.limite, archivos=args.archivo, forzar_permiso=args.tengo_permiso)
    except PermisoDenegado as e:
        sys.exit(str(e))
    c = Counter(v["estado"] for v in est["archivos"].values())
    print("Resumen:", dict(c))


def cmd_multimedia(cfg, args):
    from .multimedia import procesar_multimedia
    res = procesar_multimedia(cfg, forzar_permiso=args.tengo_permiso,
                              solo_imagenes=getattr(args, "solo_imagenes", False))
    print("Resumen:", dict(Counter(r["decision"] for r in res["items"])))


def cmd_analizar(cfg, args):
    from .reports import generar_todo
    rutas = generar_todo(cfg)
    for r in rutas:
        print("✓", r)


def cmd_benchmark(cfg, args):
    from . import hardware
    from .benchmark import ejecutar, guardar
    res = ejecutar(cfg, n=args.n)
    for p in guardar(cfg, res, hardware.info()):
        print("✓", p)
    for f in res["variantes"]:
        print(f"{f['nombre']:<45} RTF {f['rtf']:<5} ×{f['aceleracion']:<5} WER {100 * f['wer']:.1f} %")


def cmd_evaluar(cfg, args):
    from .evaluacion import RUTA_POR_DEFECTO, ejecutar, informe
    conjuntos = {"desarrollo": RUTA_POR_DEFECTO, "prueba": RUTA_POR_DEFECTO.with_name("frases_prueba.tsv")}
    ruta = conjuntos.get(args.conjunto, Path(args.conjunto))
    resultados, m = ejecutar(ruta)
    texto = informe(resultados, m)
    if args.salida:
        Path(args.salida).write_text(texto, encoding="utf-8")
        print("✓", args.salida)
    else:
        print(texto)


def cmd_estado(cfg, args):
    from .pipeline import leer_estado
    est = leer_estado(cfg)
    c = Counter(v["estado"] for v in est.get("archivos", {}).values())
    print(json.dumps({"modelo": est.get("modelo"), "estados": dict(c)}, ensure_ascii=False, indent=2))


def cmd_todo(cfg, args):
    cmd_transcribir(cfg, args)
    cmd_multimedia(cfg, args)
    cmd_analizar(cfg, args)


def cmd_purgar(cfg, args):
    objetivos = [cfg.cache_dir, cfg.transcripts_dir, cfg.data_dir / "multimedia", cfg.output_dir, cfg.logs_dir]
    if args.incluir_export:
        objetivos.append(cfg.export_dir)
    existentes = [p for p in objetivos if p.exists()]
    if not existentes:
        print("No hay datos procesados que borrar.")
        return
    print("Se borrarán definitivamente:\n  " + "\n  ".join(map(str, existentes)))
    if not args.si:
        if input("¿Confirmas? Escribe 'borrar': ").strip() != "borrar":
            print("Cancelado.")
            return
    for p in existentes:
        shutil.rmtree(p)
    print("Datos eliminados.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="susurro",
                                 description="Kit local y privado para transcribir y analizar exportaciones de WhatsApp.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--config", help="ruta a config.toml")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("extraer", help="descomprime el ZIP del export en data/raw/export")
    p.add_argument("--zip")
    sub.add_parser("inspeccionar", help="resumen del export y del hardware")
    for nombre in ("transcribir", "todo"):
        p = sub.add_parser(nombre, help="transcribe audios (reanudable)" if nombre == "transcribir"
                           else "transcribe, procesa multimedia y genera informes")
        p.add_argument("--limite", type=int, help="máximo de audios nuevos a transcribir (prueba piloto)")
        p.add_argument("--archivo", action="append", help="transcribir solo este archivo (repetible)")
        p.add_argument("--tengo-permiso", action="store_true", help="confirma permiso para procesar grabaciones")
    p = sub.add_parser("multimedia", help="OCR de imágenes y transcripción de vídeos pertinentes")
    p.add_argument("--tengo-permiso", action="store_true")
    p.add_argument("--solo-imagenes", action="store_true", help="no procesar vídeos (p. ej. mientras se transcriben audios)")
    sub.add_parser("analizar", help="extrae preferencias y genera los informes")
    sub.add_parser("estado", help="progreso de la transcripción")
    p = sub.add_parser("benchmark", help="compara velocidad y diferencias de varias configuraciones de Whisper")
    p.add_argument("--n", type=int, default=8, help="número de audios de la muestra")
    p = sub.add_parser("evaluar", help="mide el extractor con frases etiquetadas a mano (precisión, F1)")
    p.add_argument("--conjunto", default="desarrollo", help="desarrollo | prueba | ruta a un TSV propio")
    p.add_argument("--salida", help="guardar el informe Markdown en este archivo")
    p = sub.add_parser("purgar", help="elimina transcripciones, caché, OCR, informes y registros")
    p.add_argument("--incluir-export", action="store_true", help="borra también el export descomprimido")
    p.add_argument("--si", action="store_true", help="no pedir confirmación")

    args = ap.parse_args(argv)
    cfg = cargar_config(args.config)
    if args.cmd not in ("purgar", "evaluar"):
        ruta_log = configurar_logs(cfg, args.verbose)
        logging.getLogger(__name__).info("Registro de ejecución: %s", ruta_log)
    {
        "extraer": cmd_extraer, "inspeccionar": cmd_inspeccionar, "transcribir": cmd_transcribir,
        "multimedia": cmd_multimedia, "analizar": cmd_analizar, "estado": cmd_estado,
        "todo": cmd_todo, "purgar": cmd_purgar, "benchmark": cmd_benchmark, "evaluar": cmd_evaluar,
    }[args.cmd](cfg, args)


if __name__ == "__main__":
    main()
