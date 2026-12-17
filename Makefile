PY = .venv/bin/python
PYTHON ?= python3
.PHONY: setup data build test browser benchmark app audit report reproduce
setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r requirements.txt
data:
	$(PY) download.py
build:
	$(PY) build.py
test:
	$(PY) -m pytest -q
browser:
	INSIGHT_BROWSER=1 $(PY) -m pytest tests/test_app.py -q
benchmark:
	$(PY) benchmark.py
audit:
	$(PY) audit.py
app:
	$(PY) app.py
report:
	$(PY) paper.py
reproduce:
	$(MAKE) data build benchmark audit test report

.PHONY: pages test-pages
pages:
	$(PY) pages.py
test-pages: pages
	TEST_PAGES=1 $(PY) -m pytest -q tests/test_pages.py
