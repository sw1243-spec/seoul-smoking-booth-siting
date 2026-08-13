# Validation notes

*[한국어](validation-notes.ko.md)*

A record of checking the pipeline output against the 2024 QGIS results.
The point is to make the results verifiable by writing down **what matches, what
does not, and why**.

---

## Summary

| Item | Result |
|---|---|
| District selection (Gangbuk · Jungnang · Geumcheon) | ✅ exact match |
| Grid coordinates (298 cells) | ✅ 0.000000 m error |
| Score formula (Σ weight × count) | ✅ confirmed |
| Top 3 cells per district | ⚠️ **8 / 9** match |
| Random forest performance figures | ❌ not computable (target data lost) |
| No-smoking buffers → smokable area | ⏸️ on hold (point layer lost) |

---

## 1. What matches

### District selection — exact

Recomputing from complaint counts and smoking rates reproduces the ranking:
Gangbuk-gu (20.308929) · Jungnang-gu (18.528316) · Geumcheon-gu (18.417838).

### Grid definition — zero error

The grid is defined as:

```
origin (179191.376, 466863.5442) · cell 500 m · id = col × 61 + row + 1
```

Coordinates computed from this definition match the data's
`left/top/right/bottom` for all 298 cells with zero error.
`tests/test_grid.py` verifies this on every run.

### Score formula — confirmed

The report only states that "the feature importance is multiplied by each
facility count", without specifying whether the counts were normalized. Comparing
each normalization option (min-max / z-score / √ / log1p) shows that only raw
counts reproduce the report's top cells and score scale.
`score_grid(..., normalize=...)` lets you check this directly.

### Top cells — 8 of 9

| District | 2024 result | Pipeline | Outcome |
|---|---|---|---|
| Gangbuk-gu | 2759, 2760, 2820 | 2759, 2760, 2820 | ✅ same, in order |
| Jungnang-gu | 3561, 3440, 3443 | 3440, 3561, 3443 | ⚠️ same cells, 1st/2nd swapped |
| Geumcheon-gu | 1269, 1517, 1331 | 1269, 1331, 1455 | ⚠️ 2 match, 1517 missing |

**Cross-check**: converting the centroid of Gangbuk cell 2759 to WGS84 gives
(127.0220, 37.6406) — the same spot as the street-view capture labelled
"Hancheon-ro 148-gil, Suyu-dong, Gangbuk-gu" in the report. That is independent
evidence that the grid definition and CRS are right.

### Why the scores differ slightly

Score values run marginally above or below the report (e.g. cell 2759: report
19.561172 → pipeline 20.028170). The direction varies by cell, so it is not a
simple scale factor.

The surviving count spreadsheets were last modified **2024-12-16**; the final
report is dated **2024-12-19**. In between, the facility data was probably
refreshed, or counts were recomputed against the buffer-clipped smokable area.
The latter would naturally move values in different directions per cell as
buffered-out facilities drop away.

Geumcheon 1517 differs most (report 14.038206 vs pipeline 6.620498), meaning its
facility counts changed substantially.

---

## 2. What cannot be computed

### Random forest performance figures — target data lost

Report table 3:

| Metric | Baseline model | Tuned model |
|---|---|---|
| RMSE | 40,105 | 34,875 |
| R² | 0.783 | 0.836 |

**These figures cannot be recomputed from the surviving data.**

The grid count files contain no dependent-variable column. The 14 facility
columns split exactly into "11 demand variables + 3 youth facilities", leaving
nothing spare. An RMSE of 40,105 implies target values on the order of 10⁴–10⁵,
and nothing of that magnitude (floating population, de-facto population, etc.)
appears in the data list in section 2 of the report either. A separate target
table almost certainly existed and was lost.

**What this repository does instead**

1. The default weights are the **published importances** (`report`) from table 4.
   Using them reproduces the final result, so there is no need to retrain
   anything.
2. The `rf` method **redefines the target explicitly** — following the report's
   own wording ("predicting smoking demand"), it uses the demand value of the
   district a cell belongs to (complaint ratio + smoking rate). That differs from
   the 2024 target, so the metrics differ too.

   | Model | n_estimators | max_depth | RMSE | R² |
   |---|---|---|---|---|
   | Baseline | 100 | none | 0.6015 | 0.5589 |
   | Tuned | 200 | 5 | 0.6930 | 0.4146 |

   The target is constant within a district, so it has no cell-level
   discriminative power and R² is low. **Do not read these as the performance in
   report table 3.**
3. `entropy` weighting, which needs no dependent variable at all, is included for
   comparison. For data whose target is lost, it is the methodologically more
   honest option.
4. Sensitivity analysis shows the top cells barely move whichever weighting is
   used ([methodology.md](methodology.md), step 7) — the conclusion holds even
   though the model cannot be rebuilt as it was.

### No-smoking buffers — point layer lost

Per-facility point coordinates no longer exist (only grid-level aggregate
counts survive). The operations are fully implemented in
`src/smoking_booth/exclusion.py` and switch on automatically once CSVs are
placed in `data/raw/points/`.

---

## 3. Errata found in the report

Things confirmed while porting the analysis to code.

### Table 4 — parking lot importance

Table 4 lists parking lots at **0.45455**. With that value the 11 importances sum
to 1.36, which contradicts the definition of feature importance. The section 6
summary gives the same value as **0.045455**, which brings the sum to 1.000010.
Treating it as a misplaced decimal point, 0.045455 is used.

Using 0.45455 would push Geumcheon cell 1269 — which has 105 parking lots — to a
score of 54.01, far from the report's 18.90. 0.045455 is the correct one.

### Table 7 vs table 8 — Geumcheon cell number

The same site appears as **1269** in table 7 and **1259** in table 8. The score
(18.901853) is identical, so it is the same cell. No cell 1259 exists in the
count data, so **1269** is correct.

### Body text — bus stop importance

Section 4 gives the baseline model's top variable as "bus stop (117%)". This is a
typo for 11.7%.

### Body text — figure references

Section 4 says "figure 1 shows the complaint ratio by district" and "figure 2
shows the smoking rate by district", but those are actually figures 3, 4 and 5.
Figures 1 and 2 are the secondhand-smoke survey results.

### Complaint data — rounding discrepancy

In `민원수+흡연율.xlsx`, the Seongdong-gu row's `Result` value differs from the
recomputed numerator/denominator by 2.7 × 10⁻⁷. That is display rounding and has
no effect on results, but the pipeline never trusts the stored value and always
recomputes from numerator and denominator.

---

## 4. Limitations stated in the report

Raised in section 6 of the report itself, and confirmed again during validation.

1. **Fragile demand definition** — complaint ratio and smoking rate are summed
   without normalization, so the larger-scale smoking rate dominates the ranking.
   The pipeline exposes each term's share via `share_complaint` /
   `share_smoking_rate`.
2. **Duplicate complaints not removed** — counts searched by the keywords
   '흡연 / 금연 / 담배' were summed without deduplication. The source data survives
   only in aggregate form, so this still cannot be corrected.
3. **Point-based approximation** — fixed-radius buffers around representative
   points stand in for the property boundaries of daycares, schools, clinics and
   libraries. Boundary vector data would let the no-smoking zones follow actual
   property lines.

---

## 5. Improvements over the 2024 workflow

| # | 2024 | Now |
|---|---|---|
| 1 | Buffering in EPSG:4326 (degrees), 10 m → 0.000101° | Buffering directly in EPSG:5181 (metres) — no conversion, no distortion |
| 2 | QGIS GUI plus spreadsheets | `python scripts/run_pipeline.py`, one line |
| 3 | Parameters scattered across manual steps | Consolidated in `config.yaml` |
| 4 | One weighting method, unclear target | Four methods + explicit target + sensitivity analysis |
| 5 | Grid definition tied to the project file | Defined in code, verified by tests |
| 6 | No verification step | 60 tests, including comparison against the 2024 results |
| 7 | Results only as tables in a document | CSV · GeoJSON · PNG · interactive HTML map |

### Buffer CRS problem in detail

Converting 10 m → 0.000101° and 60 m → 0.000609° assumes roughly 99,000 m per
degree — the geometric mean of a degree of latitude (≈111.0 km) and a degree of
longitude (≈88.3 km) at Seoul's latitude. Applying an isotropic buffer in degrees
produces different real ground distances by direction.

| Intended radius | Actual east–west | Actual north–south |
|---|---|---|
| 10 m | 8.9 m | 11.2 m |
| 60 m | 53.8 m | 67.6 m |

The 60 m school buffer therefore reaches only 53.8 m east–west, short of the
50 m protection zone plus 10 m point allowance it was based on. The grid data is
already in EPSG:5181 (metres), so buffering now happens in metres with no
conversion.
