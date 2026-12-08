# ADR-0006: Decodificación de audio propia con PyAV

- **Estado:** Aceptada
- **Fecha:** 2026-12-04

## Contexto
En la prueba piloto fallaron los 50 primeros audios. `faster_whisper.decode_audio` pasa a PyAV un
argumento (`metadata_errors`) que se eliminó en PyAV 15, y no había ruedas de versiones antiguas de PyAV
para macOS 13 x86.

## Decisión
`susurro/audio.py` decodifica con la API estable de PyAV (`AudioResampler` a mono, s16, 16 kHz) y entrega
a Whisper un `numpy.float32`, sin depender de la versión de PyAV.

## Alternativas consideradas
- **Fijar una versión antigua de PyAV:** no instalable en ese sistema y frágil a largo plazo.
- **Llamar a `ffmpeg` como proceso:** añade una dependencia del sistema.

## Consecuencias
- (+) Usa solo la API estable de PyAV (probado con la 19), y un test decodifica audio sintético.
- (−) Es código propio que mantener (unas 30 líneas). Si faster-whisper corrige el problema, se puede
  volver a su función.
