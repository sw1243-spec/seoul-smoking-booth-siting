"""4단계 — 금연구역 버퍼를 빼서 '흡연 가능 영역' 만들기.

2024년에는 QGIS 에서 시설 포인트마다 버퍼를 두르고, 구 경계에서 그 합집합을
차집합(difference)으로 뺐습니다. 여기서는 같은 연산을 geopandas 로 합니다.

**개선점**: 2024년에는 EPSG:4326(도 단위) 위에서 버퍼를 걸어야 해서
위도 37도 기준으로 10m→0.000101도, 60m→0.000609도로 환산해 넣었습니다.
이 근사는 경도 방향과 위도 방향의 실제 거리가 달라 버퍼가 타원으로 찌그러집니다.
이 모듈은 EPSG:5181(미터) 에서 버퍼링하므로 환산도, 왜곡도 없습니다.

.. note::
   이 단계는 **시설 포인트 좌표**가 필요합니다. 2024년 작업의 포인트 레이어는
   남아있지 않아 (그리드별 집계 개수만 보존됨) 기본 실행에서는 건너뜁니다.
   ``data/raw/points/`` 에 파일을 넣으면 자동으로 켜집니다 —
   형식은 ``data/raw/points/README.md`` 참고.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

from .config import Config

# 포인트 파일에서 찾을 위경도 컬럼 후보
LON_CANDIDATES = ("lon", "lng", "longitude", "경도", "x", "X")
LAT_CANDIDATES = ("lat", "latitude", "위도", "y", "Y")


def _pick(columns, candidates) -> str | None:
    lowered = {str(c).strip().lower(): c for c in columns}
    for cand in candidates:
        if cand.lower() in lowered:
            return lowered[cand.lower()]
    return None


def load_points(cfg: Config, facility: str) -> gpd.GeoDataFrame | None:
    """``data/raw/points/<시설명>.csv`` 또는 ``.geojson`` 을 읽습니다. 없으면 None."""
    base = cfg.data_points

    geo = base / f"{facility}.geojson"
    if geo.exists():
        return gpd.read_file(geo).to_crs(cfg.working_crs)

    csv = base / f"{facility}.csv"
    if not csv.exists():
        return None

    df = pd.read_csv(csv)
    lon_col = _pick(df.columns, LON_CANDIDATES)
    lat_col = _pick(df.columns, LAT_CANDIDATES)
    if lon_col is None or lat_col is None:
        raise ValueError(
            f"{csv.name}: 위경도 컬럼을 못 찾았습니다. "
            f"{LON_CANDIDATES} / {LAT_CANDIDATES} 중 하나를 써주세요."
        )

    df = df.dropna(subset=[lon_col, lat_col])
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
        crs="EPSG:4326",
    )
    return gdf.to_crs(cfg.working_crs)


def available_point_layers(cfg: Config) -> list[str]:
    """버퍼 대상 중 실제로 포인트 파일이 준비된 시설 목록."""
    return [f for f in cfg.buffers_m if load_points(cfg, f) is not None]


def build_exclusion_zone(cfg: Config, facilities: list[str] | None = None) -> gpd.GeoDataFrame | None:
    """금연구역 버퍼 전체의 합집합. 포인트가 하나도 없으면 None."""
    targets = facilities if facilities is not None else list(cfg.buffers_m)

    pieces = []
    for facility in targets:
        pts = load_points(cfg, facility)
        if pts is None or pts.empty:
            continue
        radius = cfg.buffers_m[facility]
        buffered = pts.geometry.buffer(radius)
        pieces.append(
            gpd.GeoDataFrame(
                {"facility": facility, "radius_m": radius},
                geometry=[buffered.union_all()],
                crs=cfg.working_crs,
            )
        )

    if not pieces:
        return None
    return gpd.GeoDataFrame(pd.concat(pieces, ignore_index=True), crs=cfg.working_crs)


def smokable_area(
    cfg: Config,
    area: gpd.GeoDataFrame,
    exclusion: gpd.GeoDataFrame | None = None,
) -> gpd.GeoDataFrame:
    """대상 영역에서 금연구역을 뺀 '흡연 가능 영역'.

    ``exclusion`` 을 주지 않으면 ``data/raw/points/`` 에서 만들어 씁니다.
    뺄 것이 없으면 입력 영역을 그대로 돌려줍니다.
    """
    zone = exclusion if exclusion is not None else build_exclusion_zone(cfg)
    if zone is None:
        return area.copy()

    merged = zone.geometry.union_all()
    out = area.copy()
    out["geometry"] = out.geometry.difference(merged)
    return out[~out.geometry.is_empty].copy()


def smokable_ratio(cfg: Config, cells: gpd.GeoDataFrame) -> pd.Series:
    """셀별로 흡연 가능 면적이 전체 면적의 몇 %인지.

    점수에 곱해 '설치할 자리가 실제로 남아있는지' 를 반영할 때 씁니다.
    """
    zone = build_exclusion_zone(cfg)
    if zone is None:
        return pd.Series(1.0, index=cells.index)

    merged = zone.geometry.union_all()
    remaining = cells.geometry.difference(merged).area
    return (remaining / cells.geometry.area).clip(0.0, 1.0)


def write_geojson(gdf: gpd.GeoDataFrame, path: str | Path, cfg: Config) -> Path:
    """출력 좌표계(WGS84)로 변환해 GeoJSON 으로 저장."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_crs(cfg.output_crs).to_file(p, driver="GeoJSON")
    return p
