# Registro de decisiones de arquitectura (ADR)

Cada decisión importante queda escrita con su contexto, las alternativas que se descartaron y sus
consecuencias, siguiendo el formato de Michael Nygard. Una ADR no se edita cuando la decisión cambia: se
escribe otra que la sustituye y la antigua se marca como «Sustituida por ADR-XXXX».

| ADR | Decisión | Estado |
|---|---|---|
| [0001](0001-procesamiento-local.md) | Todo el procesamiento es local, sin APIs en la nube | Aceptada |
| [0002](0002-faster-whisper-y-modelo.md) | Faster-Whisper con `large-v3` e idioma fijo con respaldo, elegido por benchmark | Aceptada |
| [0003](0003-extraccion-por-reglas.md) | Extracción por reglas trazables, medida con un conjunto de prueba reservado | Aceptada |
| [0004](0004-cache-por-contenido.md) | Caché direccionada por contenido y estado reanudable | Aceptada |
| [0005](0005-perfiles-declarativos.md) | Perfiles de análisis declarativos en TOML | Aceptada |
| [0006](0006-decodificacion-propia.md) | Decodificación de audio propia con PyAV | Aceptada |
| [0007](0007-privacidad-por-diseno.md) | Privacidad por diseño: permiso explícito, minimización y redacción | Aceptada |

Plantilla: [`plantilla.md`](plantilla.md).
