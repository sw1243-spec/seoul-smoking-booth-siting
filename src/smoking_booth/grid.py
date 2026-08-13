"""500m 그리드 재구성.

2024년에는 QGIS 의 '벡터 격자 생성' 으로 서울 전역에 500m 격자를 만들고,
자치구 경계로 잘라 쓴 뒤 속성 테이블을 엑셀로 내보냈습니다.
그 엑셀에는 셀 경계 좌표(left/top/right/bottom)와 row/col 인덱스가 남아 있어서,
격자 정의 자체를 코드로 복원할 수 있습니다.

복원한 규칙 (3개 구 298개 셀 전부에서 검증됨 — tests/test_grid.py):

    left  = origin_x + col_index * 500
    top   = origin_y - row_index * 500
    id    = col_index * 61 + row_index + 1

즉 서울 격자는 세로 61행짜리이고, id 는 좌상단에서 열 우선(column-major)으로
1부터 매겨집니다.
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from .config import Config


def cell_bounds(cfg: Config, row_index: int, col_index: int) -> tuple[float, float, float, float]:
    """(row, col) → (left, bottom, right, top) in EPSG:5181."""
    ox, oy = cfg.grid_origin
    size = cfg.cell_size
    left = ox + col_index * size
    top = oy - row_index * size
    return left, top - size, left + size, top


def cell_id(cfg: Config, row_index: int, col_index: int) -> int:
    """(row, col) → 그리드 id."""
    return col_index * cfg.n_rows + row_index + 1


def id_to_row_col(cfg: Config, grid_id: int) -> tuple[int, int]:
    """그리드 id → (row_index, col_index). :func:`cell_id` 의 역함수."""
    zero_based = int(grid_id) - 1
    col_index, row_index = divmod(zero_based, cfg.n_rows)
    return row_index, col_index


def to_geodataframe(cfg: Config, counts: pd.DataFrame, *, from_id: bool = False) -> gpd.GeoDataFrame:
    """그리드 개수 테이블에 폴리곤 geometry 를 붙입니다.

    Parameters
    ----------
    from_id:
        True 면 엑셀의 좌표 컬럼을 무시하고 id 만으로 셀을 재생성합니다.
        복원한 격자 규칙이 맞는지 교차검증할 때 씁니다.
    """
    df = counts.copy()

    if from_id:
        rc = [id_to_row_col(cfg, i) for i in df["id"]]
        bounds = [cell_bounds(cfg, r, c) for r, c in rc]
    else:
        bounds = [
            (r.left, r.bottom, r.right, r.top)
            for r in df.itertuples()
        ]

    geometry = [box(*b) for b in bounds]
    return gpd.GeoDataFrame(df, geometry=geometry, crs=cfg.working_crs)


def seoul_grid(cfg: Config, n_cols: int = 74) -> gpd.GeoDataFrame:
    """서울 전역을 덮는 61 x n_cols 격자 전체를 생성합니다.

    자치구 경계로 자르지 않은 '원판' 격자입니다. 경계 shapefile 을
    `data/raw/points/` 에 넣어두면 :func:`clip_to_boundary` 로 잘라 쓸 수 있습니다.
    """
    records = []
    for col in range(n_cols):
        for row in range(cfg.n_rows):
            left, bottom, right, top = cell_bounds(cfg, row, col)
            records.append(
                {
                    "id": cell_id(cfg, row, col),
                    "row_index": row,
                    "col_index": col,
                    "left": left,
                    "top": top,
                    "right": right,
                    "bottom": bottom,
                    "geometry": box(left, bottom, right, top),
                }
            )
    return gpd.GeoDataFrame(records, crs=cfg.working_crs)


def clip_to_boundary(grid: gpd.GeoDataFrame, boundary: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """격자에서 경계 폴리곤과 겹치는 셀만 남깁니다 (2024년의 '구별 그리드 추출' 단계)."""
    boundary = boundary.to_crs(grid.crs)
    keep = gpd.sjoin(grid, boundary[["geometry"]], how="inner", predicate="intersects")
    return grid.loc[sorted(set(keep.index))].copy()
