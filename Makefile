PYTHON ?= python3
VENV := .venv/bin/python

.PHONY: setup run run-mock eval test holdout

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

holdout:

	$(VENV) run.py --notes data/holdout_notes.json --output results/holdout

	$(VENV) eval.py results/holdout --notes data/holdout_notes.json --gold eval/expected_holdout.json
