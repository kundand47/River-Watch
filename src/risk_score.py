"""Transparent rule-based triage for locations needing further review."""

import pandas as pd


def assess_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    """Score observed change indicators and assign an investigation priority.

    Four equally weighted rules each contribute two points: increased exposed
    ground, water loss, repeated changes, and spatial proximity. All four
    indicator groups must be present for a priority to be assigned. The score
    is a review aid, not a probability or a finding of illegal activity.
    """
    assessed = candidates.copy()
    score = pd.Series(0, index=assessed.index, dtype="int64")
    complete = pd.Series(True, index=assessed.index)

    bare_columns = [
        column
        for column in ("bare_ground_change_ha", "bsi_change")
        if column in assessed.columns
    ]
    water_columns = [
        column
        for column in ("water_loss_ha", "water_change_ha")
        if column in assessed.columns
    ]
    repeated_columns = ["repeated_change_count"] if "repeated_change_count" in assessed else []
    proximity_columns = ["cluster_size"] if "cluster_size" in assessed else []

    indicator_groups = (
        (bare_columns, "bare_ground"),
        (water_columns, "water"),
        (repeated_columns, "repeated"),
        (proximity_columns, "proximity"),
    )

    for columns, name in indicator_groups:
        if not columns:
            complete[:] = False
            continue

        values = assessed[columns].apply(pd.to_numeric, errors="coerce")
        known = values.notna().any(axis=1)
        complete &= known
        if name == "bare_ground":
            signal = values.gt(0).any(axis=1)
        elif name == "water":
            signal = pd.Series(False, index=assessed.index)
            if "water_loss_ha" in values:
                signal |= values["water_loss_ha"].gt(0)
            if "water_change_ha" in values:
                signal |= values["water_change_ha"].lt(0)
        elif name == "repeated":
            signal = values["repeated_change_count"].ge(2)
        else:
            signal = values["cluster_size"].ge(2)
        score += (known & signal.fillna(False)).astype("int64") * 2

    assessed["assessment_score"] = score.where(complete, pd.NA).astype("Int64")
    assessed["investigation_priority"] = "Not assessed"
    assessed.loc[complete & score.le(2), "investigation_priority"] = "Low"
    assessed.loc[complete & score.between(3, 5), "investigation_priority"] = "Medium"
    assessed.loc[complete & score.ge(6), "investigation_priority"] = "High"
    return assessed
