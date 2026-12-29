"""Build the three quarterly series the shocks are calibrated to (Section 6, Figure 8; Appendix A).

1. Effective tariff rates by end use (Appendix A, "Effective tariff rates"), from Census HS6 customs data:
   HS2022 codes -> HS2017 (UN correlation table, first listed target when one code maps to several;
   codes with no HS2017 match left unclassified) -> BEC5 end use (first listed category of a dual code)
   -> per quarter and category, total calculated duty / total customs value.
   Alternative (switch TARIFF_SOURCE = "author_repo"): the author's public quarterly files.
2. Investment I* = equipment + intellectual property products + change in private inventories (Appendix A,
   "Investment"), log, linear trend fitted on 2015Q1-2019Q4, deviation rebased to 2024Q4, in percent.
3. Real broad dollar, quarterly average of the monthly index, percent (log) change from 2024Q4 (Appendix A,
   "Real exchange rate").
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

QUARTERS = ["2024Q4", "2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1"]


def _need(p):
    p = Path(p)
    if not p.exists():
        raise SystemExit(f"missing input: {p.name} (run code/fetch_inputs.py first)")
    return p


def hs22_to_bec5(inputs):
    corr = pd.read_excel(_need(Path(inputs) / "HS2022toHS2017ConversionAndCorrelationTables.xlsx"),
                         sheet_name="HS2022-HS2017 Correlations", header=1, dtype=str)
    corr.columns = ["hs22", "hs17", "rel"]
    corr = corr.dropna(subset=["hs22"])
    corr["hs22"] = corr["hs22"].str.strip().str.zfill(6)
    corr["hs17"] = corr["hs17"].str.strip().str.zfill(6)
    first = corr.drop_duplicates("hs22", keep="first")[["hs22", "hs17"]]  # first listed target
    bec = pd.read_excel(_need(Path(inputs) / "HS2012-17-BEC5 -- 08 Nov 2018.xlsx"), sheet_name="HS17BEC5", dtype=str)
    bec["hs17"] = bec["HS6"].str.strip().str.zfill(6)
    bec["enduse"] = bec["BEC5EndUse"].fillna("OTHER").str.split("/").str[0].str.strip()
    bec = bec.drop_duplicates("hs17")[["hs17", "enduse"]]
    m = first.merge(bec, on="hs17", how="left")
    m["enduse"] = m["enduse"].fillna("UNCLASSIFIED")
    return m[["hs22", "enduse"]]


def tariffs_census(inputs):
    mp = hs22_to_bec5(inputs)
    frames = []
    for f in sorted((Path(inputs) / "census-hs6").glob("imports-hs6-*.json")):
        d = json.loads(f.read_text())
        df = pd.DataFrame(d[1:], columns=d[0])
        frames.append(df)
    if len(frames) != 18:
        raise SystemExit(f"expected 18 monthly Census files, found {len(frames)}")
    df = pd.concat(frames)
    df["hs22"] = df["I_COMMODITY"].str.zfill(6)
    df["val"] = df["CON_VAL_MO"].astype(float)
    df["dut"] = df["CAL_DUT_MO"].astype(float)
    df["q"] = pd.PeriodIndex(df["time"], freq="M").asfreq("Q").astype(str)
    df = df.merge(mp, on="hs22", how="left")
    df["enduse"] = df["enduse"].fillna("UNCLASSIFIED")
    unmatched = df.loc[df["enduse"] == "UNCLASSIFIED", "val"].sum() / df["val"].sum()
    g = df[df["enduse"].isin(["CONS", "INT", "CAP"])].groupby(["q", "enduse"])[["dut", "val"]].sum()
    rate = (100 * g["dut"] / g["val"]).unstack()
    rate = rate.rename(columns={"CONS": "c", "INT": "m", "CAP": "I"})[["c", "m", "I"]]
    return rate.loc[QUARTERS], float(unmatched)


def tariffs_author_repo(inputs):
    out = {}
    for x, f in [("c", "consumption_goods_quarterly.csv"), ("m", "intermediate_goods_quarterly.csv"),
                 ("I", "capital_goods_quarterly.csv")]:
        d = pd.read_csv(_need(Path(inputs) / "author-enduse" / f))
        qcol = [c for c in d.columns if "quarter" in c.lower() or c.lower() in ("date", "time", "period")][0]
        tcol = [c for c in d.columns if "tariff" in c.lower()][0]
        d["q"] = pd.PeriodIndex(pd.to_datetime(d[qcol].astype(str).str.replace(" ", "")), freq="Q").astype(str) \
            if not d[qcol].astype(str).str.contains("Q").all() else d[qcol].astype(str).str.replace(" ", "")
        out[x] = d.set_index("q")[tcol]
    return pd.DataFrame(out).loc[QUARTERS], float("nan")


def investment(inputs, vintage, codes=("Y033RX1Q020SBEA", "Y001RX1Q020SBEA", "CBIC1")):
    s = None
    for code in codes:
        d = pd.read_csv(_need(Path(inputs) / f"alfred-{code}-{vintage}.csv"))
        d = pd.Series(pd.to_numeric(d.iloc[:, 1], errors="coerce").values,
                      index=pd.PeriodIndex(pd.to_datetime(d.iloc[:, 0]), freq="Q").astype(str))
        s = d if s is None else s.add(d, fill_value=np.nan)
    s = s.dropna()
    ls = np.log(s)
    idx = pd.PeriodIndex(ls.index, freq="Q")
    tt = np.arange(len(ls))
    fit = (idx >= pd.Period("2015Q1")) & (idx <= pd.Period("2019Q4"))
    b = np.polyfit(tt[fit], ls.values[fit], 1)
    dev = 100 * (ls.values - np.polyval(b, tt))
    dev = pd.Series(dev, index=ls.index)
    return (dev - dev["2024Q4"]).loc[QUARTERS], s.loc[QUARTERS]


def dollar(inputs, vintage):
    d = pd.read_csv(_need(Path(inputs) / f"alfred-RTWEXBGS-{vintage}.csv"))
    d = pd.Series(pd.to_numeric(d.iloc[:, 1], errors="coerce").values,
                  index=pd.PeriodIndex(pd.to_datetime(d.iloc[:, 0]), freq="M")).dropna()
    q = d.groupby(d.index.asfreq("Q")).mean()
    q.index = q.index.astype(str)
    return 100 * np.log(q / q["2024Q4"]).loc[QUARTERS]


def build(inputs, settings):
    if settings.TARIFF_SOURCE == "census":
        tr, unmatched = tariffs_census(inputs)
    elif settings.TARIFF_SOURCE == "author_repo":
        tr, unmatched = tariffs_author_repo(inputs)
    else:
        raise SystemExit("TARIFF_SOURCE must be census or author_repo")
    codes = ("Y033RX1Q020SBEA", "Y001RX1Q020SBEA") if settings.INVESTMENT_SERIES == "equipment_ipp" else \
        ("Y033RX1Q020SBEA", "Y001RX1Q020SBEA", "CBIC1")
    inv, inv_level = investment(inputs, settings.VINTAGE, codes)
    fx = dollar(inputs, settings.VINTAGE)
    return {"tariff_rate": tr, "tariff_unmatched_share": unmatched, "inv_dev": inv, "inv_level": inv_level,
            "dollar_dev": fx}
