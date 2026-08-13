"""docs/weighting-analysis.md 가 주장하는 내용에 대한 검증.

문서에 적힌 진단이 코드 변경으로 조용히 틀려지는 것을 막습니다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import analysis, load_config, weights
from smoking_booth.data import load_grid_counts


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def counts(cfg):
    return load_grid_counts(cfg)


@pytest.fixture(scope="module")
def wr(cfg, counts):
    return weights.weights_report(cfg, counts)


# --- 2번: 개수 스케일이 가중치를 압도한다 --------------------------------
def test_count_scale_spread_dwarfs_weight_spread(cfg, counts, wr):
    scale = analysis.feature_scale_table(cfg, counts, wr)
    weight_ratio = scale["weight"].max() / scale["weight"].min()
    count_ratio = scale["count_mean"].max() / scale["count_mean"].min()
    assert weight_ratio < 5, "가중치 편차는 작습니다"
    assert count_ratio > 100, "개수 편차는 100배가 넘습니다"


def test_contribution_shares_sum_to_100(cfg, counts, wr):
    b = analysis.contribution_breakdown(cfg, counts, wr)
    assert b["contribution_pct"].sum() == pytest.approx(100.0, abs=1e-6)
    assert b["weight_pct"].sum() == pytest.approx(100.0, abs=1e-6)


def test_weight_rank_and_contribution_rank_disagree(cfg, counts, wr):
    """중요도 순위와 실제 기여 순위가 뒤집힌 변수가 여럿 있어야 합니다."""
    b = analysis.contribution_breakdown(cfg, counts, wr)
    flipped = b[b["rank_gap"].abs() >= 3]
    assert len(flipped) >= 4, f"3계단 이상 뒤집힌 변수: {list(flipped.index)}"


def test_top_weighted_feature_is_not_top_contributor(cfg, counts, wr):
    """가중치 1위는 버스정류장이지만 기여 1위는 병의원입니다."""
    b = analysis.contribution_breakdown(cfg, counts, wr)
    assert b["weight"].idxmax() == "버스정류장"
    assert b["contribution"].idxmax() == "병의원"


def test_lowest_weighted_feature_still_contributes_heavily(cfg, counts, wr):
    """중요도 꼴찌인 주차장이 개수 덕에 상위권 기여를 합니다."""
    b = analysis.contribution_breakdown(cfg, counts, wr)
    assert b.loc["주차장", "weight_rank"] == len(b)
    assert b.loc["주차장", "contribution_rank"] <= 5


def test_subway_weight_is_wasted(cfg, counts, wr):
    """지하철역은 가중치가 5위인데 기여는 1% 미만입니다 (셀당 평균 0.08개)."""
    b = analysis.contribution_breakdown(cfg, counts, wr)
    assert b.loc["지하철역", "weight_rank"] <= 5
    assert b.loc["지하철역", "contribution_pct"] < 1.0


# --- 3번: 가중치를 빼도 결과가 같다 --------------------------------------
def test_weighted_score_tracks_unweighted_sum(cfg, counts, wr):
    base = analysis.naive_baseline(cfg, counts, wr)
    assert base["spearman"] > 0.99, "가중치가 순위를 거의 바꾸지 못합니다"


def test_unweighted_baseline_keeps_almost_all_sites(cfg, counts, wr):
    base = analysis.naive_baseline(cfg, counts, wr)
    assert base["overlap"] >= base["n_sites"] - 1


def test_unweighted_sum_reproduces_all_2024_sites(cfg, counts):
    """가중치 없는 단순 합산이 2024년 9곳을 전부 재현합니다."""
    cmp = analysis.scheme_comparison(cfg, counts).set_index("method")
    total = int(cmp.loc[analysis.NAIVE, "of"])
    assert int(cmp.loc[analysis.NAIVE, "matches_2024"]) == total


def test_equal_weights_match_unweighted_sum(cfg, counts):
    """균등 가중은 단순 합산에 상수를 곱한 것이므로 순위가 같아야 합니다."""
    cmp = analysis.scheme_comparison(cfg, counts).set_index("method")
    for district in cfg.reported_top_ids:
        assert cmp.loc["equal", district] == cmp.loc[analysis.NAIVE, district]


# --- 4번: 정규화가 더 민감하다 -------------------------------------------
def test_normalization_changes_results_more_than_weighting(cfg, counts, wr):
    districts = list(cfg.reported_top_ids)
    by_weight = analysis.scheme_comparison(cfg, counts)[districts].drop_duplicates()
    by_norm = analysis.normalization_sensitivity(cfg, counts, wr)[districts].drop_duplicates()
    assert len(by_norm) >= len(by_weight)


def test_geumcheon_top_cell_is_an_artifact_of_raw_counts(cfg, counts, wr):
    """1269번은 원시 개수에서만 1위이고, 정규화하면 상위 3위 밖으로 밀립니다."""
    norm = analysis.normalization_sensitivity(cfg, counts, wr).set_index("normalization")
    assert "1269" in norm.loc["raw counts", "금천구"]
    for mode in ["minmax", "zscore", "log1p", "sqrt"]:
        assert "1269" not in norm.loc[mode, "금천구"], f"{mode} 에서 1269 등장"


# --- 5번: 입지별 안정성 ---------------------------------------------------
def test_stability_covers_all_ten_combinations(cfg, counts, wr):
    stab = analysis.site_stability(cfg, counts, wr)
    assert set(stab["of"]) == {10}, "가중치 5 × 정규화 5"
    assert set(stab["district"]) == set(cfg.reported_top_ids)
    # 각 구에서 (조합 수 × 상위 3칸) 만큼의 등장이 배분돼야 합니다
    for _, g in stab.groupby("district"):
        assert g["appearances"].sum() == 10 * cfg.top_n_sites


def test_always_selected_cells(cfg, counts, wr):
    """10가지 조합 전부에서 상위 3위에 드는 셀."""
    stab = analysis.site_stability(cfg, counts, wr)
    always = stab[stab["appearances"] == stab["of"]]
    got = {d: sorted(g["id"]) for d, g in always.groupby("district")}
    assert got == {"강북구": [2760], "중랑구": [3440, 3561], "금천구": [1331]}


def test_jungnang_is_the_most_stable_district(cfg, counts, wr):
    """중랑구는 보고서 3칸이 모두 9/10 이상으로 등장합니다."""
    stab = analysis.site_stability(cfg, counts, wr).set_index(["district", "id"])
    for cell in cfg.reported_top_ids["중랑구"]:
        assert stab.loc[("중랑구", cell), "appearances"] >= 9


def test_geumcheon_recommendations_are_weak(cfg, counts, wr):
    """금천구는 1331 말고는 방법론에 따라 흔들립니다."""
    stab = analysis.site_stability(cfg, counts, wr).set_index(["district", "id"])
    assert stab.loc[("금천구", 1331), "appearances"] == 10
    assert stab.loc[("금천구", 1269), "appearances"] < 8
    assert stab.loc[("금천구", 1517), "appearances"] < 5
