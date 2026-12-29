"""Fetch every public input of the improvement into one folder.

Usage: python3 code/fetch_inputs.py <inputs folder>

Inputs (all public, none from the commercial service named in Appendix A of the paper):
  - U.S. Census Bureau international trade API, imports by HS6, monthly, 2024-10 to 2026-03:
    imports for consumption value (CON_VAL_MO) and calculated duty (CAL_DUT_MO). Appendix A,
    "Effective tariff rates". The API needs a free key: read at run time from the file named by
    the environment variable CENSUS_KEY_FILE (default ~/.config/census/key). The key is never
    printed, logged or written to a file.
  - UN Statistics Division, HS 2022 to HS 2017 correlation table (Appendix A: "Harmonizing HS vintages").
  - UN Statistics Division, HS 2012/2017 to BEC Rev. 5 correspondence of 8 November 2018 (Appendix A:
    "End-use classification"); the UN address answered 404, so the copy of the same UN file posted in
    the public repository tradewartracker/trade-by-enduse is used (origin written in SOURCES.tsv).
  - ALFRED (St. Louis Fed), vintage 2026-08-01 (the release in force when the paper appeared, August 2026):
    real private fixed investment in equipment, in intellectual property products, real change in private
    inventories (chained 2017 dollars), and the real broad dollar index. Public twins of the Haver series
    FNEH, FNPH, VH and FXTWBDIC named in Appendix A.
  - Optional switch: the author's public quarterly end-use tariff files (tradewartracker/trade-by-enduse,
    commit of 10 August 2026), which the paper does not name.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

AGENT = "census-project-fetch/1.0"
VINTAGE = "2026-08-01"
MONTHS = [f"{y}-{m:02d}" for y, m in
          [(2024, 10), (2024, 11), (2024, 12)] + [(2025, k) for k in range(1, 13)] + [(2026, k) for k in range(1, 4)]]
FRED = {
    "Y033RX1Q020SBEA": "Real private fixed investment, nonresidential, equipment, billions of chained 2017 dollars, SAAR (twin of FNEH)",
    "Y001RX1Q020SBEA": "Real private fixed investment, nonresidential, intellectual property products, billions of chained 2017 dollars, SAAR (twin of FNPH)",
    "CBIC1": "Real change in private inventories, billions of chained 2017 dollars, SAAR (twin of VH)",
    "RTWEXBGS": "Real broad dollar index, monthly, January 2006 = 100 (twin of FXTWBDIC)",
}
ENDUSE_COMMIT = "06bb7757"  # tradewartracker/trade-by-enduse, "update with June data", 2026-08-10
ENDUSE_FILES = ["consumption_goods_quarterly.csv", "intermediate_goods_quarterly.csv", "capital_goods_quarterly.csv"]


def get(url, out, mask=None):
    """Download with curl; never echo the URL when it carries the key."""
    r = subprocess.run(["curl", "-sS", "-L", "--fail", "-A", AGENT, "--max-time", "180", "-o", str(out), url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        msg = r.stderr
        if mask:
            msg = msg.replace(mask, "KEY")
        sys.exit(f"download failed: {out.name}: {msg.strip()}")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(folder):
    d = Path(folder)
    (d / "census-hs6").mkdir(parents=True, exist_ok=True)
    rows = []
    today = time.strftime("%Y-%m-%d")
    keyfile = Path(os.environ.get("CENSUS_KEY_FILE", Path.home() / ".config/census/key"))
    if not keyfile.exists():
        sys.exit("Census API key file missing (free key from api.census.gov); set CENSUS_KEY_FILE")
    key = keyfile.read_text().strip()
    base = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
    q = "get=I_COMMODITY,CON_VAL_MO,CAL_DUT_MO&COMM_LVL=HS6&time={m}"
    for m in MONTHS:
        out = d / "census-hs6" / f"imports-hs6-{m}.json"
        if not out.exists():
            get(f"{base}?{q.format(m=m)}&key={key}", out, mask=key)
            json.loads(out.read_text())  # stop if not JSON
            time.sleep(1)
        rows.append((f"census-hs6/{out.name}", f"{base}?{q.format(m=m)} (plus a free API key, not kept)", today, sha(out)))
    un = {
        "HS2022toHS2017ConversionAndCorrelationTables.xlsx":
            "https://unstats.un.org/unsd/classifications/Econ/tables/HS2022toHS2017ConversionAndCorrelationTables.xlsx",
        "HS2012-17-BEC5 -- 08 Nov 2018.xlsx":
            f"https://raw.githubusercontent.com/tradewartracker/trade-by-enduse/{ENDUSE_COMMIT}/data/HS2012-17-BEC5%20--%2008%20Nov%202018.xlsx",
    }
    for name, url in un.items():
        out = d / name
        if not out.exists():
            get(url, out)
        rows.append((name, url, today, sha(out)))
    for s in FRED:
        out = d / f"alfred-{s}-{VINTAGE}.csv"
        if not out.exists():
            get(f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={s}&vintage_date={VINTAGE}", out)
        rows.append((out.name, f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={s}&vintage_date={VINTAGE}", today, sha(out)))
    (d / "author-enduse").mkdir(exist_ok=True)
    for f in ENDUSE_FILES:
        out = d / "author-enduse" / f
        url = f"https://raw.githubusercontent.com/tradewartracker/trade-by-enduse/{ENDUSE_COMMIT}/data-output/{f}"
        if not out.exists():
            get(url, out)
        rows.append((f"author-enduse/{f}", url, today, sha(out)))
    with open(d / "SOURCES.tsv", "w") as fh:
        fh.write("file\taddress\tdate\tsha256\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")
    print(f"{len(rows)} files in {d}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
