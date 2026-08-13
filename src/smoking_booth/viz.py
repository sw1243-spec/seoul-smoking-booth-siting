"""시각화 — 보고서의 그림 3~5, 13~15에 대응하는 산출물.

한글 라벨이 많아서 폰트를 먼저 잡아줍니다 (Windows 맑은 고딕 → macOS/Linux 대체).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")

import geopandas as gpd  # noqa: E402  (matplotlib 백엔드 설정 후 import)

from .config import Config  # noqa: E402

_KOREAN_FONTS = ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR", "DejaVu Sans"]


def setup_korean_font() -> str:
    """설치된 한글 폰트를 찾아 matplotlib 기본값으로 설정하고 이름을 돌려줍니다."""
    from matplotlib import font_manager

    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _KOREAN_FONTS:
        if name in installed:
            plt.rcParams["font.family"] = name
            plt.rcParams["axes.unicode_minus"] = False
            return name
    plt.rcParams["axes.unicode_minus"] = False
    return plt.rcParams["font.family"][0]


def plot_district_ranking(
    ranked: pd.DataFrame,
    chosen: list[str],
    path: str | Path,
    *,
    title: str = "자치구별 흡연 수요량 (민원 비율 + 흡연율)",
) -> Path:
    """보고서 그림 5에 대응 — 선정된 구를 강조한 가로 막대."""
    setup_korean_font()
    df = ranked.sort_values("demand")
    colors = ["#2E75B6" if d in chosen else "#C9C9C9" for d in df["district"]]

    fig, ax = plt.subplots(figsize=(8, 9))
    ax.barh(df["district"], df["demand"], color=colors)
    ax.set_xlabel("흡연 수요량")
    ax.set_title(title)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)

    for d, v in zip(df["district"], df["demand"]):
        if d in chosen:
            ax.text(v + 0.15, d, f"{v:.2f}", va="center", fontsize=9, color="#2E75B6")

    fig.tight_layout()
    return _save(fig, path)


def plot_weights(weights: pd.Series, path: str | Path, *, title: str = "시설별 변수 중요도") -> Path:
    """보고서 표 4에 대응하는 가중치 막대."""
    setup_korean_font()
    w = weights.sort_values()

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(w.index, w.values, color="#2E75B6")
    ax.set_xlabel("가중치")
    ax.set_title(title)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)
    for name, v in w.items():
        ax.text(v + 0.002, name, f"{v:.4f}", va="center", fontsize=8)

    fig.tight_layout()
    return _save(fig, path)


def plot_weight_comparison(
    weight_frame: pd.DataFrame, path: str | Path, *, title: str = "가중치 방식별 비교"
) -> Path:
    """방식별 가중치를 그룹 막대로 겹쳐 그립니다."""
    setup_korean_font()
    df = weight_frame.loc[weight_frame.mean(axis=1).sort_values().index]

    fig, ax = plt.subplots(figsize=(9, 6))
    df.plot.barh(ax=ax, width=0.8)
    ax.set_xlabel("가중치")
    ax.set_title(title)
    ax.legend(title="방식")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)

    fig.tight_layout()
    return _save(fig, path)


def plot_district_choropleth(
    cfg: Config,
    cells: gpd.GeoDataFrame,
    district: str,
    path: str | Path,
    *,
    top_n: int | None = None,
) -> Path:
    """보고서 그림 13~15에 대응 — 구 하나의 그리드 점수 단계 구분도."""
    setup_korean_font()
    sub = cells[cells["district"] == district]
    k = top_n if top_n is not None else cfg.top_n_sites

    fig, ax = plt.subplots(figsize=(8, 8))
    sub.plot(
        column="score",
        cmap="OrRd",
        linewidth=0.4,
        edgecolor="#888888",
        legend=True,
        legend_kwds={"label": "적합성 점수", "shrink": 0.6},
        ax=ax,
    )

    top = sub.nlargest(k, "score")
    top.boundary.plot(ax=ax, color="#1F4E79", linewidth=2.0)
    for r in top.itertuples():
        cx, cy = r.geometry.centroid.x, r.geometry.centroid.y
        ax.annotate(
            f"{r.id}\n{r.score:.2f}",
            (cx, cy),
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold",
            color="#1F4E79",
        )

    ax.set_title(f"{district} 그리드별 흡연 부스 적합성 점수 (상위 {k}개 강조)")
    ax.set_axis_off()
    fig.tight_layout()
    return _save(fig, path)


def make_folium_map(cfg: Config, cells: gpd.GeoDataFrame, top: pd.DataFrame, path: str | Path) -> Path:
    """상위 후보지를 얹은 인터랙티브 지도 (HTML)."""
    import folium

    # 중심점은 투영 좌표계에서 구한 뒤 위경도로 옮깁니다 (위경도에서 직접 구하면 왜곡).
    center_proj = cells.geometry.centroid
    center_wgs = gpd.GeoSeries(center_proj, crs=cells.crs).to_crs(cfg.output_crs)
    center = [float(center_wgs.y.mean()), float(center_wgs.x.mean())]

    wgs = cells.to_crs(cfg.output_crs)

    m = folium.Map(location=center, zoom_start=12, tiles="CartoDB positron")

    folium.Choropleth(
        geo_data=wgs.to_json(),
        data=wgs,
        columns=["id", "score"],
        key_on="feature.properties.id",
        fill_color="OrRd",
        fill_opacity=0.65,
        line_opacity=0.3,
        legend_name="흡연 부스 적합성 점수",
    ).add_to(m)

    for r in top.itertuples():
        folium.Marker(
            [r.lat, r.lon],
            tooltip=f"{r.district} · 그리드 {r.id} · {r.score:.3f}점",
            icon=folium.Icon(color="darkblue", icon="info-sign"),
        ).add_to(m)

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(p))
    return p


def _save(fig, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return p
