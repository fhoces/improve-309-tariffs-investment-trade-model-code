"""Tests of the improvement of study 309. Usage: python3 test/run_tests.py <inputs folder> <out folder>

Printed numbers of the paper live here only (never in code/), and only as checks of steps that run on values the
paper prints (the steady state of Section 4) or as the diagnostic comparison of the frozen note.
Each recomputation below is code of its own, not a call to the function it checks.
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "code"))

Q = ["2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1"]
fails = []
lines = []


def check(name, ok, detail):
    lines.append(f"{'PASS' if ok else 'FAIL'}\t{name}\t{detail}")
    if not ok:
        fails.append(name)


def own_alfred_quarterly(path):
    raw = pd.read_csv(path)
    vals = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    dates = pd.to_datetime(raw.iloc[:, 0])
    return pd.Series(vals.values, index=[f"{d.year}Q{(d.month - 1) // 3 + 1}" for d in dates])


def main(inputs, out):
    inputs, out = Path(inputs), Path(out)
    res = json.loads((out / "results.json").read_text())
    dec = pd.read_csv(out / "decomposition.csv")
    st = res["settings"]

    # 1. steady state solves every equation
    check("steady state residual", res["max_steady_state_residual"] < 1e-10, f"{res['max_steady_state_residual']:.1e}")

    # 2. steady state against Section 4 (printed in words): imports about 15 percent of GDP, about one third each,
    #    inventories about 1.5 months
    import settings
    from model import Model
    M = Model(settings)
    L = M.ss_level
    imp = L["Cf1"] + L["Isf1"] + L["If1"]
    gdp = L["Y1"] - L["Mtd1"] - L["Mtf1"]
    check("imports / GDP near 15 percent (Section 4)", 0.13 <= imp / gdp <= 0.17, f"{imp / gdp:.3f}")
    sh = [L["Cf1"] / imp, L["Isf1"] / imp, L["If1"] / imp]
    check("end-use shares near one third (Section 4)", all(0.25 <= x <= 0.42 for x in sh), " ".join(f"{x:.3f}" for x in sh))
    months = 3 * L["Sd1"] / L["Mtd1"]
    check("inventories near 1.5 months (Section 4)", 1.2 <= months <= 1.8, f"{months:.2f}")

    # 3. investment target recomputed: sum, log, trend 2015Q1-2019Q4, rebased 2024Q4
    v = st["VINTAGE"]
    codes = ["Y033RX1Q020SBEA", "Y001RX1Q020SBEA"] + ([] if st.get("INVESTMENT_SERIES") == "equipment_ipp" else ["CBIC1"])
    s = sum(own_alfred_quarterly(inputs / f"alfred-{c}-{v}.csv") for c in codes).dropna()
    y = np.log(s.values)
    t = np.arange(len(y), dtype=float)
    win = np.array([("2015Q1" <= q <= "2019Q4") for q in s.index])
    X = np.column_stack([np.ones(win.sum()), t[win]])
    coef = np.linalg.lstsq(X, y[win], rcond=None)[0]
    dev = pd.Series(100 * (y - coef[0] - coef[1] * t), index=s.index)
    inv_t = (dev - dev["2024Q4"]).loc[Q].values
    key = "inv_" + st["INVESTMENT_TARGET"]
    mod_inv = dec[(dec.component == "total") & (dec.variable == key)].set_index("quarter").loc[Q, "value"].values
    check("model investment equals data I* (Figure 8)", np.allclose(mod_inv, inv_t, atol=1e-6),
          f"max gap {np.abs(mod_inv - inv_t).max():.1e}")

    # 4. exchange rate target recomputed; model Q_12 is minus the dollar index, so Q_21 follows the index
    raw = pd.read_csv(inputs / f"alfred-RTWEXBGS-{v}.csv")
    vals = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    dates = pd.to_datetime(raw.iloc[:, 0])
    qq = pd.Series(vals.values, index=[f"{d.year}Q{(d.month - 1) // 3 + 1}" for d in dates]).dropna()
    qq = qq.groupby(level=0).mean()
    fx = 100 * np.log(qq.loc[Q] / qq["2024Q4"]).values
    mod_q = dec[(dec.component == "total") & (dec.variable == "Q21")].set_index("quarter").loc[Q, "value"].values
    check("model Q_21 equals the dollar path (Figure 8)", np.allclose(mod_q, fx, atol=1e-6), f"max gap {np.abs(mod_q - fx).max():.1e}")

    # 5. tariff path: recompute the deviations and the 0.8 scaling
    if st["TARIFF_SOURCE"] == "author_repo":
        dv = {}
        for x, f in [("tc", "consumption_goods_quarterly.csv"), ("tm", "intermediate_goods_quarterly.csv"),
                     ("tI", "capital_goods_quarterly.csv")]:
            d = pd.read_csv(inputs / "author-enduse" / f)
            dd = pd.to_datetime(d["time"])
            ser = pd.Series(d["tariff"].values, index=[f"{z.year}Q{(z.month - 1) // 3 + 1}" for z in dd])
            dv[x] = (ser.loc[Q] - ser["2024Q4"]).values
    else:
        dv = own_census_dev(inputs)
    for x in ("tc", "tm", "tI"):
        want = np.log(1 + 0.8 * dv[x] / 100)
        got = np.array(res["log_tau_first5"][x])
        check(f"tariff path {x} = log(1 + 0.8 x deviation)", np.allclose(got, want, atol=1e-9), f"max gap {np.abs(got - want).max():.1e}")

    # 6. Census build recomputed value-weighted from the raw files (whatever the frozen source)
    import build_series
    rate_code, _ = build_series.tariffs_census(inputs)
    rate_own = own_census_rates(inputs)
    gap = np.abs(rate_code.values - rate_own.loc[rate_code.index, ["c", "m", "I"]].values).max()
    check("Census tariff rates value-weighted (Appendix A)", gap < 1e-9, f"max gap {gap:.1e}")

    # 7. contributions add up to the total
    for var in ("imports", "gdp", "Q21"):
        p = dec[dec.variable == var].pivot(index="quarter", columns="component", values="value").loc[Q]
        g = np.abs(p["tariff"] + p["mei"] + p["uip"] - p["total"]).max()
        check(f"contributions add up ({var})", g < 5e-6, f"max gap {g:.1e}")
    main_k = p_main = dec[(dec.variable == "imports") & (dec.quarter == "2025Q4")].set_index("component")["value"]
    check("main number = total minus MEI at 2025Q4", abs(main_k["total"] - main_k["mei"] - res["imports_2025Q4_without_MEI"]) < 1e-6,
          f"{res['imports_2025Q4_without_MEI']:.3f}")

    # 8. the horizon does not matter
    import run_all
    settings.T_HORIZON = 800
    with tempfile.TemporaryDirectory() as d:
        r2 = run_all.run(str(inputs), d)
    settings.T_HORIZON = 400
    g = abs(r2["imports_2025Q4_without_MEI"] - res["imports_2025Q4_without_MEI"])
    check("horizon 800 gives the same main number", g < 1e-8, f"gap {g:.1e}")

    # 10. (second check) price indexes: with full cost minimisation the bundle price equals, to first order, the
    #     share-weighted prices (page 18 writes this for the CPI). Home bias of Table 1, typed here (test only).
    #     A 10 percent consumption tariff then raises the CPI by roughly 0.6 on impact (page 19, Figure 4).
    import model as mdl
    M.jacobians()
    TT = 400
    for x, col, w11 in [("tc", "c", 0.94), ("tI", "I", 0.70)]:
        E = np.zeros((TT, len(mdl.EXO)))
        E[:, mdl.EXO.index(x)] = np.log(1.10) * 0.95 ** np.arange(TT)
        dx = M.solve_path(E)
        g = lambda n: dx[:8, M.ix[n]]
        bundle = np.zeros(8) if col == "c" else g("pI1")
        gap = np.abs(bundle - (w11 * g("pd1") + (1 - w11) * (E[:8, mdl.EXO.index(x)] + g("pf1")))).max()
        check(f"price index of {col} is the share-weighted price (page 18)", gap < 1e-6, f"max gap {gap:.1e}")
        if x == "tc":
            cpi0 = 100 * dx[0, M.ix["pi1"]]
            check("10 percent consumption tariff: CPI up roughly 0.6 on impact (page 19)", 0.45 <= cpi0 <= 0.75, f"{cpi0:.2f}")

    # 11. (second check) aggregate imports are the steady-state-weighted sum of the three end uses; weights from
    #     Table 1 by our own formula (zero tariffs, all prices 1), not from the model code
    beta, dk, al, nu, ep, chi = 0.99, 0.025, 0.33, 0.40, 6.0, 0.0046
    mc = (ep - 1) / ep
    mt = (1 - chi) * nu * mc
    inv = dk * al * (1 - nu) * mc / (1 / beta - 1 + dk)
    cons = 1 - mt - inv
    wts = np.array([0.06 * cons, 0.09 * mt, 0.30 * inv])
    wts = wts / wts.sum()
    for comp in ("tariff", "mei", "uip", "total"):
        p = dec[dec.component == comp].pivot(index="quarter", columns="variable", values="value").loc[Q]
        agg = wts[0] * p["imports_c"] + wts[1] * p["imports_m"] + wts[2] * p["imports_I"]
        gap = np.abs(agg - p["imports"]).max()
        check(f"imports = weighted end uses ({comp})", gap < 1e-4, f"max gap {gap:.1e}")

    # 12. (second check) each tariff lowers imports of its own end use by 2025Q4, and tariffs lower GDP (Section 6)
    k4 = dec.quarter == "2025Q4"
    for x, var in [("tariff_tc", "imports_c"), ("tariff_tm", "imports_m"), ("tariff_tI", "imports_I"), ("tariff", "gdp")]:
        val = dec[k4 & (dec.component == x) & (dec.variable == var)]["value"].iloc[0]
        check(f"{x} lowers {var} at 2025Q4", val < 0, f"{val:.2f}")

    # 9. diagnostic comparison with the paper (frozen rule; a miss does not fail the tests)
    def rule(x, target):
        band = abs(x - target) <= 0.04 * abs(target) and np.sign(x) == np.sign(target)
        dec_places = len(str(abs(target)).split(".")[1]) if "." in str(abs(target)) else 0
        rounds = round(x, dec_places) == target
        return band and rounds
    for name, x, target in [("imports 2025Q4 without MEI vs -10 (Figure 10, abstract)", res["imports_2025Q4_without_MEI"], -10),
                            ("GDP 2025Q4 tariffs alone vs -0.7 (Section 6.2)", res["gdp_2025Q4_tariffs_alone"], -0.7)]:
        lines.append(f"{'MATCH' if rule(x, target) else 'MISS'}\t{name}\t{x:.3f} against {target}")

    (out / "checks.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    if fails:
        sys.exit(f"{len(fails)} test(s) failed")


def own_census_rates(inputs):
    import json as js
    corr = pd.read_excel(inputs / "HS2022toHS2017ConversionAndCorrelationTables.xlsx", sheet_name=1, header=None, dtype=str)
    corr = corr.iloc[2:, :2]
    corr.columns = ["a", "b"]
    corr["a"] = corr["a"].str.strip().str.zfill(6)
    corr["b"] = corr["b"].str.strip().str.zfill(6)
    first = dict()
    for a, b in zip(corr["a"], corr["b"]):
        first.setdefault(a, b)
    bec = pd.read_excel(inputs / "HS2012-17-BEC5 -- 08 Nov 2018.xlsx", sheet_name="HS17BEC5", dtype=str)
    eu = {}
    for h, e in zip(bec["HS6"].str.strip().str.zfill(6), bec["BEC5EndUse"].fillna("OTHER")):
        eu.setdefault(h, e.split("/")[0].strip())
    tot = {}
    for f in sorted((inputs / "census-hs6").glob("*.json")):
        rows = js.loads(f.read_text())[1:]
        for code, val, dut, _, tm in rows:
            y, mo = int(tm[:4]), int(tm[5:7])
            q = f"{y}Q{(mo - 1) // 3 + 1}"
            cat = eu.get(first.get(code.zfill(6), ""), None)
            if cat in ("CONS", "INT", "CAP"):
                k = (q, {"CONS": "c", "INT": "m", "CAP": "I"}[cat])
                a = tot.setdefault(k, [0.0, 0.0])
                a[0] += float(dut)
                a[1] += float(val)
    s = pd.Series({k: 100 * v[0] / v[1] for k, v in tot.items()})
    return s.unstack()


def own_census_dev(inputs):
    r = own_census_rates(inputs)
    return {x: (r.loc[Q, c] - r.loc["2024Q4", c]).values for x, c in [("tc", "c"), ("tm", "m"), ("tI", "I")]}


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
