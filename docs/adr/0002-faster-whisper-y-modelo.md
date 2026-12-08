# ADR-0002: Faster-Whisper con `large-v3` e idioma fijo con respaldo, elegido por benchmark

- **Estado:** Aceptada
- **Fecha:** 2026-12-08

## Contexto
Las notas de voz son en español con expresiones en inglés y nombres propios (artistas, títulos). En CPU
cada nota corta paga una ventana fija de 30 s, así que la velocidad importa. Elegir el modelo «por
intuición» no es defendible.

## Decisión
Se usa Faster-Whisper (CTranslate2, int8 en CPU). Por defecto, `large-v3` con
`modo_idioma = "fijo_con_respaldo"`: se fija el español y solo se vuelve a detectar el idioma si la
confianza media cae por debajo de un umbral. La decisión se tomó con `susurro benchmark` sobre 8 notas
reales (muestra estratificada por duración):

| Variante | RTF | WER frente a la referencia |
|---|---|---|
| `large-v3` detectando idioma (referencia) | 2,31 | — |
| `large-v3` con idioma fijo | 1,92 | 0,0 % |
| `large-v3-turbo` con idioma fijo | 0,97 | 12,6 % |
| `turbo` + refinado con `large-v3` | 1,25 | 11,3 % |

## Alternativas consideradas
- **`openai-whisper` original:** según sus autores, Faster-Whisper es hasta 4 veces más rápido con la
  misma precisión.
- **`large-v3-turbo` por defecto:** 2,4 veces más rápido, pero cambia 1 de cada 8 palabras. Se ofrece como
  opción.
- **Refinado selectivo** (turbo y luego `large-v3` solo en los segmentos dudosos): en esta muestra apenas
  mejora el WER. Queda como opción.

## Consecuencias
- (+) Un 17 % más rápido sin cambiar la transcripción. La decisión es reproducible con un comando.
- (−) El WER se mide frente a `large-v3`, no frente a una transcripción humana: mide la diferencia, no la
  precisión absoluta.
- Cambiar el modo de idioma cambia la clave de caché (ADR-0004), así que el cambio de valor por defecto se
  acompaña de un `local.toml` que conserva la caché existente.
