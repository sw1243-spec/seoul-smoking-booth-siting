# Methodology

*[한국어](methodology.ko.md)*

The analysis procedure of 「서울특별시 구별 흡연 부스 입지 선정」 (2024), together
with the points that changed when it was written up as code.

---

## The problem

Seoul has roughly 10,000 no-smoking zones on the national open-data portal, but
only 82 outdoor smoking facilities. In a Seoul Institute survey, the top reason
smokers light up outside designated areas was *"the designated areas are hard to
find"* (87.5%), and about half of respondents had never seen or used a smoking
booth at all.

There is no budget or land to place a booth wherever demand exists. On top of
that, current rules leave installation to the voluntary judgement of whoever owns,
occupies or manages the site. So the goal here is to decide **where a booth does
the most good first**, from data.

---

## Step 1 · Selecting the districts

```
smoking demand = (smoking-related complaints ÷ total complaints) + district smoking rate
```

Dividing by total complaints is meant to adjust for districts that simply file
more complaints because more people live there. The top three districts become
the study area.

| Rank | District | Complaint ratio | Smoking rate (%) | Demand |
|---|---|---|---|---|
| 1 | Gangbuk-gu | 0.008929 | 20.3 | **20.308929** |
| 2 | Jungnang-gu | 0.028316 | 18.5 | **18.528316** |
| 3 | Geumcheon-gu | 0.017838 | 18.4 | **18.417838** |
| 4 | Gwanak-gu | 0.010381 | 17.3 | 17.310381 |
| 5 | Seodaemun-gu | 0.021911 | 17.2 | 17.221911 |

> **Limitation (raised in section 6 of the report itself)**
> The complaint ratio spans 0.006–0.171 while the smoking rate spans 11.7–20.3.
> Summing them without normalization lets the smoking rate decide the ranking
> outright. Seocho-gu, first by complaint ratio (0.171), ends up 22nd because its
> smoking rate is low.
> The pipeline emits `share_complaint` / `share_smoking_rate` so this bias is
> visible rather than buried.

---

## Step 2 · The 500 m grid

A 500 m × 500 m grid is laid over the Seoul administrative boundary, and only
cells intersecting the three target districts are kept
(Gangbuk 127 + Jungnang 95 + Geumcheon 76 = **298 cells**).

Why 500 m: the KDCA health distance for avoiding secondhand smoke exposure is
10 m, and 500 m is roughly a 10-minute walk — a reasonable radius for judging
whether a booth is actually reachable.

### Grid definition

The grid is defined as follows. It is specified in code, so any part of Seoul can
be regenerated on demand.

```
CRS     EPSG:5181 (Korea 2000 / Central Belt, metres)
Origin  (179191.376, 466863.5442)   ← top-left
Cell    500 m
id      col_index × 61 + row_index + 1
left    origin_x + col_index × 500
top     origin_y − row_index × 500
```

The test suite checks this definition against all 298 cells and matches with
**0.000000 m** error (`tests/test_grid.py`). `grid.seoul_grid()` generates the
full Seoul grid.

---

## Step 3 · Facility variables

Facilities are counted per cell.

**11 demand variables** — used in scoring

| Group | Facilities | Why |
|---|---|---|
| Adjacent to no-smoking zones | Library, clinic/hospital | The whole property is a no-smoking zone, so demand piles up just outside |
| Foot traffic | Bus stop, subway station, park | High footfall implies high demand |
| Observed smoking spaces | Parking lot | A 2020 study of smoker behaviour classified real smoking spaces into leftover space, parking lots, and gaps between buildings; parking lots were adopted as the one easiest to locate |
| Nightlife | Internet café, karaoke, small bar, nightlife bar, lodging | Commercial venues where smoking demand concentrates |

**3 excluded variables** — daycare, kindergarten, K-12 school

Youth facilities were left out of demand estimation. Starting to smoke before 20
is associated with stronger nicotine dependence, and keeping booths away from
youth facilities aligns with public policy. They are, however, **still used for
the no-smoking buffers**.

---

## Step 4 · Deriving weights

The 2024 analysis trained a random forest regressor and used its **feature
importances** as weights. The model's predictions were never used.

Here weight derivation is a swappable strategy with four options.

| Method | Description | Needs a target |
|---|---|---|
| `report` | Feature importances published in table 4 (**default**) | no |
| `rf` | Random forest importances | yes |
| `entropy` | Entropy weighting (objective MCDM method) | no |
| `equal` | Uniform weights (baseline) | no |

### Weights by method

| Facility | report | rf | entropy | equal |
|---|---|---|---|---|
| Bus stop | **0.1493** | **0.4732** | 0.0490 | 0.0909 |
| Karaoke | 0.1266 | 0.0421 | 0.0712 | 0.0909 |
| Nightlife bar | 0.1234 | 0.0205 | **0.1477** | 0.0909 |
| Lodging | 0.1136 | 0.0495 | 0.0867 | 0.0909 |
| Subway station | 0.0958 | 0.0095 | 0.1315 | 0.0909 |
| Small bar | 0.0909 | 0.0367 | 0.0967 | 0.0909 |
| Clinic / hospital | 0.0811 | 0.1257 | 0.0624 | 0.0909 |
| Internet café | 0.0731 | 0.0605 | 0.0641 | 0.0909 |
| Park | 0.0504 | 0.0162 | **0.1516** | 0.0909 |
| Library | 0.0504 | 0.0607 | 0.0518 | 0.0909 |
| Parking lot | 0.0455 | 0.1053 | 0.0873 | 0.0909 |

> The `rf` target problem is covered in [validation-notes.md](validation-notes.md).
> How much the weighting mattered at all is measured in
> [weighting-analysis.md](weighting-analysis.md) — less than you would expect.

---

## Step 5 · Suitability score

```
score(cell) = Σ_facility ( weight_facility × facility count in the cell )
```

As in the 2024 calculation, weights multiply **raw counts** with no
normalization. Normalizing removes the advantage of cells with overwhelming
counts (for example Geumcheon 1269 with 105 parking lots) and changes the
outcome. `score_grid(..., normalize=...)` lets you check this.

---

## Step 6 · No-smoking buffers (optional)

Buffering each facility point and subtracting the union from the district area
leaves the *smokable area*.

| Facility | Radius | Basis |
|---|---|---|
| Daycare, kindergarten, K-12 | 60 m | Educational Environment Protection Act art. 8 — 50 m absolute protection zone, plus 10 m to allow for point representation |
| Library, clinic/hospital | 10 m | Whole property is a no-smoking zone; approximated from a point |
| Bus stop, subway station | 10 m | Seoul ordinance — 10 m radius no-smoking zone |

**Improvement**: in 2024 the buffering had to happen in EPSG:4326 (degrees), so
10 m was converted to 0.000101° and 60 m to 0.000609° at latitude 37. Since a
degree of latitude and a degree of longitude are different real distances, those
buffers come out as ellipses rather than circles — a degree of longitude is about
21% shorter at Seoul's latitude. This repository buffers directly in EPSG:5181
(metres), which the data already uses, so there is no conversion and no
distortion.

This step needs facility point coordinates. That layer no longer exists, so the
step is skipped by default — see [`../data/raw/points/README.md`](../data/raw/points/README.md).

---

## Step 7 · Results

The top three cells per district become the final candidates, verified on street
view (report table 8).

Sensitivity — top three cells under each weighting method:

| Method | Gangbuk-gu | Jungnang-gu | Geumcheon-gu |
|---|---|---|---|
| report | 2759, 2760, 2820 | 3440, 3561, 3443 | 1269, 1331, 1455 |
| rf | 2760, 2820, 2826 | 3561, 3440, 3504 | 1269, 1520, 1331 |
| entropy | 2760, 2759, 2820 | 3440, 3561, 3443 | 1269, 1331, 1517 |
| equal | 2759, 2760, 2820 | 3561, 3440, 3443 | 1269, 1331, 1517 |

**2760 · 2820** (Gangbuk), **3440 · 3561** (Jungnang) and **1269 · 1331**
(Geumcheon) survive every weighting method.

Widening this to all ten weighting × normalization combinations narrows it
further — only Gangbuk 2760, Jungnang 3440 · 3561 and Geumcheon 1331 are selected
every time. Per-site confidence is tabulated in
[weighting-analysis.md](weighting-analysis.md).

---

## References

1. 이근원, 김주연, 장영호. "흡연자의 행태분석을 통한 흡연위치 및 흡연공간의 유형에 관한 연구". *Journal of the Korean Institute of Spatial Design* 15(8), 417–428. 2020.
2. 최은진. "흡연과 간접흡연 경험에 따른 담배 규제 정책 요구도". Korea Institute for Health and Social Affairs. 2019.
3. 김진아. "시민호흡권 개선 위한 흡연부스 운영방안". The Seoul Institute. 2018.
4. Ministry of Health and Welfare. "2024년 금연구역 지정·관리 업무지침". 2024.
