.PHONY: install test run sim dashboard

install:
	python3 -m pip install -r requirements.txt

test:
	python3 -m pytest -q

run:
	python3 -m backend

sim:
	python3 -m simulator --scenario canopy-patrol --ticks 40

dashboard:
	@echo "Start the API with 'make run', then open http://127.0.0.1:8000"
