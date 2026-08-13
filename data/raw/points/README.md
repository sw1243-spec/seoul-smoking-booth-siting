# Facility point layers (optional)

*[한국어](README.ko.md)*

The pipeline runs fine with this folder empty. Adding files switches on the
**no-smoking buffers → smokable area** step automatically.

## File names

Use the facility name as the file name, exactly as it appears under `buffers_m`
in `config.yaml`.

```
data/raw/points/
├─ 어린이집.csv      # 60 m buffer  (daycare)
├─ 유치원.csv        # 60 m buffer  (kindergarten)
├─ 초중고.csv        # 60 m buffer  (K-12 school)
├─ 도서관.csv        # 10 m buffer  (library)
├─ 병의원.csv        # 10 m buffer  (clinic / hospital)
├─ 버스정류장.csv    # 10 m buffer  (bus stop)
└─ 지하철역.csv      # 10 m buffer  (subway station)
```

A partial set is fine — only what is present gets buffered.

## Format

**CSV** — any longitude/latitude columns (WGS84). Any of these names are
recognized:

- Longitude: `lon`, `lng`, `longitude`, `경도`, `x`, `X`
- Latitude: `lat`, `latitude`, `위도`, `y`, `Y`

```csv
name,lon,lat
수유초등학교,127.0231,37.6402
번동초등학교,127.0295,37.6338
```

**GeoJSON** — `<facility>.geojson` also works. Whatever CRS the file declares is
read and reprojected to the internal working CRS (EPSG:5181).

## What switching it on changes

1. `outputs/geo/no_smoking_buffers.geojson` — the union of all no-smoking buffers
2. Two extra columns in `data/processed/grid_scores.csv`
   - `smokable_ratio` — fraction of the cell's area where smoking is allowed (0–1)
   - `score_adjusted` — `score × smokable_ratio`, which filters out cells that
     score well but have nowhere left to actually put a booth

## Basis for the buffer radii

| Facility | Radius | Basis |
|---|---|---|
| Daycare, kindergarten, K-12 | 60 m | Educational Environment Protection Act art. 8 — 50 m absolute protection zone, plus 10 m to allow for point representation |
| Library, clinic/hospital | 10 m | Whole property is a no-smoking zone, but only points are available, so 10 m approximates it |
| Bus stop, subway station | 10 m | Seoul ordinance — 10 m radius around entrances |

> In 2024 the buffering had to happen in EPSG:4326 (degrees), so 10 m was entered
> as 0.000101° and 60 m as 0.000609° at latitude 37. This repository buffers
> directly in EPSG:5181 (metres), so there is no conversion error.
