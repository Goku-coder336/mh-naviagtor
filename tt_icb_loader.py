"""NHS Talking Therapies waits by ICB: load the monthly NHS file and join it to the 42-ICB RTT table.

Source: NHS England "NHS Talking Therapies, for anxiety and depression, Monthly Statistics",
the Monthly Activity Data File (CSV). Download it from the publication page on digital.nhs.uk
and save it in this folder. Nothing is fetched from the internet by this script.

Usage:
  python3 tt_icb_loader.py FILE.csv                  build talking_therapies_by_icb.csv
  python3 tt_icb_loader.py FILE.csv --list-measures  show the measure names in the file

Output, one row per ICB:
  icb_region, tt_pct_within_6wks, tt_pct_within_18wks, tt_rank_6wks (1 = best of 42),
  tt_period, plus the RTT columns. Mental health waits are shown as percentages and ranks,
  not as a mean in weeks, because that is what NHS England publishes.

The NHS file's column and measure names have changed between releases, so columns are found by
pattern, and the script stops with a clear message instead of guessing if a measure is missing.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RTT = HERE / "rtt_by_icb_real.csv"
OUT = HERE / "talking_therapies_by_icb.csv"


class LoaderError(Exception):
    pass


def norm_icb(name: str) -> str:
    """'NHS Buckinghamshire, Oxfordshire and Berkshire West Integrated Care Board' -> 'BUCKINGHAMSHIRE OXFORDSHIRE BERKSHIRE WEST'"""
    s = str(name).upper().replace("&", " AND ")
    s = re.sub(r"\b(NHS|INTEGRATED CARE BOARD|ICB|THE|AND|OF)\b", " ", s)
    s = re.sub(r"[^A-Z ]", " ", s)
    return " ".join(s.split())


def _col(df: pd.DataFrame, *patterns: str, required: bool = True) -> str | None:
    for p in patterns:
        for c in df.columns:
            if re.fullmatch(p, str(c).strip(), flags=re.I):
                return c
    for p in patterns:
        for c in df.columns:
            if re.search(p, str(c), flags=re.I):
                return c
    if required:
        raise LoaderError(f"No column like {patterns} in the file. Columns found: {list(df.columns)}")
    return None


def to_long(df: pd.DataFrame) -> pd.DataFrame:
    """Return columns: level, org_name, period, measure, value."""
    level = _col(df, r"GROUP_TYPE", r"ORG_TYPE", r"ORGANISATION_TYPE", r"LEVEL", r"BREAKDOWN")
    name = _col(df, r"ORG_NAME1?", r"ORGANISATION_NAME", r"ORG_NAME.*", r".*NAME.*")
    period = _col(df, r"REPORTING_PERIOD_END", r"REPORTING_PERIOD.*", r".*PERIOD.*", required=False)
    measure = _col(df, r"MEASURE_NAME", r"MEASURE_ID", r"MEASURE", required=False)
    value = _col(df, r"MEASURE_VALUE", r"VALUE", required=False)
    keep = {level: "level", name: "org_name"}
    if period:
        keep[period] = "period"
    if measure and value:                                   # long format: one row per measure
        out = df[list(keep) + [measure, value]].rename(columns={**keep, measure: "measure", value: "value"})
    else:                                                   # wide format: one column per measure
        out = df.rename(columns=keep).melt(id_vars=list(keep.values()), var_name="measure", value_name="value")
    if "period" not in out:
        out["period"] = ""
    out["value"] = pd.to_numeric(out["value"].astype(str).str.replace(",", "").str.strip(), errors="coerce")
    return out


def _measure(names, *must: str, avoid: tuple = ()) -> str | None:
    for n in names:
        low = n.lower().replace(" ", "").replace("_", "")
        if all(m in low for m in must) and not any(a in low for a in avoid):
            return n
    return None


def pick_measures(measures) -> dict:
    """Find the 6 and 18 week percentage measures, or the counts to compute them from."""
    names = sorted({str(m) for m in measures})
    pct6 = _measure(names, "percentage", "6weeks", avoid=("18weeks",)) or _measure(names, "pct", "6weeks", avoid=("18weeks",))
    pct18 = _measure(names, "percentage", "18weeks") or _measure(names, "pct", "18weeks")
    if pct6 and pct18:
        return {"pct6": pct6, "pct18": pct18}
    c6 = _measure(names, "count", "finished", "6weeks", avoid=("18weeks", "percentage"))
    c18 = _measure(names, "count", "finished", "18weeks", avoid=("percentage",))
    total = _measure(names, "count", "finishedcourse", avoid=("weeks", "percentage"))
    if c6 and c18 and total:
        return {"c6": c6, "c18": c18, "total": total}
    raise LoaderError("Could not find the 6 and 18 week measures. Run with --list-measures and tell me "
                      "which names hold them. Measure names found: " + "; ".join(names[:40]))


def load_tt(path: str | Path) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(path, dtype=str, encoding_errors="replace")
    long = to_long(df)
    found = pick_measures(long["measure"].unique())
    is_icb = long["level"].str.contains(r"ICB|Integrated Care Board", case=False, na=False) & \
        ~long["level"].str.contains(r"Sub", case=False, na=False)
    latest = long["period"].max()
    rows = long[is_icb & (long["period"] == latest)]
    wide = rows.pivot_table(index="org_name", columns="measure", values="value", aggfunc="sum")
    if "pct6" in found:
        pct6, pct18 = wide[found["pct6"]], wide[found["pct18"]]
    else:
        pct6 = 100 * wide[found["c6"]] / wide[found["total"]]
        pct18 = 100 * wide[found["c18"]] / wide[found["total"]]
    out = pd.DataFrame({"tt_name": wide.index, "tt_pct_within_6wks": pct6.round(1).values,
                        "tt_pct_within_18wks": pct18.round(1).values, "tt_period": latest})
    england = long[long["level"].str.contains("England", case=False, na=False) & (long["period"] == latest)]
    eng = england.groupby("measure")["value"].sum()
    if "pct6" in found and found["pct6"] in eng:
        found["england"] = (round(eng[found["pct6"]], 1), round(eng[found["pct18"]], 1))
    elif "c6" in found and found["total"] in eng and eng[found["total"]]:
        found["england"] = (round(100 * eng[found["c6"]] / eng[found["total"]], 1),
                            round(100 * eng[found["c18"]] / eng[found["total"]], 1))
    return out.dropna(subset=["tt_pct_within_6wks"]), found


def join_rtt(tt: pd.DataFrame, rtt_path: str | Path = RTT) -> pd.DataFrame:
    rtt = pd.read_csv(rtt_path)
    rtt["key"] = rtt["icb_region"].map(norm_icb)
    tt = tt.assign(key=tt["tt_name"].map(norm_icb))
    merged = rtt.merge(tt.drop(columns="tt_name"), on="key", how="left", validate="one_to_one")
    missing = merged.loc[merged["tt_pct_within_6wks"].isna(), "icb_region"].tolist()
    unused = sorted(set(tt["key"]) - set(rtt["key"]))
    if missing:
        raise LoaderError(f"{len(missing)} ICBs did not match. Not matched in RTT: {missing}. "
                          f"Unused names in the Talking Therapies file: {unused}")
    merged["tt_rank_6wks"] = merged["tt_pct_within_6wks"].rank(ascending=False, method="min").astype(int)
    return merged.drop(columns="key").sort_values("tt_rank_6wks")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    path = argv[0]
    if "--list-measures" in argv:
        long = to_long(pd.read_csv(path, dtype=str, encoding_errors="replace"))
        print("\n".join(sorted({str(m) for m in long["measure"].unique()})))
        return 0
    try:
        tt, found = load_tt(path)
        merged = join_rtt(tt)
    except LoaderError as e:
        print("Stopped:", e)
        return 2
    merged.to_csv(OUT, index=False)
    print(f"Measures used: {found}")
    print(f"Period: {tt['tt_period'].iloc[0]}. ICBs joined: {len(merged)} of 42. Saved {OUT.name}")
    if "england" in found:
        print(f"England check: {found['england'][0]}% within 6 weeks, {found['england'][1]}% within 18 weeks "
              "(compare with the published national figure before using).")
    print(merged[["icb_region", "tt_pct_within_6wks", "tt_pct_within_18wks", "tt_rank_6wks"]].head(5).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
