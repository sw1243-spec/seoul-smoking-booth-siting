"""전체 파이프라인 실행.

    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --weighting entropy --tune-rf

산출물은 모두 ``outputs/`` 아래로 떨어집니다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smoking_booth import load_config  # noqa: E402
from smoking_booth import districts, exclusion, grid, scoring, viz, weights  # noqa: E402
from smoking_booth.data import load_grid_counts  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="서울시 흡연 부스 입지 선정 파이프라인")
    p.add_argument("--config", default=None, help="config.yaml 경로")
    p.add_argument("--weighting", default=None, help="report | rf | entropy | equal")
    p.add_argument("--tune-rf", action="store_true", help="RF 하이퍼파라미터 GridSearch 수행")
    p.add_argument("--no-maps", action="store_true", help="지도 산출물 생략 (빠른 실행)")
    p.add_argument("--lang", default=None, choices=["ko", "en"], help="그림 라벨 언어")
    return p.parse_args()


def banner(text: str) -> None:
    print(f"\n{'=' * 68}\n  {text}\n{'=' * 68}")


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)
    method = args.weighting or cfg.weighting_method
    lang = args.lang or cfg.language

    out_tables = cfg.outputs / "tables"
    out_figs = cfg.outputs / "figures"
    out_geo = cfg.outputs / "geo"
    for d in (out_tables, out_figs, out_geo, cfg.data_processed):
        d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    banner("1단계 · 분석 대상 자치구 선정")
    ranked, chosen = districts.select_top_districts(cfg)
    print(
        ranked[["rank", "district", "complaint_ratio_recomputed", "smoking_rate", "demand"]]
        .head(8)
        .to_string(index=False)
    )
    print(f"\n선정된 {cfg.top_n_districts}개 구: {', '.join(chosen)}")

    ranked.to_csv(out_tables / "district_ranking.csv", index=False, encoding="utf-8-sig")
    mismatch = districts.check_against_report(ranked)
    # 1e-6 이하는 엑셀 반올림 표시 차이라 무시합니다.
    bad = mismatch[mismatch["diff"] > 1e-6]
    if len(bad):
        print(f"\n[데이터 품질] 원본 Result 컬럼과 어긋나는 행 {len(bad)}개 — 재계산값을 사용합니다:")
        print(bad.head().to_string(index=False))
        bad.to_csv(out_tables / "district_ratio_mismatch.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("2단계 · 그리드 로딩 및 격자 정의 복원 검증")
    counts = load_grid_counts(cfg)
    print(f"그리드 셀 {len(counts)}개 " + " / ".join(
        f"{k} {v}" for k, v in counts["district"].value_counts().items()
    ))

    gdf_xlsx = grid.to_geodataframe(cfg, counts)
    gdf_rule = grid.to_geodataframe(cfg, counts, from_id=True)
    max_gap = float(
        (gdf_xlsx.geometry.bounds - gdf_rule.geometry.bounds).abs().to_numpy().max()
    )
    print(f"엑셀 좌표 vs id 공식 복원 좌표 최대 오차: {max_gap:.6f} m  (0 이면 격자 정의 완전 복원)")

    # ------------------------------------------------------------------
    banner("3단계 · 시설별 가중치 산출")
    results: dict[str, weights.WeightResult] = {}
    for name in cfg.weighting_compare:
        if name == "rf":
            wr = weights.weights_random_forest(cfg, counts, tune=args.tune_rf)
        else:
            wr = weights.compute_weights(cfg, counts, name)
        results[name] = wr
        print(f"\n[{name}] 합계 {wr.weights.sum():.6f} · 상위 3개: "
              + ", ".join(f"{k}({v:.4f})" for k, v in wr.weights.nlargest(3).items()))
        for key, val in wr.detail.items():
            if key != "entropy":
                print(f"    {key}: {val}")

    weight_frame = pd.DataFrame({k: v.weights for k, v in results.items()})
    weight_frame.to_csv(out_tables / "weights_by_method.csv", encoding="utf-8-sig")

    primary = results.get(method) or weights.compute_weights(cfg, counts, method)
    print(f"\n점수 계산에 사용할 방식: {method}")

    rf_compare = weights.compare_rf_baseline_vs_tuned(cfg, counts)
    rf_compare.to_csv(out_tables / "rf_baseline_vs_tuned.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("4단계 · 그리드 적합성 점수 및 상위 입지")
    scored = scoring.score_grid(cfg, counts, primary)
    scored = scoring.centroids_wgs84(cfg, scored)
    top = scoring.top_sites(cfg, scored)

    show = ["district", "id", "score", "rank_in_district", "lon", "lat"]
    print(top[show].to_string(index=False, float_format=lambda v: f"{v:.6f}"))

    scored.to_csv(cfg.data_processed / "grid_scores.csv", index=False, encoding="utf-8-sig")
    top.to_csv(out_tables / "top_sites.csv", index=False, encoding="utf-8-sig")

    banner("5단계 · 2024년 결과와 대조")
    agree = scoring.agreement_with_report(scored, cfg.reported_top_ids)
    print(agree.to_string(index=False))
    agree.to_csv(out_tables / "agreement_with_report.csv", index=False, encoding="utf-8-sig")

    matched = int(agree["일치 개수"].sum())
    total = sum(len(v) for v in cfg.reported_top_ids.values())
    print(f"\n상위 그리드 일치: {matched}/{total}")

    sensitivity = scoring.compare_methods(cfg, counts, results)
    print("\n[민감도] 가중치 방식별 상위 그리드")
    print(sensitivity.to_string(index=False))
    sensitivity.to_csv(out_tables / "sensitivity_by_method.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    banner("6단계 · 금연구역 버퍼 → 흡연 가능 영역")
    layers = exclusion.available_point_layers(cfg)
    if layers:
        print(f"포인트 레이어 {len(layers)}개 발견: {', '.join(layers)}")
        cells = grid.to_geodataframe(cfg, scored)
        ratio = exclusion.smokable_ratio(cfg, cells)
        scored["smokable_ratio"] = ratio.to_numpy()
        scored["score_adjusted"] = scored["score"] * scored["smokable_ratio"]
        scored.to_csv(cfg.data_processed / "grid_scores.csv", index=False, encoding="utf-8-sig")

        zone = exclusion.build_exclusion_zone(cfg)
        exclusion.write_geojson(zone, out_geo / "no_smoking_buffers.geojson", cfg)
        print("흡연 가능 면적 비율을 점수에 반영했습니다 (score_adjusted).")
    else:
        print(
            "data/raw/points/ 가 비어 있어 이 단계는 건너뜁니다.\n"
            "  2024년 작업의 시설 포인트 레이어는 남아있지 않고 그리드별 집계 개수만 보존돼 있습니다.\n"
            "  포인트 CSV를 넣으면 자동으로 실행됩니다 — data/raw/points/README.md 참고."
        )

    # ------------------------------------------------------------------
    banner("7단계 · 산출물 생성")
    cells = grid.to_geodataframe(cfg, scored)
    exclusion.write_geojson(cells, out_geo / "grid_scores.geojson", cfg)

    viz.plot_district_ranking(ranked, chosen, out_figs / "01_district_ranking.png", lang=lang)
    viz.plot_weights(
        primary.weights,
        out_figs / f"02_weights_{method}.png",
        lang=lang,
        title=f"{viz.L.text('weight_title', lang)} ({method})",
    )
    viz.plot_weight_comparison(weight_frame, out_figs / "03_weight_comparison.png", lang=lang)

    if not args.no_maps:
        for i, district in enumerate(chosen, start=4):
            slug = viz.L.district(district, "en").replace("-gu", "").lower()
            viz.plot_district_choropleth(
                cfg, cells, district, out_figs / f"{i:02d}_choropleth_{slug}.png", lang=lang
            )
        viz.make_folium_map(cfg, cells, top, cfg.outputs / "map.html", lang=lang)

    for p in sorted(cfg.outputs.rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(cfg.outputs.parent)}")

    print("\n완료.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
