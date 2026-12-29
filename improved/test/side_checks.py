"""Side comparisons with numbers the paper states in words (diagnostics; none decides the level).
Usage: python3 test/side_checks.py <inputs folder> <out folder>"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code"))
import settings  # noqa: E402
import build_series  # noqa: E402
import model as m  # noqa: E402
import run_all  # noqa: E402

inputs, out = sys.argv[1], Path(sys.argv[2])
rows = []
# Section 2: tariff increases over 2025 (consumption about 13 points to roughly 18 percent; intermediates about 9;
# capital about 6). Our reading: peak 2025 quarter minus 2024Q4.
for src in ("author_repo", "census"):
    settings.TARIFF_SOURCE = src
    r = build_series.build(inputs, settings)["tariff_rate"]
    q25 = [q for q in r.index if q.startswith("2025")]
    for col, rise, level in [("c", 13, 18), ("m", 9, None), ("I", 6, None)]:
        pk = r.loc[q25, col].max()
        rows.append((f"Section 2 tariff rise {col} ({src})", f"{pk - r.loc['2024Q4', col]:.1f} points, peak {pk:.1f} percent",
                     f"about {rise} points" + (f", roughly {level} percent" if level else "")))
settings.TARIFF_SOURCE = "author_repo"
# Section 5: single 10 percent tariff shocks with persistence 0.95
Mo = m.Model(settings)
Mo.jacobians()
T = settings.T_HORIZON
for x, words in [("tc", "GDP about -0.2 percent; CPI inflation up roughly 60 basis points on impact"),
                 ("tm", "GDP effect comparable to consumption tariffs; milder inflation"),
                 ("tI", "GDP down more than 1 percent; inflation falls")]:
    E = np.zeros((T, 5))
    E[:, m.EXO.index(x)] = np.log(1.1) * settings.rho ** np.arange(T)
    S = run_all.series(Mo, Mo.solve_path(E))
    # Figure 4 plots four-quarter inflation: on impact it equals the quarterly price change (second check; the
    # first version reported the annualised quarterly rate, four times larger)
    rows.append((f"Section 5 single tariff {x}", f"GDP trough {S['gdp'][:40].min():.2f} percent; four-quarter CPI "
                 f"inflation on impact {S['cpi_infl_ann'][0] / 4:.2f} points", words))
with open(out / "side-checks.tsv", "w") as fh:
    fh.write("check\tours\tpaper (words)\n")
    for r in rows:
        fh.write("\t".join(r) + "\n")
print(open(out / "side-checks.tsv").read())
