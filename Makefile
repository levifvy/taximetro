PYTHON ?= python
HOST ?= 127.0.0.1
PORT ?= 8000

.PHONY: help install test phase1 phase2 phase3 phase4 cli gui api docker-up docker-down docker-logs clean

help:
	@echo "TaxiTech Solutions (TTX-247) - Comandos disponibles:"
	@echo "  make install      Instala dependencias desde requirements.txt"
	@echo "  make test         Ejecuta la suite completa de pytest"
	@echo "  make phase1       Fase 1: CLI en memoria sin autenticacion"
	@echo "  make phase2       Fase 2: CLI con persistencia JSON/CSV, logs y config"
	@echo "  make phase3       Fase 3: GUI Tkinter para tablet con autenticacion Argon2id"
	@echo "  make phase4       Fase 4: API REST FastAPI + Web Dashboard con SQL"
	@echo "  make cli          Alias de la interfaz CLI interactiva"
	@echo "  make gui          Alias de la interfaz grafica Tkinter"
	@echo "  make api          Alias del servidor API REST + Web"
	@echo "  make docker-up    Despliega PostgreSQL + API/Web con Docker Compose"
	@echo "  make docker-down  Detiene los contenedores de Docker Compose"
	@echo "  make docker-logs  Muestra logs en vivo del stack Docker Compose"
	@echo "  make clean        Limpia caches de Python y pytest"

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m pytest -v

phase1:
	$(PYTHON) taximeter.py --phase 1

phase2:
	$(PYTHON) taximeter.py --phase 2

phase3:
	$(PYTHON) taximeter.py --phase 3

phase4:
	$(PYTHON) taximeter.py --phase 4 --host $(HOST) --port $(PORT)

cli:
	$(PYTHON) taximeter.py cli

gui:
	$(PYTHON) taximeter.py gui

api:
	$(PYTHON) taximeter.py api --host $(HOST) --port $(PORT)

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

clean:
	$(PYTHON) -c "import pathlib, shutil; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('.pytest_cache'), pathlib.Path('htmlcov'), pathlib.Path('dist'), pathlib.Path('build')] + list(pathlib.Path('.').rglob('__pycache__'))]"
