"""원본 엑셀 읽기.

QGIS 에서 내보낸 그리드별 시설 개수 테이블과, 구 선정용 민원/흡연율 테이블을
일관된 스키마로 정리해서 넘겨줍니다.
"""

from __future__ import annotations

import pandas as pd

from .config import Config

# 그리드 셀의 경계 좌표 (EPSG:5181, 미터)
BOUNDS_COLS = ["left", "top", "right", "bottom"]
INDEX_COLS = ["row_index", "col_index"]


def load_district_table(cfg: Config) -> pd.DataFrame:
    """민원 비율 + 흡연율 테이블 (25개 자치구).

    원본 컬럼:
        Region       자치구
        Numerator    '흡연/금연/담배' 키워드로 필터링한 민원 건수
        Denominator  해당 구 전체 민원 건수
        Result       Numerator / Denominator
        흡연율        통계청 구별 흡연율 (%)
        Unnamed: 5   Result + 흡연율  ← 보고서가 '흡연 수요량' 이라 부른 값
    """
    path = cfg.data_raw / "district_complaints_and_smoking_rate.xlsx"
    df = pd.read_excel(path)
    df.columns = [str(c).strip() for c in df.columns]

    df = df.rename(
        columns={
            "Region": "district",
            "Numerator": "complaints_smoking",
            "Denominator": "complaints_total",
            "Result": "complaint_ratio",
            "흡연율": "smoking_rate",
            "Unnamed: 5": "demand_reported",
            "순위": "rank_reported",
        }
    )

    # 원본 Result 컬럼을 그대로 믿지 않고 분자/분모에서 다시 계산합니다.
    # (수기 편집 흔적이 있어 일부 행이 어긋납니다 — docs/validation-notes.md 참고)
    df["complaint_ratio_recomputed"] = df["complaints_smoking"] / df["complaints_total"]
    df["demand"] = df["complaint_ratio_recomputed"] + df["smoking_rate"]

    return df


def load_grid_counts(cfg: Config) -> pd.DataFrame:
    """3개 구의 그리드별 시설 개수를 하나의 긴 테이블로 합칩니다.

    반환 컬럼: district, id, left/top/right/bottom, row_index, col_index,
    그리고 14개 시설 개수 컬럼.
    """
    frames = []
    for slug, name in cfg.districts.items():
        path = cfg.data_raw / f"grid_counts_{slug}.xlsx"
        df = pd.read_excel(path)
        df.columns = [str(c).strip() for c in df.columns]
        # 금천구 파일에만 QGIS 가 붙인 fid 컬럼이 있어 떨어냅니다.
        df = df.drop(columns=[c for c in ("fid",) if c in df.columns])
        df.insert(0, "district", name)
        frames.append(df)

    out = pd.concat(frames, ignore_index=True)

    facility_cols = cfg.demand_features + cfg.excluded_features
    missing = [c for c in facility_cols if c not in out.columns]
    if missing:
        raise ValueError(f"그리드 개수 파일에 없는 시설 컬럼: {missing}")

    out[facility_cols] = out[facility_cols].fillna(0).astype(int)
    out["id"] = out["id"].astype(int)
    out[INDEX_COLS] = out[INDEX_COLS].astype(int)
    return out


def facility_columns(cfg: Config) -> list[str]:
    """수요 변수 + 제외 변수 = 데이터에 존재하는 전체 시설 컬럼."""
    return cfg.demand_features + cfg.excluded_features
