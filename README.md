# Siting Smoking Booths in Seoul

*[한국어 README](README.ko.md)*

A GIS project that ranks where Seoul should install outdoor smoking booths,
using random forest feature importance over a 500 m analysis grid.

The analysis was originally carried out in 2024 with QGIS and spreadsheets.
This repository turns it into a pipeline that runs end to end with
**one command**: `python scripts/run_pipeline.py`.

> **Validation**: district selection matches exactly · grid geometry verified to
> **0.000000 m** · **8 of 9** top sites match · 60 tests passing
>
> What matches, what does not, and why — see
> [`docs/validation-notes.md`](docs/validation-notes.md).

---

## The problem

Seoul has roughly **10,000 no-smoking zones** but only **82 outdoor smoking
facilities**. In a Seoul Institute survey, the top reason smokers light up
outside designated areas was *"the designated areas are hard to find"* (87.5%),
and 85.9% of residents reported secondhand smoke exposure on the street.

There is no budget or land to put a booth everywhere. The goal here is to answer
**where to put them first**, from data.

---

## Approach

```
1. Select districts   complaint ratio + smoking rate → top 3 districts by demand
2. Build grid         500 m grid over Seoul → 298 cells across the 3 districts
3. Count facilities   14 facility types per cell (11 demand + 3 youth)
4. Derive weights     random forest feature importance (+ 3 comparison methods)
5. Score cells        Σ (weight × facility count in cell)
6. Exclude zones      subtract 60 m / 10 m no-smoking buffers
7. Final sites        top 3 cells per district → verify on street view
```

Full reasoning and parameters: [`docs/methodology.md`](docs/methodology.md).

---

## Results

**Selected districts** — Gangbuk-gu (20.31) · Jungnang-gu (18.53) · Geumcheon-gu (18.42)

<img src="docs/output-samples/district_ranking.png" width="520">

**Nine recommended sites**

| District | Cell | Location | Score | Rationale |
|---|---|---|---|---|
| Gangbuk-gu | 2759 | Hancheon-ro 148-gil | 19.56 | Subway and nightlife density, good access |
| | 2760 | Dobong-ro 81-gil | 17.26 | Dense commercial strip, several parking lots |
| | 2820 | Hancheon-ro 1057 | 11.25 | Karaoke and bars, developed intersection |
| Jungnang-gu | 3561 | Yongmasan-ro 115-gil | 11.93 | Clinics, nightlife venues, parking |
| | 3440 | Mangu-ro 55-gil | 11.52 | Adjacent to subway, karaoke cluster |
| | 3443 | Sagajeong-ro 46-gil | 9.12 | Near apartments, internet cafés and karaoke |
| Geumcheon-gu | 1269 | Gasan Digital 1-ro | 18.90 | Overlapping subway lines, bus stops, clinics |
| | 1517 | Doksan-ro 68-gil | 14.04 | Many parking lots, mixed commercial/residential |
| | 1331 | Beotkkot-ro 278 | 14.01 | Commercial and outlet district, heavy foot traffic |

**Suitability score per grid cell**

| Gangbuk-gu | Jungnang-gu | Geumcheon-gu |
|---|---|---|
| <img src="docs/output-samples/choropleth_gangbuk.png" width="270"> | <img src="docs/output-samples/choropleth_jungnang.png" width="270"> | <img src="docs/output-samples/choropleth_geumcheon.png" width="270"> |

**How stable is each site?** Across all ten weighting × normalization
combinations, Gangbuk **2760**, Jungnang **3440·3561** and Geumcheon **1331**
are selected every single time. Gangbuk 2759 appears in 9, Jungnang 3443 in 9 —
but Geumcheon 1269 in only 6 and 1517 in only 3. The nine sites do not carry
equal confidence; see [`docs/weighting-analysis.md`](docs/weighting-analysis.md).

<img src="docs/output-samples/weight_comparison.png" width="620">

---

## Running it

```bash
git clone https://github.com/sw1243-spec/seoul-smoking-booth-siting.git
cd seoul-smoking-booth-siting
pip install -r requirements.txt
python scripts/run_pipeline.py
```

All data needed for the analysis is committed, so it runs out of the box.

```bash
python scripts/run_pipeline.py --weighting entropy   # switch weighting method
python scripts/run_pipeline.py --tune-rf             # grid-search RF hyperparameters
python scripts/run_pipeline.py --lang ko             # Korean chart labels
python scripts/run_pipeline.py --no-maps             # skip maps (fast run)
python scripts/analyze_weighting.py                  # weighting diagnostics
pytest tests -q                                      # 60 tests
```

### Outputs (`outputs/`)

| Path | Contents |
|---|---|
| `map.html` | Interactive map with candidate-site markers |
| `figures/` | District ranking, weight comparison, per-district choropleths |
| `tables/top_sites.csv` | Top sites per district with lon/lat |
| `tables/agreement_with_report.csv` | Comparison against the 2024 results |
| `tables/sensitivity_by_method.csv` | Sensitivity across weighting methods |
| `tables/weighting_*.csv` | Weighting diagnostics (contribution, stability, normalization) |
| `geo/grid_scores.geojson` | Scored grid polygons (open in QGIS) |

---

## Layout

```
config.yaml                  all parameters (CRS, grid, buffers, RF, weighting)
data/raw/                    four processed datasets used by the analysis
src/smoking_booth/
├─ config.py                 config.yaml loading
├─ data.py                   Excel → normalized schema
├─ districts.py              step 1, district selection
├─ grid.py                   500 m grid construction and clipping
├─ weights.py                four weighting methods
├─ scoring.py                suitability score, comparison, sensitivity
├─ analysis.py               weighting diagnostics and site stability
├─ exclusion.py              no-smoking buffers → smokable area
├─ labels.py                 Korean / English display labels
└─ viz.py                    charts, choropleths, folium map
scripts/run_pipeline.py      end-to-end run
scripts/analyze_weighting.py weighting diagnostics
tests/                       60 tests
docs/                        methodology, validation notes, weighting analysis
```

---

## Method notes

### Weighting

The 2024 analysis trained a random forest and used its **feature importances**
as scoring weights — the model's predictions were never used directly. Here that
step is a swappable strategy:

| Method | Description | Needs a target |
|---|---|---|
| `report` | Feature importances published in the report (**default**) | no |
| `rf` | Random forest importances, target defined explicitly | yes |
| `entropy` | Entropy weighting, a standard objective MCDM method | no |
| `equal` | Uniform weights, as a baseline | no |

All four rank bus stops, nightlife venues, karaoke and clinics near the top.

**How much did the weighting actually matter?** Less than you would expect —
[`docs/weighting-analysis.md`](docs/weighting-analysis.md) measures it. Dropping the
weights entirely and just counting facilities gives a rank correlation of **0.994**
and reproduces all nine 2024 sites. Feature importance is a share of explanatory
work, not a coefficient, and the raw counts (128× spread across facility types)
overwhelm it — subway stations carry 9.6% of the weight but supply 0.5% of the score.

The genuinely sensitive choice turned out to be **normalization**, not weighting.
Across all ten weighting × normalization combinations, Gangbuk 2760, Jungnang
3440·3561 and Geumcheon 1331 appear every single time; Geumcheon 1269 and 1517
appear in only 6 and 3 of them.

<img src="docs/output-samples/importance_vs_contribution.png" width="620">

### Grid definition

The analysis grid is fully specified in code, so any part of Seoul can be
regenerated on demand:

```
CRS     EPSG:5181 (Korea 2000 / Central Belt)
Origin  (179191.376, 466863.5442)
Cell    500 m
id      col_index × 61 + row_index + 1
```

The test suite checks this definition against all 298 cells and matches with zero
error. As an independent check, converting cell 2759's centroid to WGS84 gives
(127.0220, 37.6406) — the same spot as the street-view capture labelled
"Hancheon-ro 148-gil, Suyu-dong, Gangbuk-gu" in the report.

### Buffer CRS

The 2024 work operated in degrees and converted a 10 m buffer to 0.000101°.
At Seoul's latitude one degree of longitude is about 88.3 km while one degree of
latitude is about 111.0 km, so an isotropic buffer in degrees is an ellipse on
the ground:

| Intended | Actual east–west | Actual north–south |
|---|---|---|
| 10 m | 8.9 m | 11.2 m |
| 60 m | 53.8 m | 67.6 m |

The 60 m school buffer therefore reached only 53.8 m east–west, short of the
50 m protection zone plus 10 m point allowance it was based on. The grid data is
already in EPSG:5181 (metres), so buffering now happens directly in metres with
no conversion.

### Improvements over the 2024 workflow

| 2024 | Now |
|---|---|
| Buffers in degrees, 10 m → 0.000101° | Buffers in metres (EPSG:5181), no distortion |
| QGIS GUI plus spreadsheets | One command, end to end |
| Parameters scattered across manual steps | Consolidated in `config.yaml` |
| One weighting method, target unclear | Four methods, explicit target, sensitivity analysis |
| Grid definition tied to the QGIS project | Defined in code, regenerable and tested |
| No verification step | 60 tests, including comparison against 2024 results |
| Results only as tables in a document | CSV, GeoJSON, PNG, interactive map |

---

## Project information

| | |
|---|---|
| Title | 서울특별시 구별 흡연 부스 입지 선정 (Siting smoking booths by district in Seoul) |
| Team | 진세운 (Sewoon Jin), 김소리, 양희주 |
| Year | 2024 |
| Tools | QGIS, Google Sheets, Python (scikit-learn, geopandas) |
| Report | [`docs/original-report.pdf`](docs/original-report.pdf) (Korean) |
| Figures | [`docs/figures/`](docs/figures/) — 13 QGIS maps and charts |

Selected 2024 QGIS output:

| Grid across the three districts | Smokable area, Gangbuk-gu |
|---|---|
| <img src="docs/figures/fig09.png" width="400"> | <img src="docs/figures/fig12.png" width="400"> |

---

## Limitations

- **The random forest performance figures cannot be recomputed.** The target
  table used for training is lost. The default weights are the importances the
  report published; the `rf` method is a separate model with an explicitly
  redefined target. Details in
  [`docs/validation-notes.md`](docs/validation-notes.md).
- **The demand definition is weak.** Complaint ratio (0.006–0.171) and smoking
  rate (11.7–20.3) are summed without normalization, so the smoking rate
  dominates the ranking. The report raised the same point in section 6.
- **The buffer step is skipped by default**, because the facility point
  coordinates are gone. The operation is implemented and switches on
  automatically once CSVs are placed in `data/raw/points/`.
- **Point approximations stand in for site boundaries.** Boundary polygons for
  schools and clinics would let the no-smoking zones follow actual property
  lines.

---

## Documentation

Detailed docs are in Korean:

- [`docs/methodology.md`](docs/methodology.md) — full methodology and rationale
- [`docs/validation-notes.md`](docs/validation-notes.md) — what matches the 2024
  results, what does not, and errata found in the report
- [`docs/weighting-analysis.md`](docs/weighting-analysis.md) — how much the
  weighting scheme actually contributed, and which sites survive every method
- [`data/README.md`](data/README.md) — data sources, schema, preprocessing

---

## License

Code is [MIT](LICENSE). The report PDF and figures belong to their authors
(the three named above); the datasets follow the terms of their respective
providers — see [`data/README.md`](data/README.md).
