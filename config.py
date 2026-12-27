"""Shared project paths and settings for RiverWatch Maharashtra."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
LABELS_DIR = DATA_DIR / "labels"

OUTPUTS_DIR = PROJECT_ROOT / "outputs"
MAPS_DIR = OUTPUTS_DIR / "maps"
CHARTS_DIR = OUTPUTS_DIR / "charts"
REPORTS_DIR = OUTPUTS_DIR / "reports"

# This is the study rectangle already used in the Google Earth Engine work.
# Coordinates are in longitude, latitude order (WGS 84).
STUDY_AREA_BOUNDS = {
    "west": 74.45,
    "south": 18.42,
    "east": 74.65,
    "north": 18.52,
}

ANALYSIS_YEARS = (2020, 2022, 2024)
EARTH_RADIUS_KM = 6371.0088

# Expected inputs are exports from the user's existing Earth Engine analysis.
CANDIDATE_LOCATIONS_FILE = RAW_DATA_DIR / "candidate_locations.csv"
CANDIDATE_POLYGONS_FILE = RAW_DATA_DIR / "candidate_polygons.geojson"
YEARLY_RESULTS_FILE = RAW_DATA_DIR / "yearly_satellite_results.csv"
YEARLY_CHANGE_REPORT = REPORTS_DIR / "yearly_change_comparison.csv"
