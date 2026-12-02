ifeq ($(OS),Windows_NT)
PYTHON ?= python
VENV_PYTHON := .venv/Scripts/python.exe
else
PYTHON ?= python3
VENV_PYTHON := .venv/bin/python
endif

.PHONY: run setup test

run: setup
	"$(VENV_PYTHON)" -m uvicorn app:app

setup: .venv/.dependencies-installed
	@"$(VENV_PYTHON)" -c "from pathlib import Path; from secrets import token_urlsafe; p = Path('.env'); p.exists() or p.write_text('OPERATOR_TOKEN=' + token_urlsafe(32) + chr(10) + 'TOKEN_HASH_SALT=' + token_urlsafe(32) + chr(10), encoding='utf-8')"

test: .venv/.dependencies-installed
	"$(VENV_PYTHON)" -m pytest -q

$(VENV_PYTHON):
	"$(PYTHON)" -m venv .venv

.venv/.dependencies-installed: requirements.txt requirements-dev.txt $(VENV_PYTHON)
	"$(VENV_PYTHON)" -m pip install -r requirements-dev.txt
	@"$(VENV_PYTHON)" -c "from pathlib import Path; Path('.venv/.dependencies-installed').touch()"
