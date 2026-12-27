"""Year-to-year comparisons for exported AOI-wide area summaries."""

from pathlib import Path

import pandas as pd

from config import YEARLY_CHANGE_REPORT


def compare_yearly_areas(
    yearly_results: pd.DataFrame,
    output_path: Path | None = YEARLY_CHANGE_REPORT,
) -> pd.DataFrame:
    """Calculate annual net area changes and save the comparison CSV.

    The net gain/loss columns are changes in reported total area relative to
    the previous year. Optional transition columns are carried through from
    explicit exports; annual summaries alone cannot measure those transitions.
    """
    required = {"year", "water_area_ha", "bare_ground_area_ha"}
    missing = sorted(required.difference(yearly_results.columns))
    if missing:
        raise ValueError(
            "Yearly results are missing these columns: " + ", ".join(missing)
        )
    if yearly_results["year"].duplicated().any():
        raise ValueError("Yearly results must contain one row per year.")

    ordered_results = yearly_results.sort_values("year").reset_index(drop=True)
    comparison = ordered_results[
        ["year", "water_area_ha", "bare_ground_area_ha"]
    ].copy()
    transition_columns = (
        "water_transition_gain_ha",
        "water_transition_loss_ha",
        "bare_ground_transition_gain_ha",
        "bare_ground_transition_loss_ha",
    )
    for column in transition_columns:
        if column in ordered_results.columns:
            comparison[column] = pd.to_numeric(
                ordered_results[column], errors="coerce"
            ).to_numpy()
        else:
            comparison[column] = pd.NA

    for metric, area_column in (
        ("water", "water_area_ha"),
        ("bare_ground", "bare_ground_area_ha"),
    ):
        net_change = comparison[area_column].diff()
        comparison[f"{metric}_net_change_ha"] = net_change
        comparison[f"{metric}_net_gain_ha"] = net_change.clip(lower=0)
        comparison[f"{metric}_net_loss_ha"] = -net_change.clip(upper=0)
        previous_area = comparison[area_column].shift(1)
        comparison[f"{metric}_change_percent"] = (
            net_change / previous_area.where(previous_area != 0) * 100
        )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        comparison.to_csv(output_path, index=False)

    return comparison
