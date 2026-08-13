"""3단계 — 그리드별 흡연 부스 설치 적합성 점수.

    점수(셀) = Σ_시설 ( 가중치_시설 × 셀 안의 시설 개수 )

2024년 계산과 동일하게 **원시 개수**에 곱합니다 (정규화 없음).
정규화를 넣으면 보고서 표 5~7의 점수 스케일과 상위 셀이 달라집니다 —
`normalize` 인자로 확인해볼 수 있게 열어뒀습니다.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Config
from .weights import WeightResult


def score_grid(
    cfg: Config,
    counts: pd.DataFrame,
    weights: WeightResult | pd.Series,
    *,
    normalize: str | None = None,
) -> pd.DataFrame:
    """각 그리드 셀에 적합성 점수를 붙입니다.

    Parameters
    ----------
    normalize:
        None(기본, 보고서와 동일) / "minmax" / "zscore" / "log1p" / "sqrt".
        구 단위로 적용됩니다.
    """
    w = weights.weights if isinstance(weights, WeightResult) else weights
    feats = list(w.index)

    df = counts.copy()
    X = df[feats].astype(float)

    if normalize == "minmax":
        X = df.groupby("district")[feats].transform(
            lambda s: (s - s.min()) / (s.max() - s.min()) if s.max() > s.min() else s * 0.0
        )
    elif normalize == "zscore":
        X = df.groupby("district")[feats].transform(
            lambda s: (s - s.mean()) / s.std() if s.std() else s * 0.0
        )
    elif normalize == "log1p":
        X = np.log1p(X)
    elif normalize == "sqrt":
        X = np.sqrt(X)
    elif normalize is not None:
        raise ValueError(f"알 수 없는 normalize 옵션: {normalize!r}")

    df["score"] = X.mul(w, axis=1).sum(axis=1)

    # 구 안에서의 순위
    df["rank_in_district"] = (
        df.groupby("district")["score"].rank(ascending=False, method="min").astype(int)
    )
    return df


def top_sites(cfg: Config, scored: pd.DataFrame, n: int | None = None) -> pd.DataFrame:
    """구별 상위 N개 셀 (보고서 표 5~7에 대응)."""
    k = n if n is not None else cfg.top_n_sites
    out = (
        scored.sort_values(["district", "score"], ascending=[True, False])
        .groupby("district", sort=False)
        .head(k)
        .copy()
    )
    return out.sort_values(["district", "score"], ascending=[True, False]).reset_index(drop=True)


def centroids_wgs84(cfg: Config, scored: pd.DataFrame) -> pd.DataFrame:
    """셀 중심점을 위경도로 변환해 lon/lat 컬럼을 붙입니다 (지도·로드뷰 확인용)."""
    from pyproj import Transformer

    tr = Transformer.from_crs(cfg.working_crs, cfg.output_crs, always_xy=True)
    cx = (scored["left"] + scored["right"]) / 2.0
    cy = (scored["top"] + scored["bottom"]) / 2.0
    lon, lat = tr.transform(cx.to_numpy(), cy.to_numpy())

    out = scored.copy()
    out["lon"] = lon
    out["lat"] = lat
    return out


def compare_methods(
    cfg: Config,
    counts: pd.DataFrame,
    results: dict[str, WeightResult],
    n: int | None = None,
) -> pd.DataFrame:
    """가중치 방식별로 뽑히는 상위 셀을 나란히 비교합니다 (민감도 분석)."""
    k = n if n is not None else cfg.top_n_sites
    rows = []
    for method, wr in results.items():
        scored = score_grid(cfg, counts, wr)
        top = top_sites(cfg, scored, k)
        for district, grp in top.groupby("district", sort=False):
            rows.append(
                {
                    "가중치 방식": method,
                    "구": district,
                    f"상위 {k}개 그리드": ", ".join(str(i) for i in grp["id"]),
                    "최고 점수": round(float(grp["score"].max()), 6),
                }
            )
    return pd.DataFrame(rows)


def agreement_with_report(scored: pd.DataFrame, reported: dict[str, list[int]]) -> pd.DataFrame:
    """계산된 상위 셀이 2024년 결과와 얼마나 겹치는지."""
    rows = []
    for district, ids in reported.items():
        grp = scored[scored["district"] == district]
        got = grp.nlargest(len(ids), "score")["id"].tolist()
        rows.append(
            {
                "구": district,
                "2024년": ", ".join(map(str, ids)),
                "파이프라인": ", ".join(map(str, got)),
                "일치 개수": len(set(ids) & set(got)),
                "순서까지 일치": got == list(ids),
            }
        )
    return pd.DataFrame(rows)
