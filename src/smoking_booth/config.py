"""config.yaml 로딩.

파라미터를 코드에 박아두지 않고 한 곳에서 관리하기 위한 얇은 래퍼입니다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

# src/smoking_booth/config.py → 저장소 루트
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config.yaml"


@dataclass(frozen=True)
class Config:
    """config.yaml 의 내용과 저장소 표준 경로."""

    raw: dict[str, Any]
    path: Path = DEFAULT_CONFIG_PATH

    # --- 자주 쓰는 값들에 대한 접근자 -------------------------------------
    @property
    def working_crs(self) -> str:
        return self.raw["crs"]["working"]

    @property
    def output_crs(self) -> str:
        return self.raw["crs"]["output"]

    @property
    def cell_size(self) -> float:
        return float(self.raw["grid"]["cell_size_m"])

    @property
    def grid_origin(self) -> tuple[float, float]:
        g = self.raw["grid"]
        return float(g["origin_x"]), float(g["origin_y"])

    @property
    def n_rows(self) -> int:
        return int(self.raw["grid"]["n_rows"])

    @property
    def demand_features(self) -> list[str]:
        return list(self.raw["features"]["demand"])

    @property
    def excluded_features(self) -> list[str]:
        return list(self.raw["features"]["excluded"])

    @property
    def buffers_m(self) -> dict[str, float]:
        return {k: float(v) for k, v in self.raw["buffers_m"].items()}

    @property
    def report_importances(self) -> dict[str, float]:
        return {k: float(v) for k, v in self.raw["report_importances"].items()}

    @property
    def districts(self) -> dict[str, str]:
        """{'gangbuk': '강북구', ...} — 파일 슬러그에서 구 이름으로."""
        return dict(self.raw["districts"]["count_files"])

    @property
    def top_n_districts(self) -> int:
        return int(self.raw["districts"]["top_n"])

    @property
    def top_n_sites(self) -> int:
        return int(self.raw["output"]["top_n_sites"])

    @property
    def language(self) -> str:
        """그림·지도 라벨 언어 (ko | en)."""
        return str(self.raw["output"].get("language", "ko"))

    @property
    def weighting_method(self) -> str:
        return str(self.raw["weighting"]["method"])

    @property
    def weighting_compare(self) -> list[str]:
        return list(self.raw["weighting"]["compare"])

    @property
    def rf_params(self) -> dict[str, Any]:
        p = dict(self.raw["random_forest"])
        p.pop("baseline", None)
        p.pop("grid_search", None)
        return p

    @property
    def rf_baseline_params(self) -> dict[str, Any]:
        return dict(self.raw["random_forest"]["baseline"])

    @property
    def rf_grid_search(self) -> dict[str, Any]:
        return dict(self.raw["random_forest"]["grid_search"])

    @property
    def reported_results(self) -> dict[str, list[dict[str, Any]]]:
        """보고서 표 5~8 의 확정 결과 (대조 검증용 정답지)."""
        return {k: list(v) for k, v in self.raw["reported_results"].items()}

    @property
    def reported_top_ids(self) -> dict[str, list[int]]:
        return {k: [int(r["id"]) for r in v] for k, v in self.reported_results.items()}

    # --- 경로 -------------------------------------------------------------
    @property
    def data_raw(self) -> Path:
        return REPO_ROOT / "data" / "raw"

    @property
    def data_points(self) -> Path:
        return REPO_ROOT / "data" / "raw" / "points"

    @property
    def data_processed(self) -> Path:
        return REPO_ROOT / "data" / "processed"

    @property
    def outputs(self) -> Path:
        return REPO_ROOT / "outputs"


def load_config(path: str | Path | None = None) -> Config:
    """config.yaml 을 읽어 :class:`Config` 로 돌려줍니다."""
    p = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    with open(p, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return Config(raw=raw, path=p)
