"""격자 정의 복원이 2024년 QGIS 출력과 정확히 일치하는지 검증."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import grid, load_config
from smoking_booth.data import load_grid_counts


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def counts(cfg):
    return load_grid_counts(cfg)


def test_all_three_districts_loaded(counts):
    assert set(counts["district"]) == {"강북구", "중랑구", "금천구"}
    assert len(counts) == 298


def test_id_formula_matches_every_row(cfg, counts):
    """id = col_index * 61 + row_index + 1 이 298개 셀 전부에서 성립."""
    for r in counts.itertuples():
        assert grid.cell_id(cfg, r.row_index, r.col_index) == r.id, f"id {r.id} 불일치"


def test_id_roundtrip(cfg, counts):
    for grid_id in counts["id"]:
        row, col = grid.id_to_row_col(cfg, grid_id)
        assert grid.cell_id(cfg, row, col) == grid_id


def test_bounds_formula_matches_xlsx(cfg, counts):
    """복원한 원점/셀크기로 계산한 경계가 엑셀 좌표와 완전히 일치."""
    for r in counts.itertuples():
        left, bottom, right, top = grid.cell_bounds(cfg, r.row_index, r.col_index)
        assert left == pytest.approx(r.left, abs=1e-6)
        assert top == pytest.approx(r.top, abs=1e-6)
        assert right == pytest.approx(r.right, abs=1e-6)
        assert bottom == pytest.approx(r.bottom, abs=1e-6)


def test_cells_are_500m_squares(cfg, counts):
    for r in counts.itertuples():
        assert r.right - r.left == pytest.approx(cfg.cell_size, abs=1e-6)
        assert r.top - r.bottom == pytest.approx(cfg.cell_size, abs=1e-6)


def test_geometry_from_id_equals_geometry_from_xlsx(cfg, counts):
    from_xlsx = grid.to_geodataframe(cfg, counts)
    from_rule = grid.to_geodataframe(cfg, counts, from_id=True)
    assert from_xlsx.crs == from_rule.crs
    diff = (from_xlsx.geometry.bounds - from_rule.geometry.bounds).abs().to_numpy().max()
    assert diff == pytest.approx(0.0, abs=1e-6)


def test_cell_area_is_250000_sqm(cfg, counts):
    gdf = grid.to_geodataframe(cfg, counts)
    assert gdf.geometry.area.min() == pytest.approx(250_000.0, rel=1e-9)


def test_seoul_grid_contains_all_observed_cells(cfg, counts):
    """전역 격자를 생성하면 3개 구의 셀 id 를 모두 포함해야 합니다."""
    full = grid.seoul_grid(cfg)
    assert set(counts["id"]).issubset(set(full["id"]))
