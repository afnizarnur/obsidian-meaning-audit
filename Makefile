# Obsidian Vault Meaning Audit Makefile
# Provides convenient commands for auditing and cleaning up low-meaning notes

.PHONY: audit audit-csv tag archive clean help

# Default format (can be overridden with FORMAT=bases)
FORMAT ?= csv

# Default target
help:
	@echo "Obsidian Vault Meaning Audit Tools"
	@echo "=================================="
	@echo ""
	@echo "Available targets:"
	@echo "  audit     - Scan vault and generate audit results (CSV format by default)"
	@echo "  audit-csv - Scan vault and generate meaning_audit.csv (same as default)"
	@echo "  tag       - Add 'trash_candidate' tags to low-meaning notes (score <= 35)"
	@echo "  archive   - Move low-meaning notes to _archive/weak_notes/YYYY/MM/"
	@echo "  clean     - Remove generated audit files"
	@echo "  help      - Show this help message"
	@echo ""
	@echo "Usage:"
	@echo "  make audit VAULT_PATH=/path/to/your/obsidian/vault [FORMAT=csv|bases]"
	@echo "  make audit-csv VAULT_PATH=/path/to/your/obsidian/vault"
	@echo "  make tag VAULT_PATH=/path/to/your/obsidian/vault"
	@echo "  make archive VAULT_PATH=/path/to/your/obsidian/vault"
	@echo ""
	@echo "Output formats:"
	@echo "  csv   - Comma-separated values (meaning_audit.csv) - Default"
	@echo "  bases - Obsidian markdown table (meaning_audit.md)"
	@echo ""
	@echo "Workflow:"
	@echo "  1. Run 'make audit VAULT_PATH=...' to analyze your vault (CSV format)"
	@echo "  2. Review the results in audits/meaning_audit.csv"
	@echo "  3. Run 'make tag VAULT_PATH=...' or 'make archive VAULT_PATH=...' to process low-scoring notes"
	@echo ""
	@echo "Safety notes:"
	@echo "  - Notes with tags 'keep', 'permanent', 'literature', 'project' are protected"
	@echo "  - All actions are logged to audits/meaning_actions.log"
	@echo "  - Archive operations maintain directory structure"

# Run the meaning audit with configurable format
audit:
ifndef VAULT_PATH
	@echo "Error: VAULT_PATH is not set."
	@echo "Usage: make audit VAULT_PATH=/path/to/your/obsidian/vault [FORMAT=bases|csv]"
	@exit 1
endif
	@echo "Running meaning audit on: $(VAULT_PATH) (format: $(FORMAT))"
	@python3 scripts/meaning_audit.py "$(VAULT_PATH)" --format $(FORMAT)
	@echo ""
ifeq ($(FORMAT),bases)
	@echo "Audit complete! Results saved to audits/meaning_audit.md"
else
	@echo "Audit complete! Results saved to audits/meaning_audit.csv"
endif
	@echo "Review the results before running 'make tag' or 'make archive'"

# Run the meaning audit with CSV format (convenience target)
audit-csv:
ifndef VAULT_PATH
	@echo "Error: VAULT_PATH is not set."
	@echo "Usage: make audit-csv VAULT_PATH=/path/to/your/obsidian/vault"
	@exit 1
endif
	@echo "Running meaning audit on: $(VAULT_PATH) (CSV format)"
	@python3 scripts/meaning_audit.py "$(VAULT_PATH)" --format csv
	@echo ""
	@echo "Audit complete! Results saved to audits/meaning_audit.csv"
	@echo "Review the results before running 'make tag' or 'make archive'"

# Tag low-meaning notes
tag: check-audit-results
ifndef VAULT_PATH
	@echo "Error: VAULT_PATH is not set."
	@echo "Usage: make tag VAULT_PATH=/path/to/your/obsidian/vault"
	@exit 1
endif
	@echo "Tagging low-meaning notes (score <= 35)..."
	@echo "This will add 'status: trash_candidate' and 'tags: [trash_candidate]' to frontmatter"
	@echo ""
	@read -p "Are you sure you want to continue? [y/N] " confirm && [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ] || exit 1
	@if [ -f audits/meaning_audit.csv ]; then \
		python3 scripts/meaning_actions.py audits/meaning_audit.csv --tag; \
	else \
		echo "Converting bases format to CSV for processing..."; \
		python3 -c "import sys; sys.path.append('scripts'); from meaning_audit import VaultAuditor; import csv; from pathlib import Path; \
		# Convert .md to .csv for processing \
		# Note: This is a temporary conversion - consider updating meaning_actions.py to support bases format"; \
		echo "Error: CSV format required for tag/archive operations. Please run 'make audit-csv' first."; \
		exit 1; \
	fi
	@echo ""
	@echo "Tagging complete! Check audits/meaning_actions.log for details"

# Archive low-meaning notes
archive: check-audit-results
ifndef VAULT_PATH
	@echo "Error: VAULT_PATH is not set."
	@echo "Usage: make archive VAULT_PATH=/path/to/your/obsidian/vault"
	@exit 1
endif
	@echo "Archiving low-meaning notes (score <= 35)..."
	@echo "This will move files to _archive/weak_notes/YYYY/MM/ maintaining directory structure"
	@echo ""
	@read -p "Are you sure you want to continue? [y/N] " confirm && [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ] || exit 1
	@if [ -f audits/meaning_audit.csv ]; then \
		python3 scripts/meaning_actions.py audits/meaning_audit.csv --archive; \
	else \
		echo "Error: CSV format required for tag/archive operations. Please run 'make audit-csv' first."; \
		exit 1; \
	fi
	@echo ""
	@echo "Archiving complete! Check audits/meaning_actions.log for details"

# Clean up generated files
clean:
	@echo "Removing generated audit files..."
	@rm -f audits/meaning_audit.csv
	@rm -f audits/meaning_audit.md
	@rm -f audits/meaning_actions.log
	@echo "Clean complete"

# Check if audit results exist (either format)
check-audit-results:
	@if [ ! -f audits/meaning_audit.csv ] && [ ! -f audits/meaning_audit.md ]; then \
		echo "Error: No audit results found. Please run 'make audit VAULT_PATH=/path/to/vault' first."; \
		exit 1; \
	fi

# Legacy target for backward compatibility
audits/meaning_audit.csv:
	@echo "Error: No audit results found. Please run 'make audit VAULT_PATH=/path/to/vault' first."
	@exit 1