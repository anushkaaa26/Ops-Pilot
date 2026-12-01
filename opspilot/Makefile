.PHONY: install data test lint eval run ui

install:
	pip install -e ".[dev]"
	python -m spacy download en_core_web_sm

data:
	python data/generate_synthetic_data.py

test:
	pytest -v --cov=src/opspilot

lint:
	ruff check src/ tests/

eval:
	python -m opspilot.eval.run_all

run:
	uvicorn opspilot.api.main:app --reload --port 8000

ui:
	streamlit run dashboard/app.py
