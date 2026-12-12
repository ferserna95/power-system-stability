# Losing Spin — paper

**Losing Spin: Measuring the Decline of Synchronous Inertia in Colombia's Power System and Its Cost in Transient Stability Margin**
Fernando Serna, December 2026 (preprint). DOI: [10.5281/zenodo.25108714](https://doi.org/10.5281/zenodo.25108714)

- [`Losing_Spin_Serna_2026.pdf`](Losing_Spin_Serna_2026.pdf): the paper
- [`losing_spin.tex`](losing_spin.tex) and [`figs/`](figs): LaTeX source
- Blog post on DEV: [Colombia's grid lost 10% of its midday inertia as solar doubled](https://dev.to/ferserna95/colombias-grid-lost-10-of-its-midday-inertia-as-solar-doubled-i-measured-it-with-python-1bd1)
- [`make_paper_figs.py`](make_paper_figs.py): regenerates every figure and statistic in the paper

```bash
pip install -e ".[dev]"
cd paper
PYTHONPATH=../src python make_paper_figs.py ..   # figures + stats.json
pdflatex losing_spin.tex && pdflatex losing_spin.tex
```
