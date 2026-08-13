"""가중치 설계 진단 — docs/weighting-analysis.md 의 모든 수치를 재생성합니다.

    python scripts/analyze_weighting.py
    python scripts/analyze_weighting.py --lang ko
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import analysis, load_config, viz, weights  # noqa: E402
from smoking_booth.data import load_grid_counts  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="가중치 설계 진단")
    p.add_argument("--config", default=None)
    p.add_argument("--lang", default=None, choices=["ko", "en"])
    return p.parse_args()


def banner(text: str) -> None:
    print(f"\n{'=' * 74}\n  {text}\n{'=' * 74}")


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)
    lang = args.lang or cfg.language

    counts = load_grid_counts(cfg)
    wr = weights.weights_report(cfg, counts)

    out_tables = cfg.outputs / "tables"
    out_figs = cfg.outputs / "figures"
    out_tables.mkdir(parents=True, exist_ok=True)
    out_figs.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    banner("1 · 시설별 개수 스케일과 가중치")
    scale = analysis.feature_scale_table(cfg, counts, wr)
    print(scale.round(4).to_string())
    w_ratio = scale["weight"].max() / scale["weight"].min()
    c_ratio = scale["count_mean"].max() / scale["count_mean"].replace(0, float("nan")).min()
    print(f"\n가중치 최대/최소 = {w_ratio:.1f}배 · 평균 개수 최대/최소 = {c_ratio:.1f}배")
    print("→ 곱셈 결과를 지배하는 쪽은 비율이 큰 쪽입니다.")
    scale.to_csv(out_tables / "weighting_feature_scale.csv", encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("2 · 부여한 가중치 vs 실제 점수 기여도")
    breakdown = analysis.contribution_breakdown(cfg, counts, wr)
    cols = ["weight_pct", "contribution_pct", "weight_rank", "contribution_rank",
            "rank_gap", "spearman_with_score"]
    print(breakdown[cols].round(3).to_string())

    flipped = breakdown[breakdown["rank_gap"].abs() >= 3]
    if len(flipped):
        print(f"\n순위가 3계단 이상 뒤집힌 변수 {len(flipped)}개:")
        for f, r in flipped.iterrows():
            print(f"  {f:<8} 가중치 {int(r['weight_rank'])}위 → 기여 {int(r['contribution_rank'])}위 "
                  f"({r['weight_pct']:.1f}% → {r['contribution_pct']:.1f}%)")
    breakdown.to_csv(out_tables / "weighting_contribution.csv", encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("3 · 가중치를 아예 쓰지 않으면? (기준선)")
    base = analysis.naive_baseline(cfg, counts, wr)
    print(f"가중합 점수 vs 시설 개수 단순 합산의 순위상관: rho = {base['spearman']:.4f}")
    print(f"  가중치 사용 상위 {base['n_sites']}곳: {base['weighted_top']}")
    print(f"  가중치 없음  상위 {base['n_sites']}곳: {base['naive_top']}")
    print(f"  겹치는 개수: {base['overlap']} / {base['n_sites']}")

    # ------------------------------------------------------------------
    banner("4 · 가중치 방식별 비교 (2024년 결과 대조)")
    schemes = analysis.scheme_comparison(cfg, counts)
    print(schemes.to_string(index=False))
    schemes.to_csv(out_tables / "weighting_scheme_comparison.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("5 · 정규화 민감도 (가중치는 고정)")
    norm = analysis.normalization_sensitivity(cfg, counts, wr)
    print(norm.to_string(index=False))
    norm.to_csv(out_tables / "weighting_normalization.csv", index=False, encoding="utf-8-sig")

    n_weight_variants = schemes[list(cfg.reported_top_ids)].drop_duplicates().shape[0]
    n_norm_variants = norm[list(cfg.reported_top_ids)].drop_duplicates().shape[0]
    print(f"\n서로 다른 상위 입지 조합 — 가중치를 바꿨을 때 {n_weight_variants}가지 / "
          f"정규화를 바꿨을 때 {n_norm_variants}가지")

    # ------------------------------------------------------------------
    banner("6 · 입지별 안정성 (모든 조합에서 몇 번 뽑히는가)")
    stab = analysis.site_stability(cfg, counts, wr)
    for district, g in stab.groupby("district", sort=False):
        n = int(g["of"].iloc[0])
        print(f"\n[{district}]  2024년 결과: {cfg.reported_top_ids[district]}")
        for r in g.itertuples():
            mark = " *" if r.in_2024_report else "  "
            print(f"   {r.id:>5}{mark} {r.appearances:>2}/{n}  {'#' * r.appearances}")
        always = sorted(g[g["appearances"] == n]["id"])
        print(f"   모든 조합에 등장: {always if always else '없음'}")
    stab.to_csv(out_tables / "weighting_site_stability.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("7 · 그림 생성")
    p = viz.plot_importance_vs_contribution(
        breakdown, out_figs / "07_importance_vs_contribution.png", lang=lang
    )
    print(f"  {p.relative_to(cfg.outputs.parent)}")

    print("\n완료. 해석은 docs/weighting-analysis.md 참고.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
