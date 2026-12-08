# Cómo contribuir

Gracias por el interés. Antes de nada: **nunca incluyas datos reales** (chats, audios, transcripciones,
capturas o informes) en una incidencia, un pull request o un test. Usa frases inventadas como las de
`ejemplos/demo/` y `evaluacion/`.

## Entorno

```bash
python3.12 -m venv .venv && source .venv/bin/activate
make instalar      # pip install -e ".[dev]" + hooks de pre-commit
make comprobar     # lint, tipos, tests con cobertura y evaluación (lo mismo que la CI)
```

Sin `make`: `pip install -e ".[dev]" && pre-commit install`, y luego `ruff check`, `mypy` y `pytest --cov`.

## Flujo de trabajo

1. Crea una rama desde `main`: `feat/…`, `fix/…`, `docs/…`.
2. Haz commits pequeños con mensajes del estilo [Conventional Commits](https://www.conventionalcommits.org/es/)
   (`feat: …`, `fix: …`, `docs: …`, `test: …`, `ci: …`).
3. Añade o actualiza tests. Si cambias el extractor, ejecuta `susurro evaluar` y pon en el PR las cifras de
   antes y de después.
4. Actualiza `CHANGELOG.md` en la sección «Sin publicar».
5. Si la decisión afecta a la arquitectura, escribe una ADR en `docs/adr/` a partir de la plantilla.

## Reglas del extractor

- **Etiqueta según lo que la frase significa**, no según lo que el sistema sabe detectar.
- **No ajustes reglas mirando los fallos de `evaluacion/frases_prueba.tsv`.** Ese conjunto está reservado
  para medir si las mejoras generalizan. Usa `frases_etiquetadas.tsv` para desarrollar.
- Cada regla nueva debe venir con al menos una frase trampa que **no** deba activarla.

## Estilo

- Python ≥ 3.11 con anotaciones de tipo. `ruff` y `mypy` deben pasar sin avisos.
- Código, comentarios y documentación en español. El resumen en inglés del README se mantiene.
- Sin dependencias nuevas que envíen datos fuera del equipo (ADR-0001).

## Versiones

Versionado semántico. La versión vive solo en `susurro/__init__.py`. Para publicar una versión:

1. Actualiza la versión y el `CHANGELOG.md`.
2. Crea la etiqueta `vX.Y.Z`.
3. El flujo `release.yml` construye el paquete y crea la *release* con las notas del registro de cambios.
