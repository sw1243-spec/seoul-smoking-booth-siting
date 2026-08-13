# Data

*[한국어](README.ko.md)*

## Included in the repository (`data/raw/`)

The processed data actually used in the 2024 analysis. These are the result of
downloading the source datasets and running preprocessing and aggregation, so
they are committed as-is.

| File | Contents | Rows |
|---|---|---|
| `district_complaints_and_smoking_rate.xlsx` | Smoking-related complaint ratio and smoking rate by district | 25 |
| `grid_counts_gangbuk.xlsx` | Facility counts per 500 m cell, Gangbuk-gu | 127 |
| `grid_counts_jungnang.xlsx` | Facility counts per 500 m cell, Jungnang-gu | 95 |
| `grid_counts_geumcheon.xlsx` | Facility counts per 500 m cell, Geumcheon-gu | 76 |

### Grid file schema

| Column | Description |
|---|---|
| `id` | Cell number. `col_index × 61 + row_index + 1` |
| `left`, `top`, `right`, `bottom` | Cell bounds (**EPSG:5181**, metres) |
| `row_index`, `col_index` | Row/column in the Seoul-wide grid (top-left is 0,0) |
| `어린이집` … `병의원` | Facility counts inside the cell (14 types) |

The 14 facility types are 11 demand variables (`버스정류장 지하철역 주차장 공원
도서관 pc방 노래방 단란주점 유흥주점 숙박업 병의원`) plus 3 youth facilities
(`어린이집 유치원 초중고`). Youth facilities are excluded from scoring and used
only for the no-smoking buffers.

> Column names are kept in Korean because they are the original source columns.
> `src/smoking_booth/labels.py` maps them to English for display.

> `grid_counts_geumcheon.xlsx` has one extra `fid` column added by QGIS. It is
> dropped automatically on load.

## Source datasets

| Source | Dataset |
|---|---|
| Saeol civil complaint portals (per district office) | Complaint counts for the keywords 흡연 / 금연 / 담배 |
| Statistics Korea | Smoking rate by Seoul district |
| Public Data Portal | MOLIT — nationwide bus stop locations |
| Public Data Portal | MOLIT — administrative boundaries (si/gun/gu) |
| Public Data Portal | Seoul Metro — station addresses and phone numbers |
| Seoul Open Data Plaza | Daycare centres (standard dataset) |
| Seoul Open Data Plaza | Kindergartens |
| Seoul Open Data Plaza | School basic information |
| Seoul Open Data Plaza | Library hours and closing days |
| Seoul Open Data Plaza | Major parks |
| Seoul Open Data Plaza | Hospital locations |
| Seoul Open Data Plaza | Public parking lots |
| Seoul Open Data Plaza | Internet café business licences |
| Seoul Open Data Plaza | Karaoke business licences |
| Seoul Open Data Plaza | Small bar business licences |
| Seoul Open Data Plaza | Nightlife bar business licences |
| Seoul Open Data Plaza | Lodging business licences |

Each dataset is subject to its provider's terms of use.

## Preprocessing summary

- **Complaints**: counts returned by searching each district's Saeol portal for
  흡연, 금연 and 담배, divided by that district's total complaint count.
- **Geocoding**: the subway station, kindergarten, school, public parking and
  internet café datasets had no coordinates, so they were geocoded with
  *Geocode by Awesome Table* in Google Sheets.
- **Parks**: "Seoullo 7017" was removed — it is an overpass converted into a
  walkway, not a park in the usual sense, and unsuitable for a booth.
- **Nightlife facilities** (internet café, karaoke, small bar, nightlife bar,
  lodging): kept only rows where the business status is 영업중 (operating) and the
  lot address contains Gangbuk-gu, Jungnang-gu or Geumcheon-gu.

## Not included (`data/raw/points/`)

The per-facility **point coordinate layers** no longer exist. The 2024 work
aggregated them in QGIS and exported only the per-cell counts to spreadsheets.

The only step that needs points is **no-smoking buffers → smokable area**, and
the pipeline skips it when this folder is empty. See
[`raw/points/README.md`](raw/points/README.md) for how to repopulate it.
