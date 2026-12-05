PYTHON ?= python3
GOLDEN ?= examples/golden

.PHONY: test validate scan check hooks

test: ## run the unit suite
	$(PYTHON) -m unittest discover -s tests

validate: ## validate every record in the golden example
	$(PYTHON) tools/validate.py $(GOLDEN)

scan: ## PII tripwire over tracked files
	$(PYTHON) tools/pii_scan.py

check: test validate scan ## everything a commit must pass

hooks: ## point git at .githooks so check runs before each commit
	git config core.hooksPath .githooks
	@echo "core.hooksPath = .githooks"
