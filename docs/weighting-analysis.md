# Weighting diagnostics

*[한국어](weighting-analysis.ko.md)*

The scoring formula in this project is a linear weighted sum.

```
score(cell) = Σ_facility ( feature importance_facility × facility count in the cell )
```

The weights come from the **feature importances** of a random forest regressor.
This is a record of measuring how much that design actually contributed to the
result.

```bash
python scripts/analyze_weighting.py
```

---

## Summary

| Question | Answer |
|---|---|
| Drop the weights entirely and just add up facility counts? | Rank correlation **ρ = 0.994**, and **all 9** of the 2024 sites reproduced |
| Does importance rank equal actual contribution rank? | **No.** 5 of 11 flip by 3 places or more |
| Weighting or normalization — which moves the result more? | **Normalization.** Four weighting methods give near-identical answers; every normalization gives a different one |
| Is Geumcheon's top cell (1269) stable? | **No.** It drops out of the top 3 entirely once anything is normalized |

**In one line**: the random forest weights had almost no influence on the final
site selection. What produced the result was, in effect, "how many facilities are
in this cell".

---

## 1. Feature importance is not a regression coefficient

A regression coefficient means **"one more bus stop raises demand by 0.149"**.
It has units, it has a sign, and it is built to be multiplied.

A random forest's feature importance (MDI, Mean Decrease in Impurity) is
different.

> Every time a tree splits on that variable, the reduction in impurity (variance,
> for regression) is accumulated, weighted by the fraction of samples reaching
> that node → averaged across the forest → normalized to sum to 1.

It is a *share*: **"what fraction of the model's explanatory work did this
variable do?"**

| Property | Consequence |
|---|---|
| Always ≥ 0 | Cannot express "this facility reduces demand" |
| Unitless, sums to 1 | The product with a count has no defined unit |
| Correlated variables split the share | Karaoke, nightlife bars and small bars cluster together, so their importance is divided somewhat arbitrarily |
| Computed on training data | Overfitted splits also register as "important" |
| Biased toward high-variance variables | Wider-ranging variables get more chances to be split on |

Multiplying a share by a count uses a number for something it was not built for.
Section 2 is the result.

---

## 2. Count scale overwhelms the weights

The other side of the multiplication has wildly different scales per facility.

| Facility | Weight | Mean count | Max | Total |
|---|---|---|---|---|
| Bus stop | **0.1493** (1st) | 1.53 | 16 | 455 |
| Karaoke | 0.1266 | 2.69 | 79 | 801 |
| Nightlife bar | 0.1234 | 0.44 | 36 | 130 |
| Lodging | 0.1136 | 0.96 | 26 | 285 |
| Subway station | 0.0958 | **0.08** | 3 | 24 |
| Small bar | 0.0909 | 0.81 | 31 | 241 |
| Clinic / hospital | 0.0811 | **5.19** | 59 | 1546 |
| Internet café | 0.0731 | 2.50 | 35 | 746 |
| Park | 0.0504 | **0.04** | 2 | 12 |
| Library | 0.0504 | 0.56 | 4 | 166 |
| Parking lot | **0.0455** (11th) | 4.29 | **105** | 1279 |

**Weights span 3.3× from max to min. Mean counts span 128.8×.**
The outcome of the multiplication is not in doubt.

### Assigned weight vs actual contribution

Weights sum to 1 and contributions sum to 100%, so as percentages they compare
directly.

![Assigned weight vs actual contribution](output-samples/importance_vs_contribution.png)

| Facility | Assigned weight | Actual contribution | Weight rank | Contribution rank |
|---|---|---|---|---|
| Clinic / hospital | 8.1% | **25.6%** | 7th | **1st** |
| Karaoke | 12.7% | 20.7% | 2nd | 2nd |
| Bus stop | **14.9%** | 13.9% | **1st** | 3rd |
| Parking lot | 4.5% | 11.9% | **11th** | **4th** |
| Internet café | 7.3% | 11.2% | 8th | 5th |
| Lodging | 11.4% | 6.6% | 4th | 6th |
| Small bar | 9.1% | 4.5% | 6th | 7th |
| Nightlife bar | **12.3%** | **3.3%** | **3rd** | **8th** |
| Library | 5.0% | 1.7% | 9th | 9th |
| Subway station | **9.6%** | **0.5%** | **5th** | **10th** |
| Park | 5.0% | 0.1% | 9th | 11th |

The model named bus stops the most important variable, but a quarter of the
actual score came from **clinics, ranked 7th by importance**. Parking lots, dead
last by importance, rose to 4th in contribution, while 3rd-ranked **nightlife
bars** managed 3.3% and 5th-ranked **subway stations 0.5%**.

### One cell — Geumcheon 1269

The cell the report ranked first in Geumcheon-gu.

| Facility | Count | × weight | Contribution | Share |
|---|---|---|---|---|
| **Parking lot** | **105** | 0.0455 (last) | **4.77** | **43%** |
| Clinic / hospital | 26 | 0.0811 | 2.11 | 19% |
| Bus stop | 14 | 0.1493 (1st) | 2.09 | 19% |
| Karaoke | 12 | 0.1266 | 1.52 | 14% |
| Lodging | 5 | 0.1136 | 0.57 | 5% |
| | | **Total** | **11.06** | |

The facility with the lowest weight produced 43% of this cell's score, because
there are 105 of them.

---

## 3. Removing the weights changes almost nothing

The most direct way to measure what the weighting contributed is to take it away.
Simply adding up facility counts serves as the baseline. (This equals uniform
weights times 11, so the ranking is identical to `equal`.)

| Method | Gangbuk-gu | Jungnang-gu | Geumcheon-gu | Matches 2024 |
|---|---|---|---|---|
| `report` (RF importances) | 2759, 2760, 2820 | 3440, 3561, 3443 | 1269, 1331, **1455** | 8/9 |
| `rf` (target redefined) | 2760, 2820, **2826** | 3561, 3440, **3504** | 1269, **1520**, 1331 | 6/9 |
| `entropy` | 2760, 2759, 2820 | 3440, 3561, 3443 | 1269, 1331, 1517 | **9/9** |
| `equal` (uniform) | 2759, 2760, 2820 | 3561, 3440, 3443 | 1269, 1331, 1517 | **9/9** |
| **`naive_sum` (no weights)** | 2759, 2760, 2820 | 3561, 3440, 3443 | 1269, 1331, 1517 | **9/9** |

- Rank correlation between the weighted score and the plain sum: **ρ = 0.9942**
- **8 of 9** final sites identical (against `report`)
- **The unweighted sum reproduces all nine 2024 sites**, and Gangbuk and Jungnang
  in the same order

A carefully derived weighting ends up **further** from the original result than
using no weights at all.

---

## 4. Normalization was the sensitive choice

Holding the weights fixed and varying only normalization:

| Normalization | Gangbuk-gu | Jungnang-gu | Geumcheon-gu |
|---|---|---|---|
| **Raw counts** (used) | 2759, 2760, 2820 | 3440, 3561, 3443 | **1269**, 1331, 1455 |
| min-max | 2760, 2759, **2761** | 3440, 3561, 3443 | **1458, 1331, 1520** |
| z-score | 2760, 2759, **2761** | 3440, 3561, 3443 | **1331, 1458, 1520** |
| log1p | 2760, 2759, **2761** | 3440, 3561, 3443 | **1331, 1458, 1455** |
| √ | 2760, 2759, 2820 | 3440, 3561, 3443 | **1331, 1458, 1455** |

**Geumcheon 1269 vanishes from the top 3 the moment anything is normalized.**
It scored second-highest overall (18.90) and yet appears under none of the four
normalizations. Its advantage came from a single number: 105 parking lots.

- Five weighting methods → **4** distinct top-site sets (mostly overlapping)
- Five normalizations → **5** distinct sets (all different)

This is well documented in the composite-indicator literature. Arguments tend to
focus on weights, while what actually drives the result is normalization and
variable selection.

---

## 5. Which sites can be trusted

Counting how often each cell lands in the top 3 across
5 weightings × 5 normalizations = **10 combinations** gives per-site confidence.
`*` marks the sites the 2024 report finally selected.

| District | Cell | Appearances | Verdict |
|---|---|---|---|
| **Gangbuk-gu** | **2760** * | **10/10** | unconditional |
| | 2759 * | 9/10 | solid |
| | 2820 * | 7/10 | mostly |
| | 2761 | 3/10 | only when normalized |
| | 2826 | 1/10 | — |
| **Jungnang-gu** | **3440** * | **10/10** | unconditional |
| | **3561** * | **10/10** | unconditional |
| | 3443 * | 9/10 | solid |
| | 3504 | 1/10 | — |
| **Geumcheon-gu** | **1331** * | **10/10** | unconditional |
| | 1269 * | **6/10** | **unstable** |
| | 1455 | 4/10 | — |
| | 1458 | 4/10 | — |
| | 1520 | 3/10 | — |
| | 1517 * | **3/10** | **unstable** |

How to read this:

- **Jungnang-gu is the most robust.** 3440 and 3561 at 10/10, 3443 at 9/10. The
  answer holds however the method is perturbed.
- **Gangbuk-gu is also stable.** 2760 without exception; 2759 drops out only
  under `rf`.
- **Geumcheon-gu should not be trusted.** Only 1331 is certain. The cell the
  report ranked first, **1269, appears in 6 of 10**; its second pick, **1517, in
  3**. In Geumcheon the top six cells are effectively indistinguishable, and which
  one wins depends on methodology.

So **the nine sites should not be presented as one block.** They do not carry
equal confidence.

---

## 6. How to read the result

**The modelling contributed little to the outcome.** That has to be conceded.
Training a random forest and then using only its importances in a linear weighted
sum discards the structure the model learned — that a bus stop in a nightlife
district is not the same as one in a residential area. In a linear weighted sum,
a bus stop is worth 0.149 regardless of what surrounds it.

**That does not invalidate the whole conclusion.** There are two readings:

1. The weighting design did not produce the result.
2. **Some sites are entirely insensitive to methodology.** Gangbuk 2760,
   Jungnang 3440 · 3561 and Geumcheon 1331 make the top 3 in all ten
   combinations.

For public siting decisions the second reading matters. It supports saying "here,
whatever you assume" rather than "here, because we chose these weights".

**The honest statement is this** — the conclusion is not the product of
sophisticated modelling but a reflection of the fact that a handful of
overwhelmingly facility-dense points rise to the top under any criterion. For
those few points (Gangbuk 2760 · 2759, Jungnang 3440 · 3561 · 3443, Geumcheon
1331) the evidence is strong; the rest — Geumcheon 1269 and 1517 in particular —
are closer to artefacts of the method.

---

## 7. If it were designed again

| Problem | Alternative |
|---|---|
| Importance used as a coefficient | **Standardize the variables first**, then apply weights — only then do the weights actually operate |
| Interactions discarded | Use the model's **predictions** as the score directly. Costs explainability, and tree-based predictions are piecewise constant, so rankings develop many ties |
| MDI bias | **Permutation importance** — shuffle a column and measure the performance drop on held-out data; less biased |
| Cannot express direction | If signed coefficients are needed, **regularized regression (Lasso/Ridge)** fits the purpose better |
| Weights poorly justified | Formal MCDM methods — **entropy / AHP / TOPSIS** (entropy is already implemented) |
| Normalization unexamined | Treat normalization as something to **validate**, not choose, and report its sensitivity alongside |

---

## Reproducing

```bash
python scripts/analyze_weighting.py          # every figure in this document
python scripts/analyze_weighting.py --lang ko
pytest tests/test_weighting_analysis.py -q   # the claims above, as assertions
```

Outputs:

| File | Contents |
|---|---|
| `outputs/tables/weighting_feature_scale.csv` | Count distribution and weight per facility |
| `outputs/tables/weighting_contribution.csv` | Weight vs actual contribution |
| `outputs/tables/weighting_scheme_comparison.csv` | Top sites per method, baseline included |
| `outputs/tables/weighting_site_stability.csv` | Appearances across all 10 combinations |
| `outputs/tables/weighting_normalization.csv` | Normalization sensitivity |
| `outputs/figures/07_importance_vs_contribution.png` | The figure above |

Related: [methodology.md](methodology.md) · [validation-notes.md](validation-notes.md)
