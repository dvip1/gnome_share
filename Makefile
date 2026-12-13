.PHONY: build test
build:
	bash packaging/build.sh

test:
	PYTHONPATH=src python3 -m unittest discover -s tests
