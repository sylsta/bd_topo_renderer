PLUGINNAME = $(shell basename $(PWD))
VERSION    = $(shell sed -n 's/version=//p' metadata.txt | head -1 | tr -d ' ')
ZIPFILE    = /tmp/$(PLUGINNAME).$(VERSION).zip

.PHONY: help clean flake pylint pep8 i18n zip

help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "  pep8     Check Python code style with pep8"
	@echo "  pylint   Check Python code with pylint"
	@echo "  flake    Check Python code with flake8"
	@echo "  i18n     Compile translation files (.ts -> .qm)"
	@echo "  clean    Remove __pycache__ and .pyc files"
	@echo "  zip      Build distributable zip package"

pep8:
	@pep8 --config=pep8 *.py gui/*.py logic/*.py toolbelt/*.py

pylint:
	@pylint --disable=C0103,C0415,E0401,R0903,W0201 *.py gui/*.py logic/*.py toolbelt/*.py

flake:
	@flake8 *.py gui/*.py logic/*.py toolbelt/*.py

i18n:
	@echo "Compiling translation files..."
	@lrelease resources/i18n/plugin_translation_fr.ts -qm resources/i18n/plugin_translation_fr.qm
	@lrelease resources/i18n/plugin_translation_en.ts -qm resources/i18n/plugin_translation_en.qm
	@echo "Done."

clean:
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -name "*.pyc" -delete 2>/dev/null || true
	@echo "Cleaned."

zip: clean
	rm -f $(ZIPFILE)
	cd ..; zip -9r $(ZIPFILE) $(PLUGINNAME) \
		-x "*.zip" \
		-x "*.yml" \
		-x "*.yaml" \
		-x "*.git/*" \
		-x "*.idea/*" \
		-x "*.gitignore" \
		-x "*__pycache__/*" \
		-x "*.pyc" \
		-x "*docs/*" \
		-x "*i18n/*.ts" \
		-x "*Makefile" \
		-x "*README.md" \
		-x "*CHANGELOG.md" \
		-x "*LICENSE"
	@echo "Package built: $(ZIPFILE)"
