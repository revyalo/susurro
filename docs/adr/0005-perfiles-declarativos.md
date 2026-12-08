# ADR-0005: Perfiles de análisis declarativos en TOML

- **Estado:** Aceptada
- **Fecha:** 2026-12-07

## Contexto
La primera versión tenía el caso de uso cableado en el código: prioridades, secciones del informe y reglas
de combinación de regalos. Para reutilizar la herramienta con otro objetivo había que modificar varios
módulos.

## Decisión
Lo que es específico del caso de uso vive en una carpeta `perfiles/<nombre>/`:
- `perfil.toml`, con prioridades, reglas de combinación, secciones del informe, y léxico y entidades
  extra;
- un catálogo opcional.

El código solo implementa el *cómo*. El perfil se elige con `[analisis].perfil`.

## Alternativas consideradas
- **Plugins en Python:** más potentes, pero exigen programar y ejecutan código de terceros.
- **YAML:** habría añadido una dependencia. TOML viene en la biblioteca estándar (`tomllib`) desde
  Python 3.11.

## Consecuencias
- (+) Un caso de uso nuevo («agenda», «resumen de grupo») no toca el núcleo, y el perfil se revisa como
  un texto.
- (−) Lo que no se puede expresar de forma declarativa (por ejemplo, una puntuación distinta) sigue
  necesitando código.
