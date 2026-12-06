PYTHON ?= python3
GOLDEN ?= examples/golden
PROFILE ?= $(GOLDEN)
DIST ?= dist

.PHONY: test validate scan rules rules-check graph services card check hooks

test: ## run the unit suite
	$(PYTHON) -m unittest discover -s tests

validate: ## validate every record in the golden example
	$(PYTHON) tools/validate.py $(GOLDEN)

scan: ## PII tripwire over tracked files
	$(PYTHON) tools/pii_scan.py

rules: ## regenerate the rules card and the schema doc block
	$(PYTHON) tools/rules_card.py --write

rules-check: ## fail when either copy of the rules is stale
	$(PYTHON) tools/rules_card.py --check

graph: ## render the capability graph as self-contained HTML
	$(PYTHON) tools/graph.py $(PROFILE) --out $(DIST)/map.html

services: ## render the service menu as self-contained HTML and PNG
	$(PYTHON) tools/service_map.py $(PROFILE) --out $(DIST)/services.html --png $(DIST)/services.png

card: ## render the same tree as a share image: name and promise only
	$(PYTHON) tools/service_map.py $(PROFILE) --brief --out $(DIST)/service-card.html --png $(DIST)/service-card.png

check: test validate scan rules-check ## everything a commit must pass

hooks: ## point git at .githooks so check runs before each commit
	git config core.hooksPath .githooks
	@echo "core.hooksPath = .githooks"
