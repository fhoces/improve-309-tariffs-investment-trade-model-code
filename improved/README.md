# Code of the improvement

The report is at [../IMPROVEMENT-REPORT.md](../IMPROVEMENT-REPORT.md). Where to get the inputs and how to run: [../README.md](../README.md).

- `code/settings.py`: every value and every open choice as a named switch, with its place in the paper.
- `code/model.py`: the model of Section 3 and Appendix D.1, solved to first order.
- `code/build_series.py`, `code/fetch_inputs.py`: the input series and their download.
- `code/run_all.py`: shock fitting and decomposition. `code/diagnostics.py`: alternatives and grid.
- `test/`: tests and side comparisons (the only place printed numbers of the paper appear).
- `out/`: our results. `log/`: the note frozen before the first run and the record of planted errors.
