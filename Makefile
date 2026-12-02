.PHONY: check sums

SHA256 := $(shell command -v sha256sum >/dev/null 2>&1 && echo sha256sum || echo 'shasum -a 256')

check:
	python3 -I scripts/check_accepted_protected.py
	./scripts/check.sh
	./scripts/check_conform.sh

sums:
	cd schemas && $(SHA256) -- *.schema.json > SHA256SUMS
