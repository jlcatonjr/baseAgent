PYTHON ?= python3
STEM ?= StatelessAITraders
PYTHONPATH := src:$(PYTHONPATH)

.PHONY: sync-from-html sync-from-latex assets pdf-chrome verify test

assets:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m manuscript_pipeline compile-assets --project-root .

sync-from-html:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m manuscript_pipeline sync --project-root . --source html --stem $(STEM)

sync-from-latex:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m manuscript_pipeline sync --project-root . --source latex --stem $(STEM)

pdf-chrome:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m manuscript_pipeline html2pdf dist/$(STEM).html dist/$(STEM).chrome.pdf --via chrome

verify:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m manuscript_pipeline verify dist/$(STEM).html dist/$(STEM).tex

test:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m unittest discover -s tests -v
