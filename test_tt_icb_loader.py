"""Tests for tt_icb_loader with made-up numbers in the shapes the NHS file uses."""
import pandas as pd
import pytest

from tt_icb_loader import LoaderError, join_rtt, load_tt, norm_icb

RTT = pd.read_csv("rtt_by_icb_real.csv")
NAMES = [n.replace("NHS ", "").replace(" INTEGRATED CARE BOARD", " ICB").title() for n in RTT["icb_region"]]


def long_file(tmp_path, counts=False, drop_one=False):
    rows = []
    for period in ("2026-08-31", "2026-09-30"):
        for i, name in enumerate(NAMES[:-1] if drop_one else NAMES):
            total, w6, w18 = 1000, 800 + i, 980
            if counts:
                ms = {"Count_FinishedCourseTreatment": total, "Count_FinishedCourseTreatmentWaited6Weeks": w6,
                      "Count_FinishedCourseTreatmentWaited18Weeks": w18}
            else:
                ms = {"Percentage_FirstTreatment6WeeksFinishedCourseTreatment": 100 * w6 / total,
                      "Percentage_FirstTreatment18WeeksFinishedCourseTreatment": 100 * w18 / total}
            for m, v in ms.items():
                rows.append({"REPORTING_PERIOD_END": period, "GROUP_TYPE": "ICB", "ORG_NAME1": name,
                             "MEASURE_NAME": m, "MEASURE_VALUE": v})
                rows.append({"REPORTING_PERIOD_END": period, "GROUP_TYPE": "Sub-ICB", "ORG_NAME1": name + " Sub",
                             "MEASURE_NAME": m, "MEASURE_VALUE": 1})
    f = tmp_path / "tt.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    return f


def test_norm_matches_both_spellings():
    assert norm_icb("NHS Buckinghamshire, Oxfordshire and Berkshire West Integrated Care Board") == \
        norm_icb("Buckinghamshire, Oxfordshire & Berkshire West ICB")


@pytest.mark.parametrize("counts", [False, True])
def test_joins_all_42_latest_period_and_ranks(tmp_path, counts):
    tt, found = load_tt(long_file(tmp_path, counts))
    out = join_rtt(tt)
    assert len(out) == 42 and out["tt_pct_within_6wks"].notna().all()
    assert set(tt["tt_period"]) == {"2026-09-30"}
    assert out.iloc[0]["tt_rank_6wks"] == 1 and out["tt_pct_within_18wks"].eq(98.0).all()
    assert out.iloc[0]["tt_pct_within_6wks"] == out["tt_pct_within_6wks"].max()


def test_missing_icb_stops_with_names(tmp_path):
    tt, _ = load_tt(long_file(tmp_path, drop_one=True))
    with pytest.raises(LoaderError, match="did not match"):
        join_rtt(tt)


def test_unknown_measures_stop_instead_of_guessing(tmp_path):
    f = tmp_path / "bad.csv"
    pd.DataFrame([{"GROUP_TYPE": "ICB", "ORG_NAME1": "X", "MEASURE_NAME": "Referrals", "MEASURE_VALUE": 5}]).to_csv(f, index=False)
    with pytest.raises(LoaderError, match="list-measures"):
        load_tt(f)
