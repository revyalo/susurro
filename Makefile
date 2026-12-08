# Atajos de desarrollo. `make` sin argumentos muestra la ayuda.
PY ?= python

.PHONY: ayuda instalar lint tipos test evaluar demo comprobar paquete limpiar

ayuda:  ## Muestra esta ayuda
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

instalar:  ## Instala el paquete en modo editable con las herramientas de desarrollo y los hooks
	$(PY) -m pip install -e ".[dev]"
	pre-commit install

lint:  ## Estilo y errores comunes (ruff)
	ruff check susurro tests

tipos:  ## Comprobación estática de tipos (mypy)
	mypy

test:  ## Tests con cobertura
	pytest -q --cov --cov-report=term-missing:skip-covered --cov-fail-under=75

evaluar:  ## Calidad del extractor en ambos conjuntos
	susurro evaluar | sed -n '5,13p'
	susurro evaluar --conjunto prueba | sed -n '5,13p'

demo:  ## Analiza el chat inventado de ejemplos/demo
	susurro --config ejemplos/demo/config/config.toml analizar

comprobar: lint tipos test evaluar  ## Todo lo que ejecuta la CI

paquete:  ## Construye sdist y wheel en dist/
	$(PY) -m build

limpiar:  ## Borra artefactos de compilación y cachés de herramientas
	rm -rf build dist *.egg-info .coverage htmlcov .pytest_cache .mypy_cache .ruff_cache .hypothesis
