"""Diagnostics after the frozen run (not a search for a match): the frozen alternatives and a grid over the two
values the paper does not print. Usage: python3 code/diagnostics.py <inputs folder> <out folder>"""
import itertools
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings  # noqa: E402
import run_all  # noqa: E402

FROZEN = {k: getattr(settings, k) for k in ("TARIFF_SOURCE", "INVESTMENT_TARGET", "INVESTMENT_SERIES", "phi_B", "iota1",
                                         "domestic_foc", "inv_cost_units")}


def one(inputs, **kw):
    for k, v in FROZEN.items():
        setattr(settings, k, v)
    for k, v in kw.items():
        setattr(settings, k, v)
    with tempfile.TemporaryDirectory() as d:
        r = run_all.run(inputs, d)
    return r["imports_2025Q4_without_MEI"], r["gdp_2025Q4_tariffs_alone"], r["imports_2025Q4_total"]


def main(inputs, out):
    rows = []
    runs = [dict()]
    first = dict(domestic_foc="printed", INVESTMENT_SERIES="with_inventories", INVESTMENT_TARGET="I_plus_inventories")
    runs += [dict(TARIFF_SOURCE="census"), first, dict(domestic_foc="printed"),
             dict(INVESTMENT_SERIES="with_inventories", INVESTMENT_TARGET="I_plus_inventories"),
             dict(inv_cost_units="levels")]
    runs += [dict(phi_B=p, iota1=i) for p, i in itertools.product([0.001, 0.01, 0.1], [0.5, 1.0, 5.0])]
    with open(Path(out) / "diagnostics.tsv", "w") as fh:
        fh.write("run\timports_2025Q4_without_MEI\tgdp_2025Q4_tariffs_alone\timports_2025Q4_total\n")
        for kw in runs:
            a, b, c = one(inputs, **kw)
            name = ";".join(f"{k}={v}" for k, v in kw.items()) or "this version (after the second check)"
            fh.write(f"{name}\t{a:.3f}\t{b:.3f}\t{c:.3f}\n")
    for k, v in FROZEN.items():
        setattr(settings, k, v)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
