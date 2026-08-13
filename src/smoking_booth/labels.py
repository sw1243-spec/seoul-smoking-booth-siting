"""차트·표에 쓰는 한국어/영어 라벨.

데이터의 키는 한국어 그대로 두고(원본 컬럼명이라 바꾸면 매핑이 늘어남),
표시용 문자열만 여기서 갈아끼웁니다.
"""

from __future__ import annotations

DISTRICTS = {
    "강북구": "Gangbuk-gu",
    "중랑구": "Jungnang-gu",
    "금천구": "Geumcheon-gu",
}

FACILITIES = {
    "버스정류장": "Bus stop",
    "지하철역": "Subway station",
    "주차장": "Parking lot",
    "공원": "Park",
    "도서관": "Library",
    "pc방": "Internet café",
    "노래방": "Karaoke",
    "단란주점": "Small bar",
    "유흥주점": "Nightlife bar",
    "숙박업": "Lodging",
    "병의원": "Clinic / hospital",
    "어린이집": "Daycare",
    "유치원": "Kindergarten",
    "초중고": "School (K-12)",
}

TEXT = {
    "ko": {
        "demand": "흡연 수요량",
        "demand_title": "자치구별 흡연 수요량 (민원 비율 + 흡연율)",
        "weight": "가중치",
        "weight_title": "시설별 변수 중요도",
        "weight_compare_title": "가중치 방식별 비교",
        "method": "방식",
        "score": "적합성 점수",
        "choropleth_title": "{district} 그리드별 흡연 부스 적합성 점수 (상위 {k}개 강조)",
        "map_legend": "흡연 부스 적합성 점수",
        "map_tooltip": "{district} · 그리드 {gid} · {score:.3f}점",
        "pct_of_total": "전체 대비 비율 (%)",
        "declared_weight": "부여한 가중치",
        "actual_contribution": "실제 점수 기여",
        "contribution_title": "부여한 가중치 vs 실제 점수 기여도",
    },
    "en": {
        "demand": "Smoking demand",
        "demand_title": "Smoking demand by district (complaint ratio + smoking rate)",
        "weight": "Weight",
        "weight_title": "Feature importance by facility type",
        "weight_compare_title": "Weighting methods compared",
        "method": "Method",
        "score": "Suitability score",
        "choropleth_title": "{district} — smoking booth suitability by 500 m cell (top {k} highlighted)",
        "map_legend": "Smoking booth suitability score",
        "map_tooltip": "{district} · cell {gid} · {score:.3f}",
        "pct_of_total": "Share of total (%)",
        "declared_weight": "Assigned weight",
        "actual_contribution": "Actual score contribution",
        "contribution_title": "Assigned weight vs actual contribution to the score",
    },
}


def district(name: str, lang: str = "ko") -> str:
    return DISTRICTS.get(name, name) if lang == "en" else name


def facility(name: str, lang: str = "ko") -> str:
    return FACILITIES.get(name, name) if lang == "en" else name


def text(key: str, lang: str = "ko") -> str:
    table = TEXT.get(lang, TEXT["ko"])
    return table.get(key, TEXT["ko"].get(key, key))


def needs_korean_font(lang: str) -> bool:
    """영어 모드에서는 한글 폰트를 찾지 못해도 경고할 필요가 없습니다."""
    return lang != "en"
