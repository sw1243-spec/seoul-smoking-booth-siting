"""점수 계산과 2024년 결과 대조에 대한 회귀 테스트."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import districts, load_config, scoring, weights
from smoking_booth.data import load_grid_counts


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def counts(cfg):
    return load_grid_counts(cfg)


@pytest.fixture(scope="module")
def scored(cfg, counts):
    wr = weights.weights_report(cfg, counts)
    return scoring.score_grid(cfg, counts, wr)


# --- 구 선정 --------------------------------------------------------------
def test_top_three_districts_match_report(cfg):
    _, chosen = districts.select_top_districts(cfg)
    assert chosen == ["강북구", "중랑구", "금천구"]


def test_district_demand_values_match_report(cfg):
    ranked = districts.rank_districts(cfg).set_index("district")["demand"]
    assert ranked["강북구"] == pytest.approx(20.308929, abs=1e-6)
    assert ranked["중랑구"] == pytest.approx(18.528316, abs=1e-6)
    assert ranked["금천구"] == pytest.approx(18.417838, abs=1e-6)


# --- 점수 계산 ------------------------------------------------------------
def test_score_is_weighted_sum_of_raw_counts(cfg, counts, scored):
    """점수 = Σ(가중치 × 원시 개수) 를 한 행에 대해 손으로 검산."""
    w = weights.weights_report(cfg, counts).weights
    row = scored.iloc[0]
    expected = sum(w[f] * row[f] for f in cfg.demand_features)
    assert row["score"] == pytest.approx(expected, abs=1e-9)


def test_empty_cell_scores_zero(cfg, scored):
    empty = scored[scored[cfg.demand_features].sum(axis=1) == 0]
    assert len(empty) > 0
    assert (empty["score"] == 0).all()


def test_scores_are_non_negative(scored):
    assert (scored["score"] >= 0).all()


def test_rank_is_consistent_with_score(scored):
    for _, grp in scored.groupby("district"):
        ordered = grp.sort_values("rank_in_district")["score"].to_numpy()
        assert (ordered[:-1] >= ordered[1:]).all()


# --- 2024년 결과 대조 -----------------------------------------------------
def test_gangbuk_top3_matches_report_exactly(cfg, scored):
    """강북구는 상위 3개 그리드가 순서까지 보고서와 일치합니다."""
    top = scored[scored["district"] == "강북구"].nlargest(3, "score")["id"].tolist()
    assert top == [2759, 2760, 2820]


def test_jungnang_top3_is_same_set_as_report(cfg, scored):
    """중랑구는 같은 3개 셀이 나오되 1·2위 순서가 뒤바뀝니다."""
    top = scored[scored["district"] == "중랑구"].nlargest(3, "score")["id"].tolist()
    assert set(top) == {3561, 3440, 3443}


def test_overall_agreement_is_at_least_8_of_9(cfg, scored):
    agree = scoring.agreement_with_report(scored, cfg.reported_top_ids)
    assert agree["일치 개수"].sum() >= 8


def test_score_regression_values(cfg, scored):
    """점수 자체에 대한 회귀 고정값 — 계산이 바뀌면 여기서 잡힙니다."""
    by_id = scored.set_index("id")["score"]
    assert by_id[2759] == pytest.approx(20.028170, abs=1e-6)
    assert by_id[2760] == pytest.approx(17.885809, abs=1e-6)
    assert by_id[3440] == pytest.approx(11.831899, abs=1e-6)
    assert by_id[1269] == pytest.approx(11.058671, abs=1e-6)


# --- 좌표 변환 ------------------------------------------------------------
def test_centroids_land_inside_seoul(cfg, scored):
    out = scoring.centroids_wgs84(cfg, scored)
    assert out["lon"].between(126.7, 127.3).all()
    assert out["lat"].between(37.4, 37.7).all()


def test_gangbuk_2759_centroid_matches_roadview_location(cfg, scored):
    """보고서 로드뷰가 가리킨 강북구 수유동 한천로148길 부근이어야 합니다."""
    out = scoring.centroids_wgs84(cfg, scored).set_index("id")
    assert out.loc[2759, "lon"] == pytest.approx(127.022, abs=0.002)
    assert out.loc[2759, "lat"] == pytest.approx(37.6406, abs=0.002)


# --- 정규화 옵션 ----------------------------------------------------------
@pytest.mark.parametrize("mode", ["minmax", "zscore", "log1p", "sqrt"])
def test_normalization_modes_run(cfg, counts, mode):
    wr = weights.weights_report(cfg, counts)
    out = scoring.score_grid(cfg, counts, wr, normalize=mode)
    assert out["score"].notna().all()


def test_unknown_normalization_raises(cfg, counts):
    wr = weights.weights_report(cfg, counts)
    with pytest.raises(ValueError, match="알 수 없는 normalize"):
        scoring.score_grid(cfg, counts, wr, normalize="bogus")


def test_top_sites_returns_n_per_district(cfg, scored):
    top = scoring.top_sites(cfg, scored, 3)
    assert len(top) == 9
    assert (top.groupby("district").size() == 3).all()
