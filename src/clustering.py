"""DBSCAN grouping for candidate features based on spatial proximity."""

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from config import EARTH_RADIUS_KM


def cluster_candidates(
    candidates: pd.DataFrame | gpd.GeoDataFrame,
    eps_km: float = 1.0,
    min_samples: int = 2,
) -> pd.DataFrame | gpd.GeoDataFrame:
    """Add DBSCAN cluster IDs and sizes using candidate coordinates.

    CSV inputs use ``latitude`` and ``longitude``. GeoDataFrame inputs may
    instead use their polygon geometry; a point inside each geometry is used
    for clustering. Cluster IDs describe proximity only, not mining activity.
    """
    if eps_km <= 0:
        raise ValueError("eps_km must be greater than zero.")
    if min_samples < 1:
        raise ValueError("min_samples must be at least one.")

    clustered = candidates.copy().reset_index(drop=True)
    has_coordinates = {"latitude", "longitude"}.issubset(clustered.columns)
    has_geometry = isinstance(clustered, gpd.GeoDataFrame)
    if not has_coordinates and not has_geometry:
        raise ValueError(
            "Candidate clustering needs latitude/longitude columns or geometries."
        )

    coordinates = np.full((len(clustered), 2), np.nan, dtype=float)
    if has_coordinates:
        coordinates[:, 0] = pd.to_numeric(
            clustered["latitude"], errors="coerce"
        ).to_numpy(dtype=float)
        coordinates[:, 1] = pd.to_numeric(
            clustered["longitude"], errors="coerce"
        ).to_numpy(dtype=float)
    if has_geometry:
        if clustered.crs is None:
            raise ValueError("Candidate geometries need a known coordinate system.")
        geographic = (
            clustered.to_crs("EPSG:4326")
            if clustered.crs.to_epsg() != 4326
            else clustered
        )
        for position, geometry in enumerate(geographic.geometry):
            if np.isfinite(coordinates[position]).all() or geometry is None:
                continue
            point = geometry.representative_point()
            coordinates[position] = (point.y, point.x)

    valid = np.isfinite(coordinates).all(axis=1)
    valid &= (coordinates[:, 0] >= -90) & (coordinates[:, 0] <= 90)
    valid &= (coordinates[:, 1] >= -180) & (coordinates[:, 1] <= 180)

    clustered["cluster_id"] = pd.Series(pd.NA, index=clustered.index, dtype="Int64")
    clustered["cluster_size"] = pd.Series(pd.NA, index=clustered.index, dtype="Int64")
    if not valid.any():
        return clustered

    # DBSCAN's haversine metric expects [latitude, longitude] in radians.
    labels = DBSCAN(
        eps=eps_km / EARTH_RADIUS_KM,
        min_samples=min_samples,
        metric="haversine",
    ).fit_predict(np.radians(coordinates[valid]))
    valid_indices = clustered.index[valid]
    clustered.loc[valid_indices, "cluster_id"] = labels

    cluster_sizes = pd.Series(labels).groupby(labels).transform("size").to_numpy()
    # DBSCAN assigns -1 to every noise point; noise points are not one shared cluster.
    cluster_sizes = np.where(labels == -1, 1, cluster_sizes)
    clustered.loc[valid_indices, "cluster_size"] = cluster_sizes
    return clustered
