PYTHON ?= python3
GOLDEN ?= examples/golden

.PHONY: test validate scan rules rules-check check hooks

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

check: test validate scan rules-check ## everything a commit must pass

hooks: ## point git at .githooks so check runs before each commit
	git config core.hooksPath .githooks
	@echo "core.hooksPath = .githooks"
