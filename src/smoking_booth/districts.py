"""1단계 — 분석 대상 자치구 선정.

보고서 정의:

    흡연 수요량 = (흡연 관련 민원 건수 / 전체 민원 건수) + 구별 흡연율

민원 비율은 0~0.17 범위, 흡연율은 11.7~20.3 범위라 사실상 흡연율이 순위를
지배합니다. 이 한계는 보고서 6장에서도 직접 지적한 부분이라, 여기서는 값을
그대로 두되 두 항의 기여도를 함께 계산해 눈에 보이게 만들었습니다.
"""

from __future__ import annotations

import pandas as pd

from .config import Config
from .data import load_district_table


def rank_districts(cfg: Config) -> pd.DataFrame:
    """자치구를 흡연 수요량 내림차순으로 정렬해 돌려줍니다."""
    df = load_district_table(cfg)

    df = df.sort_values("demand", ascending=False).reset_index(drop=True)
    df["rank"] = df.index + 1

    # 두 항이 최종 점수에 얼마나 기여했는지 (한계 가시화용)
    df["share_complaint"] = df["complaint_ratio_recomputed"] / df["demand"]
    df["share_smoking_rate"] = df["smoking_rate"] / df["demand"]

    return df


def select_top_districts(cfg: Config) -> tuple[pd.DataFrame, list[str]]:
    """상위 N개 구를 고릅니다. (전체 순위표, 선정된 구 이름 목록)."""
    ranked = rank_districts(cfg)
    chosen = ranked.head(cfg.top_n_districts)["district"].tolist()
    return ranked, chosen


def check_against_report(ranked: pd.DataFrame) -> pd.DataFrame:
    """원본 엑셀의 Result 컬럼과 다시 계산한 비율의 차이를 보여줍니다.

    원본 파일은 수기 편집 흔적이 있어 일부 행에서 Result != 분자/분모 입니다.
    어느 행이 어긋나는지 명시적으로 남겨둡니다.
    """
    out = ranked[
        [
            "district",
            "complaints_smoking",
            "complaints_total",
            "complaint_ratio",
            "complaint_ratio_recomputed",
        ]
    ].copy()
    out["diff"] = (out["complaint_ratio"] - out["complaint_ratio_recomputed"]).abs()
    return out.sort_values("diff", ascending=False)
