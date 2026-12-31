# Improvement report: Tariffs, Investment, and the Missing Trade Collapse

| | |
|---|---|
| Study | Tariffs, Investment, and the Missing Trade Collapse |
| Authors | Francesco Ferrante, Andrea Prestipino, Andrea Raffo and Michael E. Waugh, 2026 |
| Version used | NBER Working Paper 35630, August 2026, https://www.nber.org/papers/w35630 |
| Census score before | 2 of 6: method described in detail (a calibrated open-economy model with tariffs, inventories and an investment boom tied to AI, its data sources in an appendix, shocks backed out from the data); no code or data published |
| Census score after | 4 of 6 since 31 December 2026: the chain runs from public data to the end and misses the printed numbers, which is level 4; the two values that the paper does not print are filled in with round values set before any run. Before that date: 3 of 6: code of the model written from the paper, run end to end from public data; mark "our code of the model; two parameter values and the commercial series not printed" |
| Date | 29 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 9.34 dollars at API list prices: 4.28 for the searches, the code and its checks and 5.06 for the second check and this repository |

## 1. Summary

The authors published no code and no data, and the paper does not print two of its parameter values (the cost of holding foreign bonds and the cost of using capital more intensively). This improvement adds a complete program of the paper's one-sector model, written from its equations, that backs out the shocks from public data and splits imports into the parts due to tariffs, the investment boom and the exchange rate. With round values for the two missing parameters it gives imports 15.5 percent below steady state at the end of 2025 without the investment boom, against about 10 percent in the paper, so it is a working program of the stated method, not a reproduction of the result. A second check corrected two errors of the first version (Section 4); the miss remains.

## 2. What the authors published

The paper (equations in Section 3 and Appendix D.1, parameter values in Table 1, shock design in Section 6, data sources in Appendix A). No code, no data file, no list of the series as used. Searched on 29 December 2026: GitHub (title search, no result; the public repository `tradewartracker/trade-by-enduse` of the Trade War Tracker project, which holds quarterly tariff rates by end use of the kind the paper uses; the paper does not name it), Zenodo (no result), DataCite (no candidate), the NBER page of the paper (refused the script). The census score had already found no code on the Federal Reserve Bank of Minneapolis page and the authors' VoxEU column.

## 3. What was improved

`code/model.py` holds the two-country model of Section 3 and Appendix D.1: households with habits and sticky wages, gross output from value added and materials, capital with adjustment costs, utilization and the investment-efficiency (MEI) shock, sticky domestic prices, dollar pricing of foreign exports to the United States, Armington bundles for consumption, materials and investment with import adjustment costs and tariffs by end use, the inventory block for materials, the Taylor rule and the balance of payments. Each equation carries the number it has in the paper. The model is solved to first order around its steady state.

`code/build_series.py` builds the three series the shocks are fitted to: tariff rates by end use, investment (equipment plus intellectual property, detrended on 2015 to 2019; the change in inventories as a switch) and the real broad dollar. It builds the tariff rates two ways: from the public files of the Trade War Tracker repository, and from raw Census customs data by product following the steps of Appendix A (product codes mapped to 2017 codes, then to the UN end-use classes, duties over values).

`code/run_all.py` feeds in the tariff path as known in early 2025, finds the surprise MEI and exchange-rate shocks that reproduce investment and the dollar quarter by quarter, and writes the decomposition. `code/settings.py` holds every value and every open choice as a named switch, with its place in the paper.

## 4. How it was checked

- The steady state solves every equation (largest error 4e-16) and gives what Section 4 says in words: imports 14.7 percent of GDP (about 15), end-use shares 0.34, 0.30 and 0.36 (about one third each), inventories 1.4 months of use (about 1.5).
- The fitted model reproduces investment and the dollar for 2025Q1 to 2026Q1, and the tariff path is the data path times 0.8. The tests recompute both targets from the downloaded files with code of their own.
- The Census tariff rates are recomputed in the tests from the raw files. Contributions add up to the total, and doubling the solution horizon changes nothing.
- Planted errors fail at least one test each: no 0.8 scaling, an unweighted average of product rates, a wrong trend window, the exchange-rate shock left out, a flipped exchange-rate sign, a dropped first quarter, the tariff path one quarter late, a flipped sign in the forward term of the import adjustment cost, imports summed without weights, and the materials tariff put on domestic inventories. The last three passed the first version's tests; three tests were added for them (price indexes, import weights, the sign of each tariff's effect). All 26 tests pass.
- A second run from a clean copy, with every input downloaded again, gives identical results. The second check ran the chain again from a clean copy with the same inputs and got the same numbers.
- Main result against the paper: imports without the investment boom at the end of 2025, -15.5 percent against about -10 (a miss; -15.2 in the first version). Runner-up: GDP from tariffs alone, -0.44 percent against about -0.7 (a miss; -0.14 in the first version). Over a grid of the two missing values (bond cost 0.001 to 0.1, utilization curvature 0.5 to 5) the first lies between -13.1 and -16.9 and the second between -0.21 and -0.80. One grid point (bond cost 0.1, curvature 1) puts GDP at -0.69, but imports stay at -13.1 there: no setting of the two values gives both printed numbers.
- Responses to one 10 percent tariff at a time (Figure 4, which needs no data): a consumption tariff lowers GDP by 0.14 percent at most (paper: about 0.13 to 0.2) and raises four-quarter inflation by 0.56 points on impact (paper: about 0.6); a tariff on capital goods lowers GDP by 0.68 percent at most (paper: about 1.0) and investment by 8.8 percent (paper: about 11.5), and is slightly deflationary, as in the paper. A 10 percent materials tariff announced three quarters ahead (Figure 7) raises materials imports by only about 1 percent before it starts (paper: 15 to 24 percent). With the inventory cost read in levels instead, the front-loading comes close to Figure 7 (9 to 17 percent, then -41 against -36), but the GDP response to a materials tariff in Figure 4 triples. The model therefore does not reproduce the paper's own model figures under either reading. Consumption imports fall about 23 percent by the end of 2025 under the tariffs, against about 6 in Figure 10.

A second check by a separate agent (29 December 2026) wrote the steady state and the exchange-rate condition again from the paper before reading this code, and found the same steady state. It found and corrected two errors of the first version. (1) The condition for purchases from home left out that they enter the import adjustment cost. Without that term the consumption price is not the share-weighted price index that the paper writes on page 18, and a consumption tariff raised the CPI by 0.13 points instead of about 0.6. (2) The investment series included the change in inventories, as the text of Appendix A lists. The data line of Figure 8 is reproduced (within about 0.15 point) by equipment plus intellectual property without it; with it, 2025Q1 is 7.1 percent against about 1.9. The main number moved from -15.2 to -15.5, the runner-up from -0.14 to -0.44. The first version stays available through switches.

## 5. What it does not do

It does not reproduce the paper's numbers. Two parameter values are not printed, several smaller choices are left open (Section 6 below), and the authors' code is not available to settle them. The program does not cover the two-sector model of Appendix C, the uniform-tariff experiment or the historical exercise of Section 7, and it does not rebuild the untargeted comparisons of Figure 9 (consumption, GDP, inflation and the policy rate against data). The macroeconomic series are public twins of the commercial series named in Appendix A, not the same files.

## 6. Choices the paper does not state

The defaults are in `code/settings.py` and the full list with places in the paper in `out/choices.tsv`. The ones that matter most:
- The bond holding cost (default 0.01) and the utilization curvature (default 1.0): not printed. Set to round values before any run, never tuned.
- The tariff series: the Trade War Tracker files as of 10 August 2026 by default (they follow the levels described in Section 2); the Census build of Appendix A as a switch. With the Census build the main number is -14.0.
- The exchange-rate (UIP) shock: as printed, it scales a term that is zero in the steady state and so has no first-order effect. Here it multiplies the whole bond-holding wedge.
- Investment: equipment plus intellectual property, which reproduces Figure 8, matched by fixed investment in the model. With the change in inventories added on both sides (the Appendix A text), the main number is -15.5.
- Purchases from home: full cost minimisation, so that home purchases enter the import adjustment cost. The printed condition D.8, read for the home source, leaves this out; that version gives -15.2.
- The cost of adjusting inventories is applied to the proportional change in purchases. The levels reading of eq. 11 and 12 gives -21.5 (and GDP from tariffs -0.68); see Section 4 on why neither reading is preferred.
- Rest-of-world home bias is set by balanced steady-state trade, and the wage elasticity (6) follows from the Phillips curve slope Table 1 states.

## 7. How to get the data

Everything is public and downloaded by `code/fetch_inputs.py`. Tariffs: the quarterly files of the public GitHub repository `tradewartracker/trade-by-enduse` (commit 06bb7757 of 10 August 2026), and monthly imports and calculated duties by six-digit product from the U.S. Census Bureau international trade API, which needs a free key. Product concordances: UN Statistics Division (HS 2022 to HS 2017; HS to BEC Rev. 5, taken from the copy of the UN file in the same repository, as the UN address no longer answers). Investment and the dollar: ALFRED (St. Louis Fed), vintage of 1 August 2026: real equipment and real intellectual property products (chained 2017 dollars), and the real change in private inventories for the switch, and the real broad dollar index. These stand in for the Haver Analytics series named in Appendix A. The Census API returns rows in a different order at each request, so file hashes differ between downloads while the content is the same.

## 8. How to run it

Python 3.11 with numpy, scipy, pandas and openpyxl. From the folder `improved/`: `python3 code/fetch_inputs.py inputs` (with a free Census API key in the file named by `CENSUS_KEY_FILE`), then `python3 code/run_all.py inputs`, then `python3 test/run_tests.py inputs out` and `python3 test/side_checks.py inputs out`. `python3 code/diagnostics.py inputs out` runs the alternatives and the grid. A switch can be changed for one run with `--set NAME=VALUE`. The whole chain runs in about a second after the download.

## 9. Files

`improved/`: `code/` (fetch, series, model, run, diagnostics, settings), `test/` (tests and side comparisons; the only place printed numbers appear), `out/` (results.json, decomposition.csv, checks.txt, side-checks.tsv, diagnostics.tsv, choices.tsv), `log/` (the note frozen before the first run, with the dated lines of the second check, and the record of planted errors), `inputs/SOURCES.tsv` (address, date and hash of every downloaded file; the files themselves are not included).

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.

## Note of 31 December 2026: the level of the study

Some levels of the census changed on this date, after a second assessment of its studies. Nothing in the code or the results of this repository changed. The level with this improvement went from 3 to 4: the program runs from public data to the end and misses the printed numbers, which is level 4. The two parameter values that the paper does not print were filled in with round values before any run. The project lead decided that such a run counts as a run that misses. The result has not changed: it does not reproduce the paper's numbers. The note `improved/log/frozen.txt` keeps the level of its date, on the scale of 1 to 7 used until 29 December 2026.

31 December 2026: as published 2 of 6, unchanged; with this improvement 3 to 4 of 6.
