# Contributing

Thanks for your interest in `gridstab`! Contributions of any size are welcome: bug reports, documentation fixes, new test cases or new features from the roadmap.

## Getting started

```bash
git clone https://github.com/ferserna95/power-system-stability.git
cd power-system-stability
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q
```

All tests should pass before you change anything. CI runs the same suite on Python 3.10 and 3.12.

## Where to start

- Issues labeled [`good first issue`](https://github.com/ferserna95/power-system-stability/labels/good%20first%20issue) are scoped for a first contribution.
- Issues labeled [`help wanted`](https://github.com/ferserna95/power-system-stability/labels/help%20wanted) are larger pieces of the roadmap.
- Comment on the issue before starting so work is not duplicated.

## Guidelines

- **Validate against a reference.** This project's value is that results match published benchmarks. New models or cases should come with a test that compares against a textbook or paper value, and the source cited in the test.
- **Keep the classical model transparent.** Prefer clear NumPy/SciPy code over clever optimizations.
- **One topic per pull request**, with a short description of what changed and why.
- Regenerate affected figures with `python scripts/make_figures.py` or `python scripts/colombia_inertia.py` if your change alters results.

## Reporting bugs

Open an issue with the case you ran, the expected vs. actual result, and your Python and NumPy versions.

Contributions in English or Spanish are both fine. ¡Bienvenidas las contribuciones en español!
