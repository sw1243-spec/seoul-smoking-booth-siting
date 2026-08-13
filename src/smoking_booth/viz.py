"""시각화 — 보고서의 그림 3~5, 13~15에 대응하는 산출물.

``lang="ko"`` / ``lang="en"`` 으로 라벨 언어를 고릅니다. 한국어 모드에서는
한글 폰트를 먼저 잡아줍니다 (Windows 맑은 고딕 → macOS/Linux 대체).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")

import geopandas as gpd  # noqa: E402  (matplotlib 백엔드 설정 후 import)

from . import labels as L  # noqa: E402
from .config import Config  # noqa: E402

_KOREAN_FONTS = ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR", "DejaVu Sans"]


def setup_font(lang: str = "ko") -> str:
    """언어에 맞는 폰트를 matplotlib 기본값으로 설정하고 이름을 돌려줍니다."""
    from matplotlib import font_manager

    plt.rcParams["axes.unicode_minus"] = False

    if lang == "en":
        plt.rcParams["font.family"] = "DejaVu Sans"
        return "DejaVu Sans"

    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _KOREAN_FONTS:
        if name in installed:
            plt.rcParams["font.family"] = name
            return name
    return plt.rcParams["font.family"][0]


# 이전 이름 유지 (한국어 전용 헬퍼로 쓰던 곳이 있어서)
def setup_korean_font() -> str:
    return setup_font("ko")


def plot_district_ranking(
    ranked: pd.DataFrame,
    chosen: list[str],
    path: str | Path,
    *,
    lang: str = "ko",
    title: str | None = None,
) -> Path:
    """보고서 그림 5에 대응 — 선정된 구를 강조한 가로 막대."""
    setup_font(lang)
    df = ranked.sort_values("demand")
    names = [L.district(d, lang) for d in df["district"]]
    colors = ["#2E75B6" if d in chosen else "#C9C9C9" for d in df["district"]]

    fig, ax = plt.subplots(figsize=(8, 9))
    ax.barh(names, df["demand"], color=colors)
    ax.set_xlabel(L.text("demand", lang))
    ax.set_title(title or L.text("demand_title", lang))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)

    for d, label, v in zip(df["district"], names, df["demand"]):
        if d in chosen:
            ax.text(v + 0.15, label, f"{v:.2f}", va="center", fontsize=9, color="#2E75B6")

    fig.tight_layout()
    return _save(fig, path)


def plot_weights(
    weights: pd.Series,
    path: str | Path,
    *,
    lang: str = "ko",
    title: str | None = None,
) -> Path:
    """보고서 표 4에 대응하는 가중치 막대."""
    setup_font(lang)
    w = weights.sort_values()
    names = [L.facility(f, lang) for f in w.index]

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(names, w.values, color="#2E75B6")
    ax.set_xlabel(L.text("weight", lang))
    ax.set_title(title or L.text("weight_title", lang))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)
    for name, v in zip(names, w.values):
        ax.text(v + 0.002, name, f"{v:.4f}", va="center", fontsize=8)

    fig.tight_layout()
    return _save(fig, path)


def plot_weight_comparison(
    weight_frame: pd.DataFrame,
    path: str | Path,
    *,
    lang: str = "ko",
    title: str | None = None,
) -> Path:
    """방식별 가중치를 그룹 막대로 겹쳐 그립니다."""
    setup_font(lang)
    df = weight_frame.loc[weight_frame.mean(axis=1).sort_values().index]
    df = df.rename(index=lambda f: L.facility(f, lang))

    fig, ax = plt.subplots(figsize=(9, 6))
    df.plot.barh(ax=ax, width=0.8)
    ax.set_xlabel(L.text("weight", lang))
    ax.set_title(title or L.text("weight_compare_title", lang))
    ax.legend(title=L.text("method", lang))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)

    fig.tight_layout()
    return _save(fig, path)


def plot_importance_vs_contribution(
    breakdown: pd.DataFrame,
    path: str | Path,
    *,
    lang: str = "ko",
    title: str | None = None,
) -> Path:
    """부여한 가중치와 실제 점수 기여도를 나란히 비교.

    가중치는 합이 1, 기여도는 합이 100% 라 백분율로 놓으면 직접 비교됩니다.
    두 막대의 길이가 어긋나는 폭이 곧 개수 스케일이 가중치를 밀어낸 정도입니다.
    """
    setup_font(lang)
    df = breakdown.sort_values("contribution_pct")
    names = [L.facility(f, lang) for f in df.index]
    y = range(len(df))
    h = 0.4

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh([i + h / 2 for i in y], df["weight_pct"], height=h,
            color="#9AB6D4", label=L.text("declared_weight", lang))
    ax.barh([i - h / 2 for i in y], df["contribution_pct"], height=h,
            color="#C0504D", label=L.text("actual_contribution", lang))

    ax.set_yticks(list(y))
    ax.set_yticklabels(names)
    ax.set_xlabel(L.text("pct_of_total", lang))
    ax.set_title(title or L.text("contribution_title", lang))
    ax.legend(loc="lower right")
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
    lang: str = "ko",
    top_n: int | None = None,
) -> Path:
    """보고서 그림 13~15에 대응 — 구 하나의 그리드 점수 단계 구분도."""
    setup_font(lang)
    sub = cells[cells["district"] == district]
    k = top_n if top_n is not None else cfg.top_n_sites

    fig, ax = plt.subplots(figsize=(8, 8))
    sub.plot(
        column="score",
        cmap="OrRd",
        linewidth=0.4,
        edgecolor="#888888",
        legend=True,
        legend_kwds={"label": L.text("score", lang), "shrink": 0.6},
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

    ax.set_title(
        L.text("choropleth_title", lang).format(district=L.district(district, lang), k=k)
    )
    ax.set_axis_off()
    fig.tight_layout()
    return _save(fig, path)


def make_folium_map(
    cfg: Config,
    cells: gpd.GeoDataFrame,
    top: pd.DataFrame,
    path: str | Path,
    *,
    lang: str = "ko",
) -> Path:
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
        legend_name=L.text("map_legend", lang),
    ).add_to(m)

    tooltip_fmt = L.text("map_tooltip", lang)
    for r in top.itertuples():
        folium.Marker(
            [r.lat, r.lon],
            tooltip=tooltip_fmt.format(
                district=L.district(r.district, lang), gid=r.id, score=r.score
            ),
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
