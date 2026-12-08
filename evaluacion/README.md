# Evaluación del extractor

Frases **inventadas** y etiquetadas a mano para medir el extractor de gustos (`susurro/extractor.py`).

| Archivo | Uso |
|---|---|
| `frases_etiquetadas.tsv` | Conjunto de **desarrollo**: se puede mirar y usar para mejorar las reglas. |
| `frases_prueba.tsv` | Conjunto de **prueba** reservado: se escribió antes de mejorar las reglas y no se usa para ajustarlas. |

Cada fila indica quién habla (`O` = la persona objetivo, `X` = la otra), la preferencia esperada, la
polaridad, la atribución, la dificultad y la frase. Una preferencia con `!` delante es una **trampa**: no
debe detectarse («ahora leo tu mensaje» no indica que le guste la lectura).

```bash
susurro evaluar                      # desarrollo, informe en Markdown con todos los fallos
susurro evaluar --conjunto prueba    # reservado
susurro evaluar --conjunto mi.tsv --salida informe.md
```

Reglas para que la cifra signifique algo:

1. Etiquetar según lo que la frase **significa**, no según lo que el sistema sabe detectar.
2. No mover frases de prueba a desarrollo ni ajustar reglas mirando sus fallos. Si se usan, hay que
   escribir un conjunto de prueba nuevo.
3. Las preguntas («¿te gusta…?») se etiquetan como `neutra`.

Los resultados están en el README principal (sección *Calidad y evaluación*).
