PYTHON ?= python3
VENV := .venv/bin/python

.PHONY: setup run run-mock eval test

setup:
	$(PYTHON) -m venv .venv
	$(VENV) -m pip install -q -r requirements.txt
	test -f .env || cp .env.example .env

run:
	$(VENV) run.py
	$(VENV) eval.py results/live

run-mock:
	$(VENV) run.py --replay
	$(VENV) eval.py results/replay

eval:
	$(VENV) eval.py results/live

test:
	$(VENV) -m pytest -q
