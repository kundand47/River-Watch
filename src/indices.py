"""Sentinel-2 spectral indices used by the existing imagery workflow."""

import numpy as np


def _safe_normalized_difference(
    numerator: np.ndarray, denominator: np.ndarray
) -> np.ndarray:
    """Divide arrays while marking zero-denominator pixels as missing."""
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    return np.divide(
        numerator,
        denominator,
        out=np.full_like(numerator, np.nan, dtype=float),
        where=denominator != 0,
    )


def calculate_ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """Calculate NDWI = (Green - NIR) / (Green + NIR).

    For Sentinel-2, Green is band B3 and near-infrared is B8. Higher
    NDWI values are commonly used to identify open water; cloud/shadow
    masking and a chosen threshold are still needed.
    """
    green = np.asarray(green, dtype=float)
    nir = np.asarray(nir, dtype=float)
    return _safe_normalized_difference(green - nir, green + nir)


def calculate_bsi(
    blue: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
    swir1: np.ndarray,
) -> np.ndarray:
    """Calculate BSI = ((SWIR1 + Red) - (NIR + Blue)) /
    ((SWIR1 + Red) + (NIR + Blue)).

    For Sentinel-2 these are bands B2, B4, B8 and B11 respectively.
    BSI highlights exposed bare surfaces; it does not identify sand
    specifically and can also respond to soil, rock and built surfaces.
    """
    blue = np.asarray(blue, dtype=float)
    red = np.asarray(red, dtype=float)
    nir = np.asarray(nir, dtype=float)
    swir1 = np.asarray(swir1, dtype=float)
    bright_bare_surface = swir1 + red
    vegetation_water_signal = nir + blue
    return _safe_normalized_difference(
        bright_bare_surface - vegetation_water_signal,
        bright_bare_surface + vegetation_water_signal,
    )
