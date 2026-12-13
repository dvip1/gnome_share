.PHONY: build test
build:
	bash packaging/build.sh

test:
	PYTHONPATH=src python3 -m unittest discover -s tests

.PHONY: integration
integration: build
	podman build --build-arg RPM="$$(rpmspec -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' packaging/gnome-share.spec)" -f packaging/lab/Containerfile -t localhost/gnome-share-test:45 dist
	bash packaging/lab/test.sh localhost/gnome-share-test:45
