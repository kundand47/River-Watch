"""Read exported satellite-analysis tables and candidate geometries."""

from pathlib import Path

import geopandas as gpd
import pandas as pd

from config import (
    CANDIDATE_LOCATIONS_FILE,
    CANDIDATE_POLYGONS_FILE,
    YEARLY_RESULTS_FILE,
)


def _read_csv(path: Path, description: str, warnings: list[str]) -> pd.DataFrame:
    """Read a CSV while returning useful messages instead of crashing the app."""
    if not path.is_file():
        warnings.append(
            f"{description} was not found at `{path}`. Export it from Google Earth "
            "Engine and place it at the documented path."
        )
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except (OSError, UnicodeDecodeError, pd.errors.ParserError) as exc:
        warnings.append(f"Could not read {description} at `{path}`: {exc}")
        return pd.DataFrame()


def load_candidate_locations(
    path: Path = CANDIDATE_LOCATIONS_FILE,
) -> tuple[pd.DataFrame, list[str]]:
    """Load candidate attributes and point coordinates from a CSV export.

    Required columns are ``candidate_id``, ``latitude`` and ``longitude``.
    Optional change indicators are used by the assessment module.
    """
    warnings: list[str] = []
    candidates = _read_csv(path, "Candidate locations CSV", warnings)
    if candidates.empty:
        return candidates, warnings

    # Preserve exported headers and add canonical aliases for required fields.
    column_lookup = {
        str(column).strip().casefold(): column for column in candidates.columns
    }
    for required_column in ("candidate_id", "latitude", "longitude"):
        if required_column not in candidates.columns:
            source_column = column_lookup.get(required_column.casefold())
            if source_column is not None:
                candidates[required_column] = candidates[source_column]

    required = {"candidate_id", "latitude", "longitude"}
    missing = sorted(required.difference(candidates.columns))
    if missing:
        warnings.append(
            "Candidate locations CSV is missing required columns: "
            + ", ".join(missing)
            + ". Expected candidate_id, latitude and longitude."
        )
        return pd.DataFrame(), warnings

    candidates = candidates.copy()
    candidates["latitude"] = pd.to_numeric(candidates["latitude"], errors="coerce")
    candidates["longitude"] = pd.to_numeric(candidates["longitude"], errors="coerce")
    valid = (
        candidates["latitude"].between(-90, 90)
        & candidates["longitude"].between(-180, 180)
        & candidates["candidate_id"].notna()
    )
    dropped = int((~valid).sum())
    if dropped:
        warnings.append(
            f"Skipped {dropped} candidate row(s) with missing IDs or invalid coordinates."
        )
    return candidates.loc[valid].reset_index(drop=True), warnings


def load_candidate_polygons(
    path: Path = CANDIDATE_POLYGONS_FILE,
) -> tuple[gpd.GeoDataFrame, list[str]]:
    """Load candidate polygon features from a GeoJSON export."""
    warnings: list[str] = []
    if not path.is_file():
        warnings.append(
            f"Candidate polygons GeoJSON was not found at `{path}`. "
            "Export candidate geometries from Google Earth Engine if available."
        )
        return gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"), warnings

    try:
        polygons = gpd.read_file(path)
    except (OSError, ValueError, ImportError) as exc:
        warnings.append(f"Could not read candidate polygons at `{path}`: {exc}")
        return gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"), warnings

    if polygons.empty:
        warnings.append("The candidate polygons GeoJSON contains no features.")
        return polygons, warnings

    if "candidate_id" not in polygons.columns and "Zone_ID" in polygons.columns:
        # Keep Zone_ID as exported and add the project-standard join key.
        polygons["candidate_id"] = polygons["Zone_ID"]

    if "candidate_id" not in polygons.columns:
        warnings.append(
            "Candidate polygons have no `candidate_id` property. "
            "Their geometries can be mapped, but attributes cannot be joined by ID."
        )
    if polygons.crs is None:
        warnings.append(
            "Candidate polygon CRS is missing; the map will omit these geometries "
            "rather than guessing their coordinates."
        )
        return gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"), warnings
    if polygons.crs.to_epsg() != 4326:
        polygons = polygons.to_crs("EPSG:4326")

    return polygons, warnings


def load_yearly_results(
    path: Path = YEARLY_RESULTS_FILE,
) -> tuple[pd.DataFrame, list[str]]:
    """Load one AOI-wide water and exposed-ground summary per year.

    Required columns are ``year``, ``water_area_ha`` and
    ``bare_ground_area_ha``.
    """
    warnings: list[str] = []
    results = _read_csv(path, "Yearly satellite results CSV", warnings)
    if results.empty:
        return results, warnings

    required = {"year", "water_area_ha", "bare_ground_area_ha"}
    missing = sorted(required.difference(results.columns))
    if missing:
        warnings.append(
            "Yearly results CSV is missing required columns: "
            + ", ".join(missing)
            + ". Expected year, water_area_ha and bare_ground_area_ha."
        )
        return pd.DataFrame(), warnings

    results = results.copy()
    for column in ("year", "water_area_ha", "bare_ground_area_ha"):
        results[column] = pd.to_numeric(results[column], errors="coerce")
    transition_columns = (
        "water_transition_gain_ha",
        "water_transition_loss_ha",
        "bare_ground_transition_gain_ha",
        "bare_ground_transition_loss_ha",
    )
    invalid_transition_rows = pd.Series(False, index=results.index)
    for column in transition_columns:
        if column in results.columns:
            converted = pd.to_numeric(results[column], errors="coerce")
            invalid_transition_rows |= results[column].notna() & converted.isna()
            invalid_transition_rows |= converted < 0
            results[column] = converted.mask(converted < 0)
    if invalid_transition_rows.any():
        warnings.append(
            "Invalid or negative transition-area values were excluded; transition "
            "gains and losses must be non-negative numbers."
        )

    valid = (
        results["year"].notna()
        & results["water_area_ha"].notna()
        & results["bare_ground_area_ha"].notna()
        & (results["water_area_ha"] >= 0)
        & (results["bare_ground_area_ha"] >= 0)
    )
    dropped = int((~valid).sum())
    if dropped:
        warnings.append(f"Skipped {dropped} invalid yearly result row(s).")
    results = results.loc[valid].copy()
    results["year"] = results["year"].astype(int)

    if results["year"].duplicated().any():
        warnings.append(
            "Yearly results must contain only one AOI-wide summary row per year. "
            "Resolve duplicate years in the export before comparing."
        )
        return pd.DataFrame(), warnings

    return results.sort_values("year").reset_index(drop=True), warnings
