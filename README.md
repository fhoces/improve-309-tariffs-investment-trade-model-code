# Improvement of "Tariffs, Investment, and the Missing Trade Collapse" (Ferrante, Prestipino, Raffo and Waugh)

NBER Working Paper 35630, August 2026.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

**Level since 31 December 2026.** The study as published: 2 of 6. With this improvement: 4 of 6. The level with this improvement went from 3 to 4: the program runs from public data to the end and misses the printed numbers, which is level 4. See the note of that date at the end of the report.

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, of the paper's one-sector two-country model (Section 3, Appendix D.1, Table 1), the fitting of the tariff, investment
and exchange-rate shocks of Section 6, and the decomposition of imports of Figure 10. Two parameter values are not printed in the paper and
are set to round values; the macroeconomic series are public stand-ins for the commercial series the paper names. The code does not
reproduce the paper's numbers. Everything is in `improved/`. It holds none of the authors' materials and no input data.

## Where to get the original materials

- **The paper**: https://www.nber.org/papers/w35630. The authors published no code and no data for it. Section 2 of the report lists the
  places searched.
- **Tariff rates by end use** (public; not named by the paper): the quarterly files `consumption_goods_quarterly.csv`,
  `intermediate_goods_quarterly.csv` and `capital_goods_quarterly.csv` in `data-output/` of https://github.com/tradewartracker/trade-by-enduse,
  commit 06bb7757 (10 August 2026). The same commit holds the copy of the UN file `HS2012-17-BEC5 -- 08 Nov 2018.xlsx` (in `data/`) used for
  the Census build.
- **Census customs data by product** (public, free API key): monthly imports and calculated duties at the six-digit level, 2024-10 to 2026-03,
  from https://api.census.gov/data/timeseries/intltrade/imports/hs (the exact requests are in `improved/inputs/SOURCES.tsv`).
- **HS 2022 to HS 2017 table** (public): https://unstats.un.org/unsd/classifications/Econ/tables/HS2022toHS2017ConversionAndCorrelationTables.xlsx.
- **Investment and the dollar** (public, ALFRED, vintage of 1 August 2026): series Y033RX1Q020SBEA, Y001RX1Q020SBEA, CBIC1 and RTWEXBGS at
  https://alfred.stlouisfed.org. They stand in for the Haver Analytics series of the paper's Appendix A (commercial).

## Running

Python 3.11 with numpy, scipy, pandas and openpyxl. From `improved/`:

    python3 code/fetch_inputs.py inputs        # downloads every input; the Census key is read from the file named by CENSUS_KEY_FILE
    python3 code/run_all.py inputs             # model, shock fitting, decomposition; writes out/
    python3 test/run_tests.py inputs out       # 26 tests; writes out/checks.txt
    python3 test/side_checks.py inputs out     # comparisons with numbers the paper states in words
    python3 code/diagnostics.py inputs out     # the first version, the alternatives and the grid over the two missing values
