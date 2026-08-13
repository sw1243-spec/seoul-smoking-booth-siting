"""가중치 설계가 결과에 실제로 얼마나 기여했는지 진단.

점수 산식은 `Σ(가중치 × 시설 개수)` 라는 선형 가중합입니다. 이 모듈은
그 설계가 안고 있는 문제를 숫자로 드러냅니다.

1. 변수 중요도는 회귀계수가 아니라 '설명 지분율' 입니다. 단위가 없고 항상
   0 이상이며 합이 1 입니다. 원시 개수에 곱하면 개수의 스케일이 가중치를
   압도할 수 있습니다.
2. 실제로 압도합니다 — 중요도 순위와 최종 점수 기여 순위가 뒤집힙니다.
3. 가중치를 균등하게 주거나 아예 빼도 상위 입지가 거의 같습니다.
4. 정작 결과를 흔드는 것은 가중치가 아니라 정규화 방식입니다.

전체 해석은 ``docs/weighting-analysis.md`` 를 보세요.
"""

from __future__ import annotations

import pandas as pd

from .config import Config
from .scoring import score_grid
from .weights import WeightResult, compute_weights

# 점수 계산에 쓰이지 않는 '가중치 없는' 기준선 이름
NAIVE = "naive_sum"

NORMALIZATIONS: list[str | None] = [None, "minmax", "zscore", "log1p", "sqrt"]


def feature_scale_table(cfg: Config, counts: pd.DataFrame, weights: WeightResult | pd.Series) -> pd.DataFrame:
    """시설별 개수 분포와 가중치를 나란히 놓습니다.

    가중치의 최대/최소 비율보다 개수의 최대/최소 비율이 훨씬 크다면,
    곱셈 결과는 가중치가 아니라 개수가 지배합니다.
    """
    w = weights.weights if isinstance(weights, WeightResult) else weights
    X = counts[list(w.index)].astype(float)

    out = pd.DataFrame(
        {
            "weight": w,
            "count_mean": X.mean(),
            "count_std": X.std(),
            "count_max": X.max(),
            "count_total": X.sum(),
        }
    )
    out["weight_rank"] = out["weight"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("weight", ascending=False)


def contribution_breakdown(
    cfg: Config, counts: pd.DataFrame, weights: WeightResult | pd.Series
) -> pd.DataFrame:
    """각 시설이 전체 점수 합의 몇 %를 만들었는지.

    가중치는 합이 1 이므로 백분율로 바꾸면 기여 점유율과 직접 비교됩니다.
    두 값이 어긋나는 폭이 곧 '개수 스케일이 가중치를 밀어낸 정도' 입니다.
    """
    w = weights.weights if isinstance(weights, WeightResult) else weights
    X = counts[list(w.index)].astype(float)

    contrib = X.mul(w, axis=1)
    total = contrib.sum()

    out = pd.DataFrame(
        {
            "weight": w,
            "weight_pct": w / w.sum() * 100.0,
            "contribution": total,
            "contribution_pct": total / total.sum() * 100.0,
        }
    )
    out["weight_rank"] = out["weight"].rank(ascending=False, method="min").astype(int)
    out["contribution_rank"] = out["contribution"].rank(ascending=False, method="min").astype(int)
    out["rank_gap"] = out["weight_rank"] - out["contribution_rank"]

    # 점수 순위를 실제로 끌고 가는 변수 (개수와 최종 점수의 순위상관)
    score = contrib.sum(axis=1)
    out["spearman_with_score"] = pd.Series(
        {f: X[f].corr(score, method="spearman") for f in w.index}
    )

    return out.sort_values("contribution", ascending=False)


def naive_scores(cfg: Config, counts: pd.DataFrame) -> pd.Series:
    """가중치를 전혀 쓰지 않고 시설 개수를 단순 합산한 값.

    균등 가중(`equal`)에 11을 곱한 것과 같으므로 순위는 동일합니다.
    가중치 설계의 기여분을 재는 기준선입니다.
    """
    return counts[cfg.demand_features].astype(float).sum(axis=1)


def naive_baseline(cfg: Config, counts: pd.DataFrame, weights: WeightResult | pd.Series) -> dict:
    """가중합 점수 vs 가중치 없는 단순 합산 — 순위가 얼마나 다른가."""
    w = weights.weights if isinstance(weights, WeightResult) else weights
    weighted = counts[list(w.index)].astype(float).mul(w, axis=1).sum(axis=1)
    naive = naive_scores(cfg, counts)

    rho = float(weighted.corr(naive, method="spearman"))

    def top_ids(series: pd.Series) -> set[int]:
        tmp = counts[["district", "id"]].assign(score=series.to_numpy())
        ids: set[int] = set()
        for _, g in tmp.groupby("district"):
            ids |= set(g.nlargest(cfg.top_n_sites, "score")["id"])
        return ids

    tw, tn = top_ids(weighted), top_ids(naive)
    return {
        "spearman": rho,
        "weighted_top": sorted(tw),
        "naive_top": sorted(tn),
        "overlap": len(tw & tn),
        "n_sites": len(tw),
    }


def scheme_comparison(cfg: Config, counts: pd.DataFrame) -> pd.DataFrame:
    """가중치 방식별 상위 입지와 2024년 결과 일치 개수.

    `naive_sum`(가중치 없음) 을 기준선으로 함께 넣습니다.
    """
    reported = cfg.reported_top_ids

    scored: dict[str, pd.Series] = {}
    for name in ["report", "rf", "entropy", "equal"]:
        wr = compute_weights(cfg, counts, name)
        scored[name] = score_grid(cfg, counts, wr)["score"]
    scored[NAIVE] = naive_scores(cfg, counts)

    rows = []
    for name, series in scored.items():
        tmp = counts[["district", "id"]].assign(score=series.to_numpy())
        hits, cells = 0, {}
        for district, ids in reported.items():
            g = tmp[tmp["district"] == district]
            top = list(g.nlargest(len(ids), "score")["id"])
            cells[district] = top
            hits += len(set(top) & set(ids))
        rows.append(
            {
                "method": name,
                **{d: ", ".join(map(str, v)) for d, v in cells.items()},
                "matches_2024": hits,
                "of": sum(len(v) for v in reported.values()),
            }
        )
    return pd.DataFrame(rows)


def site_stability(
    cfg: Config, counts: pd.DataFrame, weights: WeightResult | pd.Series
) -> pd.DataFrame:
    """모든 조합(가중치 5 × 정규화 5)에서 각 셀이 상위권에 몇 번 등장하는가.

    특정 방식에서만 뽑히는 셀과, 무슨 짓을 해도 남는 셀을 구분합니다.
    등장 횟수가 곧 그 입지 추천의 신뢰도입니다.
    """
    districts = list(cfg.reported_top_ids)

    combos: list[dict[str, list[int]]] = []
    for frame in (
        scheme_comparison(cfg, counts),
        normalization_sensitivity(cfg, counts, weights),
    ):
        for _, r in frame.iterrows():
            combos.append({d: [int(x) for x in r[d].split(", ")] for d in districts})

    n = len(combos)
    rows = []
    for district in districts:
        tally: dict[int, int] = {}
        for combo in combos:
            for cell in combo[district]:
                tally[cell] = tally.get(cell, 0) + 1
        for cell, hits in sorted(tally.items(), key=lambda kv: (-kv[1], kv[0])):
            rows.append(
                {
                    "district": district,
                    "id": cell,
                    "appearances": hits,
                    "of": n,
                    "rate": hits / n,
                    "in_2024_report": cell in cfg.reported_top_ids[district],
                }
            )
    return pd.DataFrame(rows)


def normalization_sensitivity(
    cfg: Config, counts: pd.DataFrame, weights: WeightResult | pd.Series
) -> pd.DataFrame:
    """가중치는 고정하고 정규화 방식만 바꿔가며 상위 입지를 비교.

    가중치를 바꿀 때보다 결과가 크게 흔들린다면, 이 분석에서 정말 민감한
    선택은 가중치가 아니라 정규화였다는 뜻입니다.
    """
    reported = cfg.reported_top_ids
    rows = []
    for mode in NORMALIZATIONS:
        s = score_grid(cfg, counts, weights, normalize=mode)
        cells, hits = {}, 0
        for district, ids in reported.items():
            g = s[s["district"] == district]
            top = list(g.nlargest(len(ids), "score")["id"])
            cells[district] = top
            hits += len(set(top) & set(ids))
        rows.append(
            {
                "normalization": mode or "raw counts",
                **{d: ", ".join(map(str, v)) for d, v in cells.items()},
                "matches_2024": hits,
            }
        )
    return pd.DataFrame(rows)
