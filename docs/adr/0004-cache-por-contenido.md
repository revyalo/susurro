# ADR-0004: Caché direccionada por contenido y estado reanudable

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto
Transcribir cientos de notas en CPU lleva horas. Las ejecuciones se interrumpen (reposo, Ctrl+C, fallos de
decodificación), y una exportación nueva del mismo chat repite casi todos los audios con otros nombres.

## Decisión
- La clave de caché es `sha256(audio)` más un hash corto de los ajustes que afectan al resultado (modelo,
  idioma, VAD, prompt…).
- Los ajustes nuevos solo entran en la clave cuando no tienen su valor por defecto, para no invalidar
  cachés antiguas.
- El estado se guarda de forma atómica después de cada audio.
- Los fallos van a `fallidos.jsonl` sin detener el lote.

## Alternativas consideradas
- **Clave por nombre de archivo:** se rompe al reexportar y no detecta un cambio de modelo.
- **Base de datos (SQLite):** es más de lo necesario. Un JSON por audio se inspecciona a mano y se borra
  con `purgar`.

## Consecuencias
- (+) Reanudar es gratis, renombrar no invalida nada y cambiar el modelo sí lo hace.
- (+) El benchmark reutiliza la caché de la referencia.
- (−) Cada ajuste nuevo exige cuidar la compatibilidad de la clave. `test_clave_de_cache_compatible_y_sensible` lo comprueba.
