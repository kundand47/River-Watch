# RiverWatch Maharashtra

RiverWatch Maharashtra is a small, beginner-friendly project for reviewing
satellite-derived changes in the **Bhima River near Daund, Pune district,
Maharashtra, India**. It is designed to use exports from an existing Google
Earth Engine (GEE) analysis rather than fabricate or silently substitute
satellite measurements.

> **Important:** Satellite change detection cannot prove illegal sand mining.
> Floods, droughts, erosion, seasonal water changes, and sediment deposition
> can produce similar signals. Maps and rule-based priorities identify only
> potential locations for further investigation.

## Problem statement

River channels and exposed surfaces change over time. Comparing water extent
and exposed bare-ground signals can help researchers find places to examine
more closely, but those signals need local context and verification.

## Objectives

- Compare exported water and exposed bare-ground area summaries for 2020, 2022,
  and 2024 (or other years present in a valid export).
- Provide reusable Sentinel-2 NDWI and BSI calculations.
- Group supplied candidate features by spatial proximity using DBSCAN.
- Apply an explainable, rule-based review priority to candidate records.
- Show the supplied study rectangle, available candidate geometries, charts,
  tables, and downloadable CSV reports in Streamlit.

## Existing analysis and imported data

The project uses the existing study rectangle:

```python
ee.Geometry.Rectangle([74.45, 18.42, 74.65, 18.52])
```

The upstream analysis used Sentinel-2 Surface Reflectance Harmonized
(`COPERNICUS/S2_SR_HARMONIZED`) and JRC Global Surface Water
(`JRC/GSW1_4/GlobalSurfaceWater`), with SCL cloud masking, NDWI, BSI, and
candidate change analysis. This repository does not rerun that analysis or
include made-up satellite values or candidate features. Preliminary figures
from the original analysis are not hardcoded; the dashboard uses measurements
imported from your exports. Put updated exports from your own GEE work in
`data/raw/`; the dashboard will use those files.

### Required exports

1. **`data/raw/yearly_satellite_results.csv`** — one row per year, with:

   | Column | Meaning |
   | --- | --- |
   | `year` | Analysis year, such as 2020, 2022, or 2024 |
   | `water_area_ha` | Water area in hectares for the study area |
   | `bare_ground_area_ha` | BSI-derived exposed bare-ground area in hectares |
   | `water_transition_gain_ha` | Optional GEE transition area gained since the prior observation |
   | `water_transition_loss_ha` | Optional GEE transition area lost since the prior observation |
   | `bare_ground_transition_gain_ha` | Optional GEE exposed-ground transition area gained |
   | `bare_ground_transition_loss_ha` | Optional GEE exposed-ground transition area lost |

   Areas should use the same AOI, classification method, and units across
   years. Optional transition values should represent a pixel-level comparison
   with the prior observation, not a difference between total annual areas. Do
   not describe BSI-derived bare surfaces as confirmed river sand.

2. **`data/raw/candidate_locations.csv`** — one row per candidate, with:

   | Column | Required | Meaning |
   | --- | --- | --- |
   | `candidate_id` | Yes | Stable ID that matches the polygon export, if available |
   | `latitude` | Yes | Candidate coordinate in WGS 84 decimal degrees |
   | `longitude` | Yes | Candidate coordinate in WGS 84 decimal degrees |
   | `bare_ground_change_ha` | For priority scoring | Change in exposed-ground area |
   | `bsi_change` | Alternative | Change in BSI signal (unitless) |
   | `water_loss_ha` | For priority scoring | Positive water-area loss in hectares |
   | `water_change_ha` | Alternative | Signed water-area change; a negative value means loss |
   | `repeated_change_count` | For priority scoring | Count of observations/periods with repeated change |

   Required CSV headers are matched without regard to capitalization, so
   `Latitude` and `Longitude` are accepted as well as `latitude` and
   `longitude`. The original headers are retained in the candidate details.
   The two bare-ground fields are alternatives, as are the two water fields.
   Keep units, sign conventions, and date windows consistent with your export.
   Include the four scoring indicator groups (bare-ground change, water change,
   repeated change, and cluster size) to obtain a priority. `cluster_size` is
   calculated from the candidate coordinates and DBSCAN settings in the app.

3. **`data/raw/candidate_polygons.geojson`** — optional polygon features for
   map display. Include a `candidate_id` property to join their attributes to
   the candidate CSV. The existing `Zone_ID` property is also accepted as the
   candidate ID, while retaining the original property. GeoJSON coordinates
   should be WGS 84. The file can be omitted if you only have candidate point
   coordinates.

   Exported fields such as `Priority: Top 15` remain source metadata; they are
   not interpreted as the dashboard's Low, Medium, or High investigation
   priorities. The dashboard calculates its own DBSCAN `cluster_id` and keeps
   any exported `Cluster` field as a separate source property.

Export from GEE using the export workflow already used in your notebook or
Colab. Check that the yearly table has exactly one AOI-wide summary row per
year, that candidate IDs match between files, and that polygons use the same
study area. The app reports missing files and required columns instead of
generating replacements.

## Technologies

- Python, NumPy, Pandas
- Matplotlib and Seaborn
- GeoPandas and Shapely
- scikit-learn DBSCAN
- Google Earth Engine Python API (for optional upstream GEE work)
- Streamlit, Folium, and Streamlit-Folium

## Project structure

```text
River-Watch/
├── data/
│   ├── raw/                 # User-provided Earth Engine exports (not tracked)
│   ├── processed/           # Local derived data (not tracked)
│   └── labels/              # Optional validation labels (not tracked)
├── notebooks/
│   └── exploration.ipynb    # Inspect available exports and optional GEE setup
├── src/
│   ├── data_loader.py       # Validated CSV and GeoJSON loading
│   ├── indices.py           # Sentinel-2 NDWI and BSI formulas
│   ├── change_detection.py  # Year-over-year area comparisons
│   ├── clustering.py        # DBSCAN spatial proximity groups
│   └── risk_score.py        # Explainable investigation-priority rules
├── outputs/
│   ├── maps/
│   ├── charts/
│   └── reports/             # Local comparison CSV output (not tracked)
├── app.py                   # Streamlit dashboard
├── config.py                # Paths, AOI, years, and shared settings
├── requirements.txt
└── README.md
```

## How the analysis works

1. **Load exports:** The data loader checks expected files and columns, skips
   invalid rows with a visible warning, and never creates sample observations.
2. **Calculate indices (when working with imagery):** NDWI is
   `(B3 - B8) / (B3 + B8)` and BSI is
   `((B11 + B4) - (B8 + B2)) / ((B11 + B4) + (B8 + B2))`.
   Sentinel-2 bands are B2 (blue), B3 (green), B4 (red), B8 (NIR), and B11
   (SWIR1). Cloud/shadow masking, thresholds, and consistent compositing remain
   important parts of the upstream GEE processing.
3. **Compare areas:** Annual totals are sorted and compared to the previous
   available year. The CSV records net total-area change, net gain/loss, and
   percentage change. Optional GEE transition columns are carried into the
   report as measured transition gain/loss. Annual totals alone cannot reveal
   pixel-by-pixel transitions; the transition columns remain blank unless they
   are present in the export.
4. **Group candidates:** DBSCAN uses a configurable distance in kilometres
   (default 1 km) and a configurable minimum group size. A cluster means
   proximity only, not confirmed mining activity.
5. **Assign review priority:** Four indicators contribute two points each:
   positive exposed-ground change, water loss, repeated changes (count at
   least two), and proximity to another candidate (cluster size at least two).
   Scores of 0–2 are Low, 3–5 Medium, and 6–8 High. If a required indicator
   group is missing for a row, it is marked **Not assessed**. These scores are
   not probabilities and do not establish illegal activity.

## Installation

Use an existing virtual environment if you already have one; there is no need
to delete or recreate it. From the project root:

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Run the dashboard

From the project root, after copying your exports into `data/raw/`:

```bash
streamlit run app.py
```

Without exports, the dashboard still displays the supplied AOI rectangle and
explains which files are missing. Charts, candidate features, assessment
priorities, and their downloads appear as their input data becomes available.

The dashboard navigation includes an overview, study-area map, satellite
analysis, candidate details, and CSV reports. The map uses OpenStreetMap for
geographic context; it does not display satellite raster imagery. Water and
exposed-ground area are shown in separate charts with their own hectare scales.
DBSCAN settings can be adjusted in the sidebar, and recomputed groups indicate
spatial proximity only. Candidate investigation status remains **Not assessed**
when required per-candidate indicators are unavailable.

The optional notebook can be opened from the project root with:

```bash
jupyter notebook notebooks/exploration.ipynb
```

## Limitations

- Results inherit the accuracy, cloud masking, thresholds, compositing periods,
  and geometries of the upstream GEE exports.
- BSI responds to exposed bare surfaces; it cannot distinguish sand from soil,
  rock, or other bright surfaces on its own.
- Water/bare-ground area summaries can change due to natural river dynamics.
- Net changes in total area are not the same as mapped pixel-level gains and
  losses.
- DBSCAN clusters depend on the selected distance and minimum-points settings.
- Rule-based priorities are simple triage aids. They are not calibrated
  probabilities and are not evidence of a crime.
- Field observations, permits, hydrology, seasonal context, and expert review
  are needed before drawing conclusions.

## Future improvements

- Import actual pixel-level transition summaries and retain their provenance.
- Record acquisition dates, cloud coverage, thresholds, and processing versions.
- Add validation against field observations and expert-reviewed labels.
- Support multiple compositing windows and additional environmental context.
- Export maps and a concise, reproducible assessment report.
