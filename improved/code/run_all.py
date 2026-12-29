"""Run the whole chain: data series -> model -> shock filtering -> decomposition -> out/.

Usage: python3 code/run_all.py <inputs folder> [--out <folder>] [--set NAME=VALUE ...]

--set changes a switch of code/settings.py for this run only (diagnostics), e.g. --set TARIFF_SOURCE=census.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings  # noqa: E402
import build_series  # noqa: E402
from model import EXO, Model  # noqa: E402

Q = ["2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1"]


def apply_sets(pairs):
    for p in pairs or []:
        k, v = p.split("=", 1)
        if not hasattr(settings, k):
            raise SystemExit(f"unknown setting {k}")
        old = getattr(settings, k)
        setattr(settings, k, type(old)(v) if not isinstance(old, str) else v)


def series(Mo, dx):
    """Named model series (percent deviations, 100 x log) from a path of deviations dx (T x n)."""
    L, ix = Mo.ss_level, Mo.ix
    d = lambda n: dx[:, ix[n]]
    out = {}
    imp_parts = ["Cf1", "Isf1", "If1"]
    imp_ss = sum(L[n] for n in imp_parts)
    out["imports"] = 100 * sum(L[n] * d(n) for n in imp_parts) / imp_ss
    out["imports_c"], out["imports_m"], out["imports_I"] = 100 * d("Cf1"), 100 * d("Isf1"), 100 * d("If1")
    gdp_parts = ["Y1", "Mtd1", "Mtf1"]
    gdp_ss = L["Y1"] - L["Mtd1"] - L["Mtf1"]
    out["gdp"] = 100 * (L["Y1"] * d("Y1") - L["Mtd1"] * d("Mtd1") - L["Mtf1"] * d("Mtf1")) / gdp_ss
    inv_stock = sum(L[f"Is{X}1"] * d(f"Is{X}1") - L[f"Mt{X}1"] * d(f"Mt{X}1") for X in "df")
    out["inv_I_only"] = 100 * d("I1")
    out["inv_I_plus_inventories"] = 100 * (L["I1"] * d("I1") + inv_stock) / L["I1"]
    out["Q21"] = 100 * d("Q")
    out["cpi_infl_ann"] = 400 * d("pi1")
    out["C"] = 100 * d("C1")
    return out


def run(inputs, outdir):
    s = settings
    data = build_series.build(inputs, s)
    Mo = Model(s)
    f0 = Mo.jacobians()
    T = s.T_HORIZON
    # tariff path (eq. 20): known in 2025Q1, data for 2025Q1-2026Q1, then decay at rho
    rate = data["tariff_rate"]
    dev = rate.loc[Q] - rate.loc["2024Q4"]
    E_tar = {}
    full = np.zeros((T, len(EXO)))
    for x, col in [("tc", "c"), ("tm", "m"), ("tI", "I")]:
        path = np.zeros(T)
        path[:5] = np.log(1 + s.TARIFF_SCALE * dev[col].values / 100)
        for t in range(5, T):
            path[t] = s.rho * path[t - 1]
        full[:, EXO.index(x)] = path
        one = np.zeros((T, len(EXO)))
        one[:, EXO.index(x)] = path
        E_tar[x] = one
    resp_tar = {x: Mo.solve_path(E_tar[x]) for x in E_tar}
    dx_tar = sum(resp_tar.values())
    # unit surprise responses (MEI, UIP), innovation 0.01 at period 0, AR(1) with rho
    irf = {}
    for x in ("mei", "uip"):
        E = np.zeros((T, len(EXO)))
        E[:, EXO.index(x)] = 0.01 * s.rho ** np.arange(T)
        irf[x] = Mo.solve_path(E)
    S_tar = series(Mo, dx_tar)
    S_irf = {x: series(Mo, irf[x]) for x in irf}
    tgt_inv = data["inv_dev"].loc[Q].values
    tgt_q = data["dollar_dev"].loc[Q].values
    key_inv = "inv_" + s.INVESTMENT_TARGET
    # sequential exact identification of MEI and UIP innovations
    m, u = np.zeros(5), np.zeros(5)
    for k in range(5):
        base_i = S_tar[key_inv][k] + sum(m[j] * S_irf["mei"][key_inv][k - j] + u[j] * S_irf["uip"][key_inv][k - j]
                                         for j in range(k))
        base_q = S_tar["Q21"][k] + sum(m[j] * S_irf["mei"]["Q21"][k - j] + u[j] * S_irf["uip"]["Q21"][k - j]
                                       for j in range(k))
        A = np.array([[S_irf["mei"][key_inv][0], S_irf["uip"][key_inv][0]],
                      [S_irf["mei"]["Q21"][0], S_irf["uip"]["Q21"][0]]])
        m[k], u[k] = np.linalg.solve(A, [tgt_inv[k] - base_i, tgt_q[k] - base_q])

    def shifted(x, w):
        dx = np.zeros_like(irf[x])
        for k in range(5):
            dx[k:] += w[k] * irf[x][:T - k]
        return dx

    dx_mei, dx_uip = shifted("mei", m), shifted("uip", u)
    S = {"tariff": S_tar, "mei": series(Mo, dx_mei), "uip": series(Mo, dx_uip)}
    for x in E_tar:
        S["tariff_" + x] = series(Mo, resp_tar[x])
    S["total"] = series(Mo, dx_tar + dx_mei + dx_uip)
    rows = []
    for comp, ser in S.items():
        for var, path in ser.items():
            for k, q in enumerate(Q):
                rows.append((comp, var, q, path[k]))
    dec = pd.DataFrame(rows, columns=["component", "variable", "quarter", "value"])
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    dec.to_csv(outdir / "decomposition.csv", index=False, float_format="%.6f")
    k4 = Q.index("2025Q4")
    main = S["total"]["imports"][k4] - S["mei"]["imports"][k4]
    runner = S["tariff"]["gdp"][k4]
    side = S["total"]["gdp"][k4] - S["mei"]["gdp"][k4]
    res = {
        "imports_2025Q4_without_MEI": main,
        "gdp_2025Q4_tariffs_alone": runner,
        "gdp_2025Q4_without_MEI": side,
        "imports_2025Q4_total": S["total"]["imports"][k4],
        "mei_innovations": m.tolist(), "uip_innovations": u.tolist(),
        "tariff_dev_pp": {c: dev[c].round(4).tolist() for c in dev.columns},
        "log_tau_first5": {x: full[:5, EXO.index(x)].tolist() for x in ("tc", "tm", "tI")},
        "inv_target": tgt_inv.tolist(), "q21_target": tgt_q.tolist(),
        "tariff_unmatched_share": data["tariff_unmatched_share"],
        "max_steady_state_residual": float(np.abs(f0).max()),
        "settings": {k: getattr(s, k) for k in dir(s) if not k.startswith("_") and isinstance(getattr(s, k), (int, float, str))},
    }
    (outdir / "results.json").write_text(json.dumps(res, indent=1))
    # paths for the tests
    np.save(outdir / "paths.npy", {"tar": dx_tar[:40], "mei": dx_mei[:40], "uip": dx_uip[:40]}, allow_pickle=True)
    print(f"imports at 2025Q4 without the investment boom (total minus MEI): {main:.3f} percent")
    print(f"GDP at 2025Q4, tariffs alone: {runner:.3f} percent; without MEI: {side:.3f} percent")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "out"))
    ap.add_argument("--set", action="append")
    a = ap.parse_args()
    if not Path(a.inputs).is_dir():
        raise SystemExit(f"inputs folder not found: {a.inputs}")
    apply_sets(a.set)
    run(a.inputs, a.out)
