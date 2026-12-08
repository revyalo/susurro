# ADR-0003: Extracción por reglas trazables, medida con un conjunto de prueba reservado

- **Estado:** Aceptada
- **Fecha:** 2026-12-04 (evaluación añadida el 2026-12-08)

## Contexto
Hay que convertir miles de mensajes y transcripciones en evidencias: qué gusta, qué se rechaza, qué se
quiere o ya se tiene, y a quién se refiere. Quien usa la herramienta tiene que poder fiarse de cada
conclusión y comprobarla.

## Decisión
La extracción es por reglas:
- léxico por categoría;
- diccionario de entidades con coincidencia exacta y difusa;
- expresiones de polaridad;
- reglas de atribución.

Cada evidencia guarda la frase, la fecha, el emisor y el segundo de audio. La calidad se mide con
`susurro evaluar` sobre dos conjuntos de frases etiquetadas a mano: uno de desarrollo y otro de prueba,
reservado y escrito antes de ajustar las reglas.

## Alternativas consideradas
- **Modelo de lenguaje local (Ollama, Qwen, Mistral):** entendería mejor la ironía y las frases hechas,
  pero es más lento en CPU, menos determinista y puede inventar gustos. Queda en la hoja de ruta como
  validador de los candidatos y se medirá con el mismo conjunto reservado.
- **Clasificador entrenado:** no hay datos etiquetados suficientes, y crearlos con chats reales chocaría
  con ADR-0007.

## Consecuencias
- (+) Cada resultado se puede explicar y testear, no se inventa nada y tarda milisegundos.
- (−) Generaliza regular. Las frases completamente correctas suben del 58 % al 84 % en desarrollo, pero
  solo del 44 % al 56 % en el conjunto reservado. Falla con ironía, frases hechas y palabras polisémicas.
- Mitigaciones:
  - curación manual por `id` de evidencia;
  - clasificación que exige primera persona o varias menciones en días distintos;
  - test de regresión con umbrales sobre el conjunto de desarrollo.
