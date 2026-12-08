# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). El proyecto sigue
[versionado semántico](https://semver.org/lang/es/).

## [Sin publicar]

## [1.2.0] - 2026-12-08

### Añadido
- `susurro evaluar`: precisión, exhaustividad y F1 del extractor con frases etiquetadas a mano, con un
  conjunto de desarrollo y otro de prueba reservado.
- Pruebas basadas en propiedades con Hypothesis para el parser, la redacción de datos personales, las
  métricas y las combinaciones de regalos.
- Pruebas extremo a extremo de la demo y de `purgar`, y prueba de compatibilidad de la clave de caché.
- Comprobación de tipos con mypy, lint con ruff, cobertura mínima en CI y hooks de pre-commit.
- Registro de decisiones de arquitectura (`docs/adr/`), `CONTRIBUTING.md`, `SECURITY.md`, plantillas de
  incidencias y de pull request, Dependabot y `Makefile`.
- `susurro --version`. La versión se define en un único sitio (`susurro/__init__.py`).

### Cambiado
- Polaridad: las preguntas se tratan como neutras. Se reconocen «no los soporto», «nunca me ha gustado»,
  «me encantaría», «prefiero», «soy fan» y «le encanta».
- Atribución: una valoración de la persona objetivo cuenta como suya aunque no use la primera persona.
- Modo de idioma por defecto: `fijo_con_respaldo`, elegido por el benchmark.

## [1.1.0] - 2026-12-08

### Añadido
- Perfiles de análisis declarativos (`perfiles/`) con prioridades, combinaciones, secciones, léxico y
  entidades.
- Modos de idioma, refinado selectivo con un segundo modelo e inferencia por lotes.
- `susurro benchmark` (RTF y WER) y demo con datos inventados.
- Licencia Apache-2.0, empaquetado con `pyproject.toml` y CI en GitHub Actions.

### Cambiado
- El paquete pasa a llamarse `susurro`. Los nombres privados salen de la configuración pública y van a
  `config/local.toml`.

## [1.0.0] - 2026-12-05

### Añadido
- Parser de exportaciones de iOS y Android, inventario multimedia con contexto y transcripción con
  Faster-Whisper (caché, reanudación, control de calidad y registro de fallos).
- OCR y detección de caras locales, extracción de evidencias con cinco niveles de certeza, propuestas de
  regalo e informes en JSON y Markdown.

Las versiones 1.0.0 y 1.1.0 son anteriores al repositorio público y no tienen etiqueta propia.

[Sin publicar]: https://github.com/revyalo/susurro/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/revyalo/susurro/releases/tag/v1.2.0
