.PHONY: setup run validate mutate report

PY=python

setup:
	$(PY) -m pip install -e .
	$(PY) -m pip install "harbor==0.25.*"

run:
	clickforge run --count 5

validate:
	clickforge validate

mutate:
	clickforge mutate

report:
	clickforge report
