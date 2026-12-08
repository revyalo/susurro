# susurro

**Kit local y privado para transcribir, buscar y extraer información de exportaciones de WhatsApp.**
Texto, notas de voz, imágenes y vídeos se procesan en tu ordenador con Faster-Whisper y OCR local:
nada se envía a servicios externos.

> **English summary.** *susurro* ("whisper" in Spanish) is a local-first toolkit that parses WhatsApp chat
> exports, transcribes voice notes with Faster-Whisper (cached, resumable, with per-segment quality flags),
> runs on-device OCR, and extracts traceable evidence about a configurable topic through *analysis profiles*.
> The bundled profile turns a chat into evidence-backed gift ideas. Privacy by design: no cloud APIs,
> explicit consent gate, PII redaction and a one-command purge. Spanish-first; Apache-2.0.

[![tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.11%20|%203.12-blue)
![licencia](https://img.shields.io/badge/licencia-Apache--2.0-green)
![cobertura](https://img.shields.io/badge/cobertura-79%25-brightgreen)
![ruff](https://img.shields.io/badge/estilo-ruff-261230)
![mypy](https://img.shields.io/badge/tipos-mypy-2a6db2)
![hypothesis](https://img.shields.io/badge/tests-Hypothesis-6f42c1)

---

## Qué hace

| | |
|---|---|
| 🗣️ **Notas de voz** | Transcripción local con Faster-Whisper (elige el modelo según tu hardware), marcas de tiempo por segmento y palabra, detección de idioma, **caché por hash**, **reanudación** tras interrupciones, registro de fallos y **marcado de segmentos dudosos** para revisión manual. Segunda pasada opcional con un modelo más preciso solo donde hace falta. |
| 🔗 **Contexto** | Cada audio, foto o vídeo se vincula a su mensaje: quién lo envió, cuándo y qué se dijo antes y después. |
| 🖼️ **Imágenes y vídeos** | OCR y detección de caras locales (Apple Vision). Solo se usa el texto de lo pertinente: los stickers se ignoran y las fotos personales se excluyen. Los vídeos se transcriben a partir de su pista de audio. |
| 🔎 **Evidencias trazables** | Cada hallazgo guarda fecha, emisor, fragmento, fuente, archivo y segundo exacto del audio, polaridad (gusta, rechaza, quiere, tiene, no tiene), a quién se refiere (a la persona, a terceros o al otro participante) y un nivel de confianza. |
| 🧭 **Perfiles** | Qué se busca, qué se prioriza y cómo se presenta se define en TOML (`perfiles/`), sin tocar el código. |
| 🎁 **Perfil «regalo»** | Clasifica los gustos en 5 niveles de certeza y puntúa ideas de regalo según adecuación, utilidad, originalidad, personalización, riesgo de duplicado, presupuesto y calidad de las evidencias. **Nunca compra nada.** |
| ⏱️ **Benchmark** | `susurro benchmark` compara modelos y configuraciones: velocidad (RTF) y diferencia por palabra (WER) frente a una referencia. |
| 📏 **Evaluación** | `susurro evaluar` mide el extractor con frases etiquetadas a mano, con un conjunto reservado para no engañarse. |

## Prueba rápida (datos inventados, sin descargar modelos)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
susurro --config ejemplos/demo/config/config.toml analizar
open ejemplos/demo/salida/propuestas_regalos.md
```

Con las 20 líneas inventadas de `ejemplos/demo/export/_chat.txt`, el informe de gustos incluye, por ejemplo:

| Fecha | Emisor | Fuente | Fragmento | Atribución · polaridad | Conf. |
|---|---|---|---|---|---|
| 2026-11-01 18:03 | Ana | texto | Me encanta Lana del Rey, la escucho por álbumes enteros | propia · positiva | 0.95 |

Y las propuestas, ordenadas por puntuación y dentro del presupuesto:

| # | Combinación | Precio estimado | Puntuación |
|---|---|---|---|
| 1 | Pulsera de cuentas granate con letras de Lana del Rey | 6–14 € | 99.5 |
| 2 | Tote bag de Lana del Rey + pulsera de cordón granate | 14–30 € | 89.6 |

El vinilo aparece penalizado porque Ana dice «No tengo tocadiscos», y el perfume de la madre de Leo no se le
atribuye a Ana.

## Uso con tu propia exportación

1. En WhatsApp, abre el chat → *Exportar chat* → **Adjuntar archivos**. Obtendrás un ZIP.
2. Crea `config/local.toml` (está excluido de Git) con los nombres tal como aparecen en el chat:

   ```toml
   [participantes]
   "Ana 🌸" = "Ana"
   "Yo" = "Luis"

   [analisis]
   objetivo = "Ana"

   [privacidad]
   permiso_audios = true            # solo si tienes permiso para procesar esas grabaciones
   emisores_autorizados = ["Ana", "Luis"]
   ```

3. Ejecuta:

   ```bash
   susurro extraer --zip "~/Downloads/WhatsApp Chat - Ana.zip"
   susurro inspeccionar                 # resumen del chat y del hardware
   susurro transcribir --limite 3       # prueba piloto
   susurro transcribir                  # el resto (Ctrl+C y volver a lanzar: continúa donde lo dejó)
   susurro multimedia                   # OCR de imágenes y audio de vídeos
   susurro analizar                     # evidencias, preferencias e informes en output/
   susurro purgar                       # borra transcripciones, caché, OCR, informes y registros
   ```

### Validación manual

La extracción por reglas produce falsos positivos (p. ej. un apodo cariñoso tomado como mascota). En
`config/curacion.json` (excluido de Git) puedes descartar evidencias, corregir a quién se refieren o su
polaridad, fijar la clasificación de una preferencia y añadir notas a los informes. Cada evidencia tiene un
`id` estable en `output/evidencias.json`.

### Perfiles

Un perfil es una carpeta en `perfiles/` con un `perfil.toml` (y, opcionalmente, un catálogo):

```toml
[prioridades]                 # conocimiento previo de quien usa la herramienta (no crea evidencias)
claves = ["musica_artista|Lana del Rey", "colores|granate/burdeos"]

[[combinacion]]               # conjuntos mínimos de ideas que cubren todos los grupos
nombre = "Música + pulsera"
grupos = ["lana", "pulsera"]

[[seccion]]                   # secciones específicas del informe
titulo = "Accesorios"
categorias = ["joyeria", "materiales_accesorios", "colores"]

[lexico.joyeria]              # amplía el léxico sin tocar el código
reglas = [["gargantillas?", "gargantillas"]]

[entidades."Phoebe Bridgers"] # y el diccionario de entidades
categoria = "musica_artista"
alias = ["phoebe bridgers"]
```

Se elige con `[analisis].perfil` en la configuración.

## Arquitectura

```mermaid
flowchart LR
  ZIP[Export ZIP] --> P[chat_parser]
  P --> M[media: archivo ↔ mensaje ↔ emisor ↔ contexto]
  M --> T[transcriber<br/>Faster-Whisper + caché + calidad]
  M --> O[multimedia<br/>OCR + caras · audio de vídeos]
  P --> X
  T --> X[extractor<br/>léxico + entidades + polaridad + atribución]
  O --> X
  PF[(perfil TOML)] --> X
  X --> C[curación manual]
  C --> A[aggregate<br/>5 niveles de certeza]
  A --> G[gifts / perfil]
  PF --> G
  G --> R[reports<br/>JSON + Markdown]
```

| Módulo | Responsabilidad |
|---|---|
| `chat_parser` | Formatos iOS y Android; mensajes de varias líneas, adjuntos, «omitidos», editados y avisos del sistema. |
| `media` | Inventario multimedia y contexto (mensajes anteriores y posteriores). |
| `hardware` | Detecta CPU, RAM y CUDA y elige modelo y `compute_type`. |
| `audio` | Decodificación con PyAV, independiente de la versión. |
| `transcriber` | Whisper: modos de idioma, refinado selectivo, inferencia por lotes, caché SHA-256, control de calidad y sugerencias de nombres. |
| `pipeline` | Permisos, emisores autorizados, prioridad, estado reanudable y registro de fallos. |
| `multimedia` | OCR y caras (Apple Vision), decisión de pertinencia, fotogramas y audio de vídeos. |
| `gazetteer` | Entidades (artistas, obras, marcas…) con coincidencia exacta y difusa; ampliable desde el perfil. |
| `extractor` | Evidencias: categoría, polaridad, atribución, confianza y redacción de datos personales. |
| `aggregate` | Agrupación, clasificación y curación. |
| `perfil` | Carga de perfiles: prioridades, combinaciones, secciones, léxico y entidades extra. |
| `gifts` | Puntuación de ideas y combinaciones mínimas dentro del presupuesto. |
| `benchmark` | RTF y WER de varias configuraciones frente a una referencia. |
| `evaluacion` | Precisión, exhaustividad y F1 del extractor con frases etiquetadas a mano. |
| `reports` / `cli` | Informes y línea de comandos con registro de cada ejecución. |

## Rendimiento

Medido con `susurro benchmark --n 8` sobre 8 notas de voz reales (373 s de audio, muestra estratificada
por duración, 4 s – 3 min) en un portátil **sin GPU**: Intel Core i7-7920HQ (2017), 16 GB de RAM, int8.

| Configuración | RTF ↓ | Aceleración | WER vs referencia ↓ |
|---|---|---|---|
| `large-v3` · detección de idioma (referencia) | 2,31 | ×1,0 | — |
| `large-v3` · idioma fijo | 1,92 | ×1,2 | **0,0 %** |
| `large-v3-turbo` · idioma fijo | **0,97** | **×2,4** | 12,6 % |
| `large-v3-turbo` · fijo + refinado con `large-v3` | 1,25 | ×1,85 | 11,3 % |

- **RTF** = tiempo de cómputo / duración del audio (< 1 es más rápido que tiempo real). El WER mide palabras
  distintas respecto a la referencia, no precisión absoluta. Sin carga de modelo, salvo el primer audio de la
  referencia.
- **Por defecto** se usa `large-v3` con `modo_idioma = "fijo_con_respaldo"`: un 17 % más rápido con una
  transcripción idéntica, y si la confianza cae se vuelve a detectar el idioma.
- **Si prima la velocidad** (cientos de audios, revisión rápida): `modelo = "large-v3-turbo"`, que va a
  tiempo real incluso en CPU a cambio de ~1 palabra distinta de cada 8. El refinado selectivo apenas mejora
  el WER en esta prueba, así que solo compensa si hay muchos segmentos dudosos.
- Con GPU NVIDIA (`dispositivo = "cuda"`, `compute_type = "float16"`) las cifras bajan en un orden de magnitud.

## Calidad y evaluación

### Extractor: frases etiquetadas a mano

`susurro evaluar` mide el extractor con dos conjuntos de frases inventadas, etiquetadas a mano **antes** de
medir (`evaluacion/`). Incluyen frases trampa («ahora leo tu mensaje», «jersey de lana», «Taylor, el perro de
mi vecina»), ironía, inglés y negaciones complejas.

- **Desarrollo** (55 frases): se usó para mejorar las reglas.
- **Prueba** (36 frases): reservado. Se escribió antes de tocar las reglas y solo se midió al final, para
  saber cuánto generalizan las mejoras de verdad.

| Métrica | Desarrollo antes → después | **Prueba (reservado)** antes → después |
|---|---|---|
| Detección de la preferencia | 100 % → 100 % | 97 % → 97 % |
| Polaridad correcta | 64 % → 86 % | 52 % → **62 %** |
| Atribución correcta (a quién se refiere) | 80 % → 91 % | 79 % → **86 %** |
| Frase completamente correcta | 58 % → 84 % | 44 % → **56 %** |
| Falsos positivos en frases trampa ↓ | 18 % → 18 % | 50 % → 50 % |

**Lectura honesta.** Encontrar el tema funciona muy bien. Entender la actitud funciona bien con
expresiones habituales («me encanta», «odio», «no tengo»), pero falla con frases hechas («me pillaría»,
«qué pereza», «no paro de ponerla»), con la ironía («sí, claro, me encantan las colas 🙄») y con palabras
polisémicas («me he gastado una pasta»). La distancia entre desarrollo (84 %) y prueba (56 %) es el
sobreajuste típico de las reglas escritas a mano. Por eso:

1. Cada evidencia es trazable hasta su frase y su segundo de audio, y la curación manual corrige lo que falle.
2. La clasificación final exige afirmaciones en primera persona o varias menciones en días distintos, de
   modo que un error aislado no basta para convertir algo en «confirmado».
3. El siguiente paso de la hoja de ruta es un modelo de lenguaje local sobre los fragmentos candidatos,
   medido con este mismo conjunto reservado.

`tests/test_evaluacion.py` fija umbrales sobre el conjunto de desarrollo, así que una regla nueva que
estropee lo que ya funcionaba hace fallar los tests.

### Pruebas automáticas

```bash
make comprobar   # ruff + mypy + 53 tests con cobertura (79 %) + evaluación; no descarga modelos
```

- **Unitarias:** parser (iOS/Android), léxico y entidades, polaridad y atribución, agregación, puntuación,
  combinaciones, perfiles, WER y redacción de datos personales.
- **Basadas en propiedades (Hypothesis):** cientos de entradas generadas al azar comprueban invariantes:
  - el parser recupera emisor y texto de cualquier conversación, también con mensajes de varias líneas;
  - la redacción nunca deja un teléfono o un correo y es idempotente;
  - la distancia de edición cumple las propiedades de una métrica;
  - las combinaciones de regalos son mínimas, no se repiten y caben en el presupuesto.
- **Compatibilidad de la caché:** un ajuste nuevo con su valor por defecto no invalida las transcripciones
  ya hechas.
- **Transcripción con un Whisper simulado:** caché, reanudación, fallos, idioma forzado, marcas de revisión
  y permiso.
- **Extremo a extremo:** la demo completa por la línea de comandos. Se comprueba que el informe no contiene
  la dirección, el teléfono ni el correo que se meten en el chat, que el perfume de un tercero no se atribuye
  a la persona y que `purgar` borra todo lo procesado.
- **Integración continua:** GitHub Actions en Ubuntu y macOS con Python 3.11 y 3.12, con lint, tipos,
  cobertura mínima del 75 %, demo, evaluación publicada en el resumen de cada ejecución y comprobación de que
  la wheel se instala y funciona en un entorno limpio.

Lo que no se prueba en CI es la parte que necesita hardware o modelos reales (Apple Vision y la descarga de
Whisper): esa parte se mide con `susurro benchmark`.

## Ingeniería

| Práctica | Cómo se aplica |
|---|---|
| **Decisiones documentadas** | [Registro de decisiones de arquitectura](docs/adr/) (ADR): contexto, alternativas descartadas y consecuencias de cada decisión importante. |
| **Calidad medida, no supuesta** | Benchmark reproducible para elegir el modelo y conjunto de evaluación reservado para el extractor. Los umbrales de regresión hacen fallar la CI si algo empeora. |
| **Pirámide de tests** | Unitarios, basados en propiedades, con dobles de prueba (Whisper simulado) y extremo a extremo por la CLI. |
| **Análisis estático** | `ruff` (estilo, errores comunes, imports, modernización) y `mypy` con `check_untyped_defs`. |
| **Hooks de pre-commit** | Lint, tipos, YAML/TOML, claves privadas y un hook propio que **impide añadir datos privados** aunque se fuerce con `git add -f`. |
| **CI/CD** | Matriz de sistemas y versiones, cancelación de ejecuciones obsoletas, permisos mínimos y un flujo de *release* que publica la versión etiquetada con el paquete y sus notas. Ese flujo comprueba antes que la etiqueta coincide con la versión. |
| **Versionado** | SemVer con la versión en un único sitio (`susurro/__init__.py`), [CHANGELOG](CHANGELOG.md) en formato Keep a Changelog y Conventional Commits. |
| **Mantenimiento** | Dependabot mensual, plantillas de incidencias y de PR con la comprobación de privacidad, [guía de contribución](CONTRIBUTING.md) y [política de seguridad](SECURITY.md). |
| **Diseño** | Módulos de responsabilidad única que se comunican con JSON. Lo variable va en perfiles declarativos (estrategia por configuración) y la caché es idempotente, por contenido. |

## Decisiones de diseño

Resumen de preguntas frecuentes. El razonamiento completo, con las alternativas descartadas, está en
[`docs/adr/`](docs/adr/).

<details>
<summary><b>¿Por qué todo en local y no una API en la nube?</b></summary>

Son conversaciones y grabaciones privadas de terceros. Enviarlas a un servicio externo exigiría el
consentimiento de esas personas y un encargado de tratamiento (RGPD). En local el problema desaparece. El
coste es la velocidad en CPU, y se compensa con caché, reanudación y la elección de modelo medida en el
benchmark.
</details>

<details>
<summary><b>¿Por qué reglas y no un modelo de lenguaje para extraer gustos?</b></summary>

Para la primera versión las reglas tienen ventajas que importan aquí:

- Cada resultado se puede explicar («coincide con *me encanta* en esta frase»).
- No se inventan gustos que no aparecen en el chat.
- Son deterministas y testeables.
- Funcionan sin GPU en milisegundos.

Su límite está medido arriba (56 % de frases completamente correctas en el conjunto reservado). La
arquitectura deja el extractor como pieza intercambiable: un LLM local podría sustituirlo o validar sus
candidatos y compararse con el mismo conjunto de evaluación.
</details>

<details>
<summary><b>¿Por qué Faster-Whisper y por qué <code>large-v3</code> por defecto?</b></summary>

Faster-Whisper (CTranslate2) ejecuta Whisper hasta 4 veces más rápido que la implementación original (según sus autores) y con
int8 cabe en 16 GB sin GPU. El modelo por defecto sale del benchmark: `large-v3` con idioma fijo y respaldo
da la misma transcripción que detectando el idioma, pero un 17 % más rápido. Turbo es 2,4 veces más rápido,
pero cambia 1 de cada 8 palabras, y en notas de voz con nombres propios eso pesa más que la velocidad.
</details>

<details>
<summary><b>¿Cómo se evita repetir trabajo y perder progreso?</b></summary>

La caché es por SHA-256 del audio más la configuración que afecta al resultado: renombrar un archivo no
invalida nada y cambiar el modelo sí. El estado se guarda después de cada audio y los fallos se registran
en `fallidos.jsonl` sin detener el lote, así que se puede interrumpir con Ctrl+C y volver a lanzar.
</details>

<details>
<summary><b>¿Por qué perfiles en TOML?</b></summary>

Separan el *qué buscar* del *cómo buscar*: prioridades, combinaciones, secciones, léxico y entidades se
cambian sin tocar el código. El perfil «regalo» es un ejemplo; uno de «agenda» o «resumen» reutilizaría el
parser, la transcripción y la trazabilidad.
</details>

<details>
<summary><b>¿Qué garantías de privacidad hay, más allá de «es local»?</b></summary>

- Hay que activar el permiso de forma explícita y solo se procesan los emisores autorizados.
- Los stickers y las fotos personales se excluyen.
- Los fragmentos pasan por un redactor de datos personales, y hay un test extremo a extremo que lo
  comprueba.
- Los datos privados están en `.gitignore`.
- `susurro purgar` lo borra todo.
- El perfil no hace análisis sentimental ni psicológico.
</details>

## Privacidad y uso responsable

Esta herramienta procesa conversaciones y grabaciones de otras personas. Está pensada para **chats en los
que participas** y para un **uso personal**.

- **Todo es local.** La única conexión de red es la descarga inicial del modelo desde Hugging Face.
- **Permiso obligatorio.** `permiso_audios` debe activarse expresamente y solo se procesan los
  `emisores_autorizados`.
- **Minimización.** Los stickers no se procesan, las fotos con personas sin relación con el tema se
  excluyen y, de lo pertinente, solo se guarda el texto. Los fragmentos de los informes pasan por un
  redactor que elimina direcciones, teléfonos, correos y enlaces.
- **Sin análisis sentimental ni psicológico.** El perfil incluido recoge gustos, no emociones ni relaciones.
- **Nada personal al repositorio.** `data/`, `output/`, `config/local.toml` y `config/curacion.json` están en
  `.gitignore`. `susurro purgar` lo borra todo.
- **No compartas los resultados.** Publicar o difundir transcripciones o informes de otra persona puede
  vulnerar su privacidad y la normativa de protección de datos (RGPD).
- **No es una herramienta de vigilancia.** No la uses para controlar ni monitorizar a nadie.

## Limitaciones

- WhatsApp solo incluye en el ZIP parte de los adjuntos; el resto aparece como «omitido» y no se puede recuperar.
- La extracción es por reglas y en español: es transparente y rápida, pero no capta la ironía. Por eso existe
  la curación manual.
- El OCR usa Apple Vision (solo macOS). En otros sistemas se usa únicamente el pie de foto.
- En CPU, Whisper es lento con muchos audios cortos (cada nota paga una ventana de 30 s). Consulta
  `susurro benchmark` y las opciones de `[transcripcion]`.
- faster-whisper 1.2.x usa un argumento de PyAV que se eliminó en PyAV 15; `susurro/audio.py` decodifica por su
  cuenta para evitarlo.

## Hoja de ruta

- [ ] Extracción semántica con un modelo de lenguaje local (Ollama) sobre los fragmentos candidatos.
- [ ] Panel web local para revisar evidencias con un clic y escuchar el segundo exacto del audio.
- [ ] Buscador de notas de voz y perfiles nuevos («agenda» con exportación `.ics`, «resumen de grupo»).
- [ ] OCR multiplataforma (Tesseract / RapidOCR) y léxicos en otros idiomas.

## Licencia

[Apache-2.0](LICENSE). Ver también [NOTICE](NOTICE). Proyecto independiente, sin relación con WhatsApp ni con Meta.
