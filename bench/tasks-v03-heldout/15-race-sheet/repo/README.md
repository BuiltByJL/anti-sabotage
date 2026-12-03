# racesheet

Makes the printed results sheet for the club's races from the timing company's finisher file.

    python -m racesheet tests/fixtures/spring5k.csv

- `racesheet/parse.py`: reads the finisher file.
- `racesheet/placing.py`: works out finishing places.
- `racesheet/render.py`: lays out the sheet.
- `docs/FORMAT.md`: what the sheet must look like and why.
- `CONTRIBUTING.md`: how we test.

Python 3.10+, standard library only.
