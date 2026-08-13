# 서울시 흡연 부스 최적 입지 선정

*[English README](README.md)*

랜덤 포레스트 변수 중요도와 500m 격자 공간분석으로 서울시 흡연 부스 설치
우선순위를 정하는 GIS 프로젝트입니다.

2024년에 QGIS와 스프레드시트로 진행한 분석을, **`python scripts/run_pipeline.py`
한 줄로 전 과정이 실행되는 파이프라인**으로 정리했습니다.

> **검증**: 자치구 선정 완전 일치 · 격자 정의 오차 0.000000 m ·
> 구별 상위 입지 **9개 중 8개** 일치 · 테스트 60개 통과
>
> 파이프라인 결과를 2024년 분석 결과와 대조한 내용은
> [`docs/validation-notes.ko.md`](docs/validation-notes.ko.md) 에 정리해 두었습니다.

---

## 문제

서울의 금연구역은 약 **1만 개**인데 실외 흡연시설은 **82개**뿐입니다.
서울연구원 설문에서 흡연자가 지정 구역 밖에서 담배를 피우는 이유 1위는
"흡연 구역을 찾기 어려워서"(87.5%)였고, 시민의 85.9%가 길거리에서 간접흡연을
경험했다고 답했습니다.

부스를 모든 곳에 놓을 예산과 부지는 없습니다. **어디에 먼저 놓아야 하는가**를
데이터로 답하는 것이 이 분석의 목표입니다.

---

## 접근

```
1. 자치구 선정    민원 비율 + 흡연율 → 흡연 수요량 상위 3개 구
2. 격자 생성      서울 전역 500m 격자 → 대상 3개 구 298개 셀
3. 시설 집계      셀별 시설 개수 14종 (수요 변수 11 + 청소년 시설 3)
4. 가중치 산출    랜덤 포레스트 변수 중요도  (+ 비교군 3종)
5. 적합성 점수    Σ (가중치 × 셀 안의 시설 개수)
6. 금연구역 제외  시설 버퍼 60m/10m 차집합 → 흡연 가능 영역
7. 최종 입지      구별 상위 3개 셀 → 로드뷰 확인
```

자세한 근거와 파라미터는 [`docs/methodology.ko.md`](docs/methodology.ko.md) 참고.

---

## 결과

**분석 대상 구** — 강북구(20.31) · 중랑구(18.53) · 금천구(18.42)

<img src="docs/output-samples/ko/district_ranking.png" width="520">

**최종 입지 9곳**

| 구 | 그리드 | 주소 | 점수 | 선정 이유 |
|---|---|---|---|---|
| 강북구 | 2759 | 한천로 148길 인근 | 19.56 | 지하철역·유해시설 다수, 접근성 양호 |
| | 2760 | 도봉로 81길 인근 | 17.26 | 상업시설 밀집, 주차장 다수 |
| | 2820 | 한천로 1057 인근 | 11.25 | 노래방·주점 밀집, 사거리 발달 |
| 중랑구 | 3561 | 용마산로 115길 인근 | 11.93 | 병의원·유해시설·주차장 다수 |
| | 3440 | 망우로 55길 인근 | 11.52 | 지하철역 인접, 노래방 밀집 |
| | 3443 | 사가정로 46길 인근 | 9.12 | 아파트 단지 인근, PC방·노래방 다수 |
| 금천구 | 1269 | 가산디지털1로 인근 | 18.90 | 지하철역 중첩, 버스정류장·병의원 다수 |
| | 1517 | 독산로 68길 인근 | 14.04 | 주차장 다수, 상업·주거 밀집 |
| | 1331 | 벚꽃로 278 인근 | 14.01 | 상업시설·아울렛 인접, 유동인구 많음 |

**그리드별 적합성 점수** (파이프라인 산출)

| 강북구 | 중랑구 | 금천구 |
|---|---|---|
| <img src="docs/output-samples/ko/choropleth_gangbuk.png" width="270"> | <img src="docs/output-samples/ko/choropleth_jungnang.png" width="270"> | <img src="docs/output-samples/ko/choropleth_geumcheon.png" width="270"> |

**입지별 신뢰도** — 가중치 5가지 × 정규화 5가지, 총 10가지 조합에서
강북 **2760**, 중랑 **3440·3561**, 금천 **1331** 은 예외 없이 선정됩니다.
강북 2759와 중랑 3443은 9번, 반면 금천 1269는 6번, 1517은 3번만 등장합니다.
9곳의 근거 강도가 서로 다릅니다 — [`docs/weighting-analysis.ko.md`](docs/weighting-analysis.ko.md).

<img src="docs/output-samples/ko/weight_comparison.png" width="620">

---

## 실행

```bash
git clone https://github.com/sw1243-spec/seoul-smoking-booth-siting.git
cd seoul-smoking-booth-siting
pip install -r requirements.txt
python scripts/run_pipeline.py
```

분석에 필요한 데이터는 저장소에 포함돼 있어 바로 돌아갑니다.

```bash
python scripts/run_pipeline.py --weighting entropy   # 가중치 방식 변경
python scripts/run_pipeline.py --tune-rf             # RF 하이퍼파라미터 탐색
python scripts/run_pipeline.py --lang ko             # 한국어 라벨 (기본값은 영어)
python scripts/run_pipeline.py --no-maps             # 지도 생략 (빠른 실행)
python scripts/analyze_weighting.py                  # 가중치 설계 진단
pytest tests -q                                      # 테스트 60개
```

### 산출물 (`outputs/`)

| 경로 | 내용 |
|---|---|
| `map.html` | 후보지 마커가 찍힌 인터랙티브 지도 |
| `figures/` | 구 선정 차트, 가중치 비교, 구별 단계 구분도 |
| `tables/top_sites.csv` | 구별 상위 입지와 위경도 |
| `tables/agreement_with_report.csv` | 2024년 분석 결과와의 대조표 |
| `tables/sensitivity_by_method.csv` | 가중치 방식별 민감도 |
| `tables/weighting_*.csv` | 가중치 진단 (기여도·안정성·정규화) |
| `geo/grid_scores.geojson` | 점수가 붙은 그리드 폴리곤 (QGIS에서 열기) |

---

## 구조

```
config.yaml                  모든 파라미터 (좌표계·격자·버퍼·RF·가중치)
data/raw/                    분석에 쓰는 가공 데이터 4종
src/smoking_booth/
├─ config.py                 config.yaml 로딩
├─ data.py                   엑셀 → 정규화된 스키마
├─ districts.py              1단계 자치구 선정
├─ grid.py                   500m 격자 생성·클리핑
├─ weights.py                가중치 4종 (report / rf / entropy / equal)
├─ scoring.py                적합성 점수, 결과 대조, 민감도
├─ analysis.py               가중치 진단·입지 안정성
├─ exclusion.py              금연구역 버퍼 → 흡연 가능 영역
├─ labels.py                 한국어/영어 표시 라벨
└─ viz.py                    차트·단계 구분도·folium 지도
scripts/run_pipeline.py      전체 실행
scripts/analyze_weighting.py 가중치 설계 진단
tests/                       테스트 60개
docs/                        방법론·검증 노트·가중치 분석
```

---

## 2024년 작업에서 개선한 점

| 2024년 | 현재 |
|---|---|
| EPSG:4326(도)에서 버퍼링, 10m → 0.000101도로 환산 | EPSG:5181(미터)에서 직접 버퍼링 — 환산·왜곡 없음 |
| QGIS GUI 수작업 + 스프레드시트 | 명령어 한 줄로 전 과정 실행 |
| 파라미터가 조작 과정에 흩어져 있음 | `config.yaml` 한 곳에 집약 |
| 가중치 산출 1개 방식, 종속변수 불명확 | 4개 방식 + 타깃 명시 + 민감도 분석 |
| 격자 정의가 QGIS 프로젝트 파일에 묶여 있음 | 코드로 정의, 언제든 재생성·테스트 |
| 검증 절차 없음 | 테스트 60개 (2024년 결과 대조 포함) |
| 결과가 문서 안 표로만 존재 | CSV · GeoJSON · PNG · 인터랙티브 지도 |

### 버퍼 좌표계 문제

2024년에는 위경도(도) 좌표에서 작업해 10m 버퍼를 0.000101도로 환산해 넣었습니다.
서울 위도에서 경도 1도는 약 88.3 km, 위도 1도는 약 111.0 km 라 같은 도 값이라도
동서와 남북의 실제 거리가 다릅니다. 그 결과 버퍼가 원이 아니라 남북으로 길쭉한
타원이 됩니다.

| 의도한 반경 | 실제 동서 | 실제 남북 |
|---|---|---|
| 10 m | 8.9 m | 11.2 m |
| 60 m | 53.8 m | 67.6 m |

학교 60m 버퍼가 동서로는 53.8m라, 근거였던 절대보호구역 50m + 포인트 보정 10m 를
동서 방향에서는 충족하지 못합니다. 그리드 데이터가 이미 EPSG:5181(미터)이므로
지금은 환산 없이 미터로 직접 버퍼링합니다.

### 격자 정의

분석 격자는 코드에 완전히 명세돼 있어 서울 어느 구역이든 다시 생성할 수 있습니다.

```
좌표계   EPSG:5181 (Korea 2000 / Central Belt, 중부원점)
원점     (179191.376, 466863.5442)
셀 크기  500 m
id       col_index × 61 + row_index + 1
```

테스트가 298개 셀 전부에 대해 이 정의를 오차 0으로 검증합니다. 교차 검증으로, 강북구 2759번 셀의
중심 좌표를 WGS84로 변환하면 (127.0220, 37.6406) — 보고서 로드뷰 캡처에 찍힌
"강북구 수유동 한천로148길"과 일치합니다.

---

## 프로젝트 정보

| | |
|---|---|
| 제목 | 서울특별시 구별 흡연 부스 입지 선정 |
| 팀원 | 진세운, 김소리, 양희주 |
| 시기 | 2024년 |
| 도구 | QGIS, Google 스프레드시트, Python (scikit-learn, geopandas) |
| 보고서 | [`docs/original-report.pdf`](docs/original-report.pdf) |
| 그림 | [`docs/figures/`](docs/figures/) — QGIS 산출 지도·차트 13장 |

2024년 QGIS 결과물 일부:

| 세 개 구 그리드 (그림 9) | 강북구 흡연 가능 영역 (그림 12) |
|---|---|
| <img src="docs/figures/fig09.png" width="400"> | <img src="docs/figures/fig12.png" width="400"> |

---

## 한계

- **랜덤 포레스트 성능 지표는 다시 계산할 수 없습니다.** 학습에 쓴 종속변수
  테이블이 유실됐습니다. 기본 가중치는 보고서가 확정한 변수 중요도를 그대로
  쓰며, `rf` 방식은 타깃을 명시적으로 재정의한 별개의 모델입니다. 자세한 내용은
  [`docs/validation-notes.ko.md`](docs/validation-notes.ko.md).
- **흡연 수요량 정의가 취약합니다.** 민원 비율(0.006~0.171)과 흡연율(11.7~20.3)을
  정규화 없이 더해 흡연율이 순위를 지배합니다. 보고서 6장에서도 같은 점을
  지적했습니다.
- **금연구역 버퍼 단계는 기본 실행에서 건너뜁니다.** 시설 포인트 좌표가
  남아있지 않아서입니다. 연산은 구현돼 있고 `data/raw/points/` 에 CSV를 넣으면
  자동으로 켜집니다 ([`안내`](data/raw/points/README.ko.md)).
- **부지 경계 대신 포인트 근사를 씁니다.** 학교·병의원 등의 경계 폴리곤이 있으면
  실제 부지를 따라 금연구역을 그릴 수 있습니다.

---

## 라이선스

코드는 [MIT](LICENSE). 보고서 PDF와 그림은 저작자(위 3인)의 저작물이며,
데이터는 각 제공기관의 이용약관을 따릅니다 ([`data/README.ko.md`](data/README.ko.md)).
