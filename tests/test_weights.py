"""가중치 산출 방식들에 대한 검증."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import load_config, weights
from smoking_booth.data import load_grid_counts


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def counts(cfg):
    return load_grid_counts(cfg)


@pytest.mark.parametrize("method", ["report", "rf", "entropy", "equal"])
def test_weights_sum_to_one(cfg, counts, method):
    wr = weights.compute_weights(cfg, counts, method)
    assert wr.weights.sum() == pytest.approx(1.0, abs=1e-4)


@pytest.mark.parametrize("method", ["report", "rf", "entropy", "equal"])
def test_weights_cover_exactly_the_demand_features(cfg, counts, method):
    wr = weights.compute_weights(cfg, counts, method)
    assert list(wr.weights.index) == cfg.demand_features


@pytest.mark.parametrize("method", ["report", "rf", "entropy", "equal"])
def test_weights_non_negative(cfg, counts, method):
    wr = weights.compute_weights(cfg, counts, method)
    assert (wr.weights >= 0).all()


def test_report_weights_match_config_table(cfg, counts):
    wr = weights.weights_report(cfg, counts)
    assert wr.weights["버스정류장"] == pytest.approx(0.149292)
    assert wr.weights["노래방"] == pytest.approx(0.126564)
    # 본문 오타(0.45455)가 아니라 요약본의 0.045455 를 써야 합계가 1이 됩니다.
    assert wr.weights["주차장"] == pytest.approx(0.045455)


def test_report_weights_ranking_matches_table_4(cfg, counts):
    """보고서 표 4 의 중요도 순서와 일치하는지."""
    expected = [
        "버스정류장", "노래방", "유흥주점", "숙박업", "지하철역",
        "단란주점", "병의원", "pc방",
    ]
    got = weights.weights_report(cfg, counts).weights.sort_values(ascending=False)
    assert list(got.index[: len(expected)]) == expected


def test_equal_weights_are_uniform(cfg, counts):
    wr = weights.weights_equal(cfg, counts)
    assert wr.weights.nunique() == 1
    assert wr.weights.iloc[0] == pytest.approx(1 / len(cfg.demand_features))


def test_random_forest_is_deterministic(cfg, counts):
    a = weights.weights_random_forest(cfg, counts).weights
    b = weights.weights_random_forest(cfg, counts).weights
    assert (a == b).all(), "random_state 가 고정돼 있으면 결과가 같아야 합니다"


def test_random_forest_reports_target_description(cfg, counts):
    wr = weights.weights_random_forest(cfg, counts)
    assert "흡연 수요량" in wr.detail["target"]
    assert wr.detail["n_samples"] == 298


def test_unknown_method_raises(cfg, counts):
    with pytest.raises(ValueError, match="알 수 없는 가중치 방식"):
        weights.compute_weights(cfg, counts, "nope")
