"""2단계 — 시설별 가중치 산출.

2024년 분석은 랜덤 포레스트 회귀를 학습시킨 뒤 **변수 중요도**를 뽑아
그리드 점수의 가중치로 썼습니다. 예측값 자체는 쓰지 않습니다.

.. warning::
   보고서에 적힌 랜덤 포레스트 성능(RMSE 40,105 / R² 0.836)은
   **남아있는 데이터로 다시 계산할 수 없습니다.** 그리드 개수 파일에는 종속변수
   컬럼이 없고, 14개 시설 컬럼은 '수요 변수 11개 + 청소년 시설 3개'로 정확히
   나뉘어 남는 열이 없습니다. RMSE 규모(≈10⁴)로 보아 유동인구 같은 별도
   타깃 테이블이 있었을 텐데 유실된 것으로 보입니다.

   그래서 가중치 산출을 **교체 가능한 전략**으로 만들고,
   기본값은 보고서 표 4의 확정 중요도(`report`)를 씁니다. 이 값을 쓰면
   보고서의 최종 결과가 그대로 나옵니다. 나머지 방식은 비교/민감도 분석용입니다.

   자세한 내용: ``docs/validation-notes.md``
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV

from .config import Config


@dataclass
class WeightResult:
    """가중치와, 어떻게 나왔는지에 대한 부가 정보."""

    method: str
    weights: pd.Series          # index = 시설명, 합계 = 1
    detail: dict                # 방식별 진단 정보 (RF 성능 등)

    def normalized(self) -> pd.Series:
        total = float(self.weights.sum())
        return self.weights / total if total else self.weights


# ---------------------------------------------------------------------------
# 방식 1: 보고서 표 4 고정 중요도 (기본값)
# ---------------------------------------------------------------------------
def weights_report(cfg: Config, counts: pd.DataFrame) -> WeightResult:
    """보고서가 확정한 변수 중요도를 그대로 씁니다."""
    w = pd.Series(cfg.report_importances, dtype=float)
    w = w.reindex(cfg.demand_features)
    if w.isna().any():
        missing = w[w.isna()].index.tolist()
        raise ValueError(f"config.report_importances 에 없는 변수: {missing}")
    return WeightResult(
        method="report",
        weights=w,
        detail={
            "source": "보고서 표 4",
            "sum": float(w.sum()),
            "note": "주차장은 본문 오타(0.45455) 대신 0.045455 사용",
        },
    )


# ---------------------------------------------------------------------------
# 방식 2: 랜덤 포레스트 변수 중요도 (타깃을 명시적으로 재정의)
# ---------------------------------------------------------------------------
def weights_random_forest(
    cfg: Config,
    counts: pd.DataFrame,
    *,
    target: pd.Series | None = None,
    tune: bool = False,
) -> WeightResult:
    """랜덤 포레스트를 학습시켜 변수 중요도를 뽑습니다.

    Parameters
    ----------
    target:
        종속변수. 생략하면 보고서 본문의 정의를 그대로 따라
        **그리드가 속한 구의 흡연 수요량(민원 비율 + 흡연율)** 을 씁니다.
        2024년의 유실된 타깃과는 다르므로 성능 지표도 당연히 다릅니다.
    tune:
        True 면 보고서 표 1의 격자 범위로 GridSearchCV 를 돌립니다.
    """
    X = counts[cfg.demand_features].astype(float)

    if target is None:
        from .districts import rank_districts

        ranked = rank_districts(cfg).set_index("district")["demand"]
        y = counts["district"].map(ranked).astype(float)
        target_desc = "구별 흡연 수요량 (민원 비율 + 흡연율) — 보고서 본문 정의"
    else:
        y = target.astype(float)
        target_desc = "사용자 지정"

    params = cfg.rf_params
    detail: dict = {"target": target_desc, "n_samples": int(len(X))}

    if tune:
        search = GridSearchCV(
            RandomForestRegressor(random_state=params.get("random_state", 42)),
            param_grid=cfg.rf_grid_search,
            scoring="neg_root_mean_squared_error",
            cv=5,
            n_jobs=-1,
        )
        search.fit(X, y)
        model = search.best_estimator_
        detail["best_params"] = search.best_params_
    else:
        model = RandomForestRegressor(**params)
        model.fit(X, y)
        detail["params"] = params

    pred = model.predict(X)
    detail["rmse_in_sample"] = float(np.sqrt(mean_squared_error(y, pred)))
    detail["r2_in_sample"] = float(r2_score(y, pred))

    w = pd.Series(model.feature_importances_, index=cfg.demand_features, dtype=float)
    return WeightResult(method="rf", weights=w, detail=detail)


def compare_rf_baseline_vs_tuned(cfg: Config, counts: pd.DataFrame) -> pd.DataFrame:
    """보고서 표 3(초기 모델 vs 최적화 모델)에 대응하는 비교표.

    타깃이 다르므로 절대 수치는 보고서와 일치하지 않습니다. 두 설정의
    상대적인 거동만 보기 위한 표입니다.
    """
    from .districts import rank_districts

    X = counts[cfg.demand_features].astype(float)
    ranked = rank_districts(cfg).set_index("district")["demand"]
    y = counts["district"].map(ranked).astype(float)

    rows = []
    for label, params in (
        ("초기 모델", cfg.rf_baseline_params),
        ("최적화 모델", cfg.rf_params),
    ):
        model = RandomForestRegressor(**params)
        model.fit(X, y)
        pred = model.predict(X)
        imp = pd.Series(model.feature_importances_, index=cfg.demand_features)
        rows.append(
            {
                "모델": label,
                "n_estimators": params.get("n_estimators"),
                "max_depth": params.get("max_depth"),
                "RMSE": float(np.sqrt(mean_squared_error(y, pred))),
                "R2": float(r2_score(y, pred)),
                "최상위 변수": imp.idxmax(),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 방식 3: 엔트로피 가중법 (종속변수 없이 데이터만으로)
# ---------------------------------------------------------------------------
def weights_entropy(cfg: Config, counts: pd.DataFrame) -> WeightResult:
    """엔트로피 가중법 — 분포가 고를수록 정보량이 적다고 보고 낮은 가중치를 줍니다.

    다기준 의사결정(MCDM)에서 널리 쓰이는 객관적 가중법으로, 종속변수가
    필요 없습니다. 타깃이 유실된 이 데이터에 랜덤 포레스트보다 방법론적으로
    더 정직한 선택지라 비교군으로 넣었습니다.
    """
    X = counts[cfg.demand_features].astype(float)

    col_sum = X.sum(axis=0).replace(0, np.nan)
    p = X.div(col_sum, axis=1).fillna(0.0)

    n = len(X)
    k = 1.0 / np.log(n) if n > 1 else 1.0
    with np.errstate(divide="ignore", invalid="ignore"):
        plnp = np.where(p > 0, p * np.log(p), 0.0)
    entropy = -k * plnp.sum(axis=0)

    diversity = 1.0 - entropy
    total = diversity.sum()
    w = pd.Series(diversity / total if total else diversity, index=cfg.demand_features)

    return WeightResult(
        method="entropy",
        weights=w,
        detail={"entropy": dict(zip(cfg.demand_features, entropy.round(6)))},
    )


# ---------------------------------------------------------------------------
# 방식 4: 균등 가중 (기준선)
# ---------------------------------------------------------------------------
def weights_equal(cfg: Config, counts: pd.DataFrame) -> WeightResult:
    """모든 시설에 같은 가중치. 가중치 설계가 결과를 얼마나 바꾸는지 보는 기준선."""
    feats = cfg.demand_features
    w = pd.Series(1.0 / len(feats), index=feats)
    return WeightResult(method="equal", weights=w, detail={"n_features": len(feats)})


# ---------------------------------------------------------------------------
WEIGHT_METHODS: dict[str, Callable[[Config, pd.DataFrame], WeightResult]] = {
    "report": weights_report,
    "rf": weights_random_forest,
    "entropy": weights_entropy,
    "equal": weights_equal,
}


def compute_weights(cfg: Config, counts: pd.DataFrame, method: str | None = None) -> WeightResult:
    """이름으로 가중치 방식을 골라 실행합니다."""
    name = method or cfg.weighting_method
    if name not in WEIGHT_METHODS:
        raise ValueError(f"알 수 없는 가중치 방식 {name!r}. 가능한 값: {sorted(WEIGHT_METHODS)}")
    return WEIGHT_METHODS[name](cfg, counts)
