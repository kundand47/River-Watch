"""Streamlit dashboard for RiverWatch Maharashtra."""

import html
import json

import folium
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from folium.features import GeoJsonTooltip
from streamlit_folium import st_folium

from config import (
    CANDIDATE_LOCATIONS_FILE,
    CANDIDATE_POLYGONS_FILE,
    STUDY_AREA_BOUNDS,
    YEARLY_RESULTS_FILE,
)
from src.change_detection import compare_yearly_areas
from src.clustering import cluster_candidates
from src.data_loader import (
    load_candidate_locations,
    load_candidate_polygons,
    load_yearly_results,
)
from src.risk_score import assess_candidates


st.set_page_config(
    page_title="RiverWatch Maharashtra",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="auto",
)


PRIORITY_COLORS = {
    "High": "#ff7187",
    "Medium": "#ffb86b",
    "Low": "#b9ed72",
    "Not assessed": "#47d5e8",
}


def _add_styles() -> None:
    """Apply the dashboard's dark, responsive visual theme."""
    st.markdown(
        """
        <style>
        :root {
            --rw-bg: #08111f;
            --rw-panel: #101c2e;
            --rw-panel-2: #142238;
            --rw-border: #26374f;
            --rw-text: #edf4ff;
            --rw-muted: #a7b5c9;
            --rw-cyan: #47d5e8;
            --rw-lime: #b9ed72;
            --rw-violet: #b49aff;
            --rw-coral: #ff7187;
        }
        .stApp {
            background:
                radial-gradient(ellipse at 10% 0%, rgba(39, 103, 135, .16), transparent 36%),
                radial-gradient(ellipse at 95% 20%, rgba(95, 68, 147, .12), transparent 30%),
                var(--rw-bg);
            color: var(--rw-text);
        }
        [data-testid="stAppViewContainer"] > .main .block-container {
            max-width: 1480px;
            padding-top: 2.1rem;
            padding-bottom: 3rem;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0c1728 0%, #0a1321 100%);
            border-right: 1px solid rgba(143, 166, 199, .14);
        }
        [data-testid="stSidebar"] > div:first-child { padding-top: 1.2rem; }
        h1, h2, h3, h4 { color: var(--rw-text); letter-spacing: -.025em; }
        p, li, label, [data-testid="stCaptionContainer"] {
            color: var(--rw-muted);
        }
        [data-testid="stMetric"] {
            background: transparent;
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border: 1px solid var(--rw-border);
            border-radius: 14px;
            overflow: hidden;
        }
        [data-testid="stSelectbox"] > div > div {
            background: #101c2e;
            border-color: var(--rw-border);
        }
        .stButton > button, .stDownloadButton > button {
            border: 1px solid rgba(71, 213, 232, .4);
            border-radius: 10px;
            background: linear-gradient(135deg, rgba(71, 213, 232, .15), rgba(180, 154, 255, .12));
            color: var(--rw-text);
            transition: border-color .18s ease, transform .18s ease, background .18s ease;
        }
        .stButton > button:hover, .stDownloadButton > button:hover {
            border-color: var(--rw-cyan);
            background: linear-gradient(135deg, rgba(71, 213, 232, .24), rgba(180, 154, 255, .2));
            transform: translateY(-1px);
        }
        .rw-brand {
            display: flex; align-items: center; gap: 12px;
            padding: 10px 8px 22px;
        }
        .rw-brand-mark {
            width: 44px; height: 44px; border-radius: 14px;
            display: grid; place-items: center; font-size: 22px;
            color: #07131e;
            background: linear-gradient(135deg, var(--rw-cyan), var(--rw-lime));
            box-shadow: 0 8px 24px rgba(71, 213, 232, .18);
        }
        .rw-brand-name { color: var(--rw-text); font-weight: 750; font-size: 15px; }
        .rw-brand-sub { color: var(--rw-muted); font-size: 11px; margin-top: 2px; }
        .rw-hero {
            position: relative; overflow: hidden;
            padding: clamp(24px, 4vw, 44px);
            margin-bottom: 22px;
            border: 1px solid rgba(117, 155, 199, .24);
            border-radius: 24px;
            background:
                radial-gradient(circle at 85% 25%, rgba(71, 213, 232, .19), transparent 29%),
                radial-gradient(circle at 72% 100%, rgba(180, 154, 255, .17), transparent 35%),
                linear-gradient(120deg, #122139 0%, #101a2d 58%, #172139 100%);
            box-shadow: 0 18px 55px rgba(0, 0, 0, .2);
        }
        .rw-eyebrow {
            color: var(--rw-cyan); font-size: 11px; font-weight: 750;
            letter-spacing: .16em; text-transform: uppercase; margin-bottom: 10px;
        }
        .rw-hero h1 { font-size: clamp(30px, 4vw, 46px); margin: 0 0 12px; }
        .rw-hero p { max-width: 780px; color: #c0cddd; font-size: 15px; line-height: 1.65; margin: 0; }
        .rw-chip {
            display: inline-flex; align-items: center; gap: 7px;
            margin-top: 20px; padding: 7px 11px; border-radius: 999px;
            border: 1px solid rgba(185, 237, 114, .28);
            background: rgba(185, 237, 114, .08);
            color: #d3f1a9; font-size: 12px;
        }
        .rw-section-intro { color: var(--rw-muted); margin-top: -8px; margin-bottom: 18px; }
        .rw-kpi {
            height: 100%; min-height: 130px; padding: 18px 20px;
            border: 1px solid rgba(139, 164, 199, .2);
            border-radius: 17px;
            background: linear-gradient(145deg, rgba(20, 34, 56, .98), rgba(14, 26, 43, .98));
            box-shadow: 0 12px 28px rgba(0, 0, 0, .16);
        }
        .rw-kpi-label {
            color: #aab9ce; font-size: 11px; font-weight: 750;
            letter-spacing: .1em; text-transform: uppercase;
        }
        .rw-kpi-value {
            color: var(--rw-accent, var(--rw-cyan)); font-size: clamp(23px, 2.5vw, 31px);
            font-weight: 760; line-height: 1.18; margin: 12px 0 7px;
            overflow-wrap: anywhere;
        }
        .rw-kpi-note { color: #91a1b7; font-size: 12px; line-height: 1.4; }
        .rw-panel {
            padding: 18px 20px; border: 1px solid var(--rw-border);
            border-radius: 17px; background: rgba(16, 28, 46, .86);
            box-shadow: 0 10px 28px rgba(0, 0, 0, .12);
        }
        .rw-panel-title { color: var(--rw-text); font-weight: 700; font-size: 16px; margin-bottom: 6px; }
        .rw-panel-copy { color: var(--rw-muted); font-size: 13px; line-height: 1.55; }
        .rw-status {
            border-left: 3px solid var(--rw-cyan);
            padding: 14px 17px; border-radius: 0 12px 12px 0;
            background: rgba(71, 213, 232, .07);
        }
        .rw-status strong { color: var(--rw-cyan); font-size: 15px; }
        .rw-status p { margin: 5px 0 0; line-height: 1.55; }
        .rw-delta {
            display: inline-block; border-radius: 999px; padding: 5px 9px;
            font-size: 12px; font-weight: 700;
            background: rgba(185, 237, 114, .11); color: var(--rw-lime);
        }
        .rw-delta.negative { background: rgba(255, 113, 135, .11); color: var(--rw-coral); }
        .rw-delta.neutral { background: rgba(167, 181, 201, .11); color: #c1cede; }
        .rw-legend { display: flex; flex-wrap: wrap; gap: 12px; margin: 6px 0 12px; }
        .rw-legend-item { display: inline-flex; gap: 7px; align-items: center; color: #b7c4d6; font-size: 12px; }
        .rw-legend-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
        .rw-footer { border-top: 1px solid rgba(143, 166, 199, .15); padding-top: 18px; margin-top: 32px; color: #8596ad; font-size: 12px; }
        @media (max-width: 720px) {
            [data-testid="stAppViewContainer"] > .main .block-container { padding: 1.1rem .9rem 2rem; }
            .rw-hero { border-radius: 17px; }
            .rw-kpi { min-height: 112px; padding: 15px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _hero(title: str, description: str, eyebrow: str = "RiverWatch Maharashtra") -> None:
    st.markdown(
        f"""
        <section class="rw-hero">
            <div class="rw-eyebrow">{html.escape(eyebrow)}</div>
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(description)}</p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _kpi_card(label: str, value: str, note: str, accent: str) -> None:
    st.markdown(
        f"""
        <div class="rw-kpi" style="--rw-accent:{accent}">
            <div class="rw-kpi-label">{html.escape(label)}</div>
            <div class="rw-kpi-value">{html.escape(value)}</div>
            <div class="rw-kpi-note">{html.escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _combine_candidates(
    locations: pd.DataFrame, polygons: gpd.GeoDataFrame
) -> pd.DataFrame | gpd.GeoDataFrame:
    """Join source CSV attributes to polygons without dropping either source's fields."""
    if locations.empty:
        return polygons.copy()
    if polygons.empty or "candidate_id" not in polygons.columns:
        return locations.copy()

    polygon_attributes = pd.DataFrame(polygons.drop(columns="geometry", errors="ignore"))
    overlapping = {
        column
        for column in polygon_attributes.columns
        if column != "candidate_id" and column in locations.columns
    }
    polygon_attributes = polygon_attributes.rename(
        columns={column: f"{column}_polygon" for column in overlapping}
    )

    left = locations.copy()
    right = polygon_attributes.copy()
    left["_candidate_join_key"] = left["candidate_id"].astype("string").str.strip()
    right["_candidate_join_key"] = right["candidate_id"].astype("string").str.strip()
    combined = left.merge(
        right.drop(columns="candidate_id"),
        on="_candidate_join_key",
        how="left",
        validate="one_to_one",
        suffixes=("", "_polygon"),
    )
    return combined.drop(columns="_candidate_join_key")


def _display_value(row: pd.Series, column: str) -> str:
    value = row.get(column)
    if pd.isna(value):
        return "Not available"
    return str(value)


def _priority_color(priority: str) -> str:
    return PRIORITY_COLORS.get(priority, PRIORITY_COLORS["Not assessed"])


def _map_candidate_data(
    polygons: gpd.GeoDataFrame, candidates: pd.DataFrame
) -> gpd.GeoDataFrame:
    """Add a small set of joined display properties while retaining source fields."""
    mapped = polygons.copy()
    if mapped.empty or candidates.empty or "candidate_id" not in mapped.columns:
        return mapped

    candidate_rows = candidates.copy()
    candidate_rows["_candidate_join_key"] = (
        candidate_rows["candidate_id"].astype("string").str.strip()
    )
    candidate_rows = candidate_rows.drop_duplicates("_candidate_join_key").set_index(
        "_candidate_join_key"
    )
    polygon_keys = mapped["candidate_id"].astype("string").str.strip()

    source_fields = (
        ("Area_ha", "candidate_area_ha"),
        ("latitude", "candidate_latitude"),
        ("longitude", "candidate_longitude"),
        ("BSI_2020", "BSI_2020"),
        ("BSI_2022", "BSI_2022"),
        ("BSI_2024", "BSI_2024"),
        ("Change_2020_2022", "bsi_change_2020_2022"),
        ("Change_2022_2024", "bsi_change_2022_2024"),
        ("Change_2020_2024", "bsi_change_2020_2024"),
        ("Cluster", "source_cluster_csv"),
        ("Cluster_polygon", "source_cluster_geojson"),
    )
    for source, target in source_fields:
        if source in candidate_rows.columns:
            mapped[target] = polygon_keys.map(candidate_rows[source])

    selection_column = next(
        (
            column
            for column in ("Priority_polygon", "Priority")
            if column in candidate_rows.columns
        ),
        None,
    )
    if selection_column:
        mapped["source_selection_label"] = polygon_keys.map(
            candidate_rows[selection_column]
        )

    for source, target in (
        ("Bare_2020_pct", "bare_2020_pct"),
        ("Bare_2024_pct", "bare_2024_pct"),
        ("Change_2020_2024_polygon", "bare_cover_change_pp"),
    ):
        if source in candidate_rows.columns:
            mapped[target] = polygon_keys.map(candidate_rows[source])

    if "cluster_id" in candidate_rows.columns:
        cluster_ids = candidate_rows["cluster_id"]
        mapped["dbscan_cluster"] = polygon_keys.map(cluster_ids).map(
            lambda value: (
                "Noise"
                if pd.notna(value) and int(value) == -1
                else f"Cluster {int(value)}"
                if pd.notna(value)
                else "Not available"
            )
        )
    if "cluster_size" in candidate_rows.columns:
        mapped["dbscan_cluster_size"] = polygon_keys.map(candidate_rows["cluster_size"])
    if "investigation_priority" in candidate_rows.columns:
        mapped["investigation_status"] = polygon_keys.map(
            candidate_rows["investigation_priority"]
        )
    return mapped


def _build_map(
    candidates: pd.DataFrame,
    polygons: gpd.GeoDataFrame,
    focus: str,
) -> folium.Map:
    bounds = STUDY_AREA_BOUNDS
    center = [
        (bounds["south"] + bounds["north"]) / 2,
        (bounds["west"] + bounds["east"]) / 2,
    ]
    river_map = folium.Map(
        location=center,
        zoom_start=10,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    folium.Rectangle(
        bounds=[
            [bounds["south"], bounds["west"]],
            [bounds["north"], bounds["east"]],
        ],
        color="#47d5e8",
        weight=2,
        fill=False,
        tooltip="Bhima River study-area boundary",
    ).add_to(river_map)

    map_polygons = _map_candidate_data(polygons, candidates)
    if not map_polygons.empty:
        map_data = json.loads(map_polygons.to_json())
        tooltip_fields = [
            ("candidate_id", "Candidate ID"),
            ("candidate_area_ha", "Candidate area (CSV, ha)"),
            ("candidate_latitude", "Latitude (CSV)"),
            ("candidate_longitude", "Longitude (CSV)"),
            ("BSI_2020", "BSI 2020"),
            ("BSI_2022", "BSI 2022"),
            ("BSI_2024", "BSI 2024"),
            ("bsi_change_2020_2022", "BSI change 2020-2022"),
            ("bsi_change_2022_2024", "BSI change 2022-2024"),
            ("bsi_change_2020_2024", "BSI change 2020-2024"),
            ("Bare_2020_pct", "Bare cover 2020 (%)"),
            ("Bare_2024_pct", "Bare cover 2024 (%)"),
            ("bare_cover_change_pp", "Bare-cover change (percentage points)"),
            ("source_cluster_csv", "Exported cluster (CSV)"),
            ("source_cluster_geojson", "Exported cluster (GeoJSON)"),
            ("source_selection_label", "Exported selection label (not a risk score)"),
            ("dbscan_cluster", "Recomputed DBSCAN group"),
            ("dbscan_cluster_size", "Recomputed group size"),
            ("investigation_status", "Investigation status"),
        ]
        fields = [field for field, _ in tooltip_fields if field in map_polygons.columns]
        aliases = [
            label for field, label in tooltip_fields if field in map_polygons.columns
        ]

        def style_feature(feature: dict) -> dict:
            priority = feature.get("properties", {}).get(
                "investigation_status", "Not assessed"
            )
            color = _priority_color(str(priority))
            return {
                "color": color,
                "weight": 2.5,
                "fillColor": color,
                "fillOpacity": 0.28,
            }

        folium.GeoJson(
            map_data,
            name="Candidate polygons",
            style_function=style_feature,
            highlight_function=lambda _: {
                "weight": 4,
                "fillOpacity": 0.48,
            },
            tooltip=GeoJsonTooltip(
                fields=fields,
                aliases=aliases,
                labels=True,
                sticky=False,
                style=(
                    "background-color: #101c2e; color: #edf4ff; "
                    "font-family: sans-serif; font-size: 12px; padding: 10px;"
                ),
            )
            if fields
            else None,
        ).add_to(river_map)

    elif not candidates.empty and {"latitude", "longitude"}.issubset(candidates.columns):
        for _, row in candidates.iterrows():
            priority = str(row.get("investigation_priority", "Not assessed"))
            popup_text = (
                f"Candidate {html.escape(str(row.get('candidate_id', '')))}"
                f"<br>Investigation status: {html.escape(priority)}"
                f"<br>BSI 2020: {html.escape(_display_value(row, 'BSI_2020'))}"
                f"<br>BSI 2022: {html.escape(_display_value(row, 'BSI_2022'))}"
                f"<br>BSI 2024: {html.escape(_display_value(row, 'BSI_2024'))}"
            )
            folium.CircleMarker(
                location=[row["latitude"], row["longitude"]],
                radius=6,
                color=_priority_color(priority),
                fill=True,
                fill_opacity=0.85,
                tooltip=folium.Tooltip(popup_text),
            ).add_to(river_map)

    if focus == "All candidates" and not map_polygons.empty:
        west, south, east, north = map_polygons.total_bounds
        river_map.fit_bounds([[south, west], [north, east]])
    elif focus not in ("Study area", "All candidates"):
        focused = map_polygons.loc[
            map_polygons["candidate_id"].astype("string").str.strip() == focus
        ] if "candidate_id" in map_polygons.columns else map_polygons.iloc[0:0]
        if not focused.empty:
            west, south, east, north = focused.total_bounds
            river_map.fit_bounds([[south, west], [north, east]])
        elif not candidates.empty and "candidate_id" in candidates.columns:
            selected = candidates.loc[
                candidates["candidate_id"].astype("string").str.strip() == focus
            ]
            if not selected.empty and {"latitude", "longitude"}.issubset(selected.columns):
                row = selected.iloc[0]
                river_map.location = [row["latitude"], row["longitude"]]
                river_map.zoom_start = 16
    else:
        river_map.fit_bounds(
            [
                [bounds["south"], bounds["west"]],
                [bounds["north"], bounds["east"]],
            ]
        )

    folium.LayerControl(collapsed=True).add_to(river_map)
    return river_map


def _area_chart(
    yearly: pd.DataFrame, value_column: str, title: str, color: str
) -> None:
    """Draw one area metric per chart so distinct units never share an axis."""
    values = yearly[value_column].astype(float)
    years = yearly["year"].astype(int)
    fig, axis = plt.subplots(figsize=(7.2, 4.2), facecolor="#101c2e")
    axis.set_facecolor("#101c2e")
    axis.plot(
        years,
        values,
        color=color,
        marker="o",
        markersize=8,
        linewidth=2.8,
        markeredgecolor="#edf4ff",
        markeredgewidth=1.5,
    )
    axis.fill_between(years, values, color=color, alpha=0.13)
    upper = max(float(values.max()) * 1.18, 1.0)
    axis.set_ylim(0, upper)
    axis.set_xticks(years)
    axis.set_title(title, color="#edf4ff", fontsize=14, fontweight="bold", loc="left", pad=16)
    axis.set_ylabel("Area (hectares)", color="#a7b5c9", labelpad=10)
    axis.tick_params(colors="#b7c4d6")
    axis.grid(axis="y", color="#2b3b53", linewidth=0.8, alpha=0.8)
    axis.grid(axis="x", visible=False)
    for spine in axis.spines.values():
        spine.set_color("#2b3b53")
    for year, value in zip(years, values):
        axis.annotate(
            f"{value:,.2f}",
            (year, value),
            xytext=(0, 11),
            textcoords="offset points",
            ha="center",
            color="#edf4ff",
            fontsize=9,
            fontweight="bold",
        )
    fig.tight_layout()
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def _candidate_table(candidates: pd.DataFrame) -> pd.DataFrame:
    """Build a readable view; the source measurements remain unchanged."""
    display = pd.DataFrame(index=candidates.index)

    def add(label: str, source: str) -> None:
        if source in candidates.columns:
            display[label] = candidates[source]

    add("Candidate ID", "candidate_id")
    add("Area (ha)", "Area_ha")
    add("Latitude", "latitude")
    add("Longitude", "longitude")
    add("BSI 2020", "BSI_2020")
    add("BSI 2022", "BSI_2022")
    add("BSI 2024", "BSI_2024")
    add("BSI change 2020-2022", "Change_2020_2022")
    add("BSI change 2022-2024", "Change_2022_2024")
    add("BSI change 2020-2024", "Change_2020_2024")
    add("Bare cover 2020 (%)", "Bare_2020_pct")
    add("Bare cover 2024 (%)", "Bare_2024_pct")
    add("Bare-cover change (pp)", "Change_2020_2024_polygon")
    add("Exported cluster (CSV)", "Cluster")
    add("Exported cluster (GeoJSON)", "Cluster_polygon")
    add("DBSCAN group", "cluster_id")
    add("DBSCAN group size", "cluster_size")
    selection_column = next(
        (
            column
            for column in ("Priority_polygon", "Priority")
            if column in candidates.columns
        ),
        None,
    )
    if selection_column:
        display["Exported selection label (not a risk score)"] = candidates[
            selection_column
        ]
    add("Investigation status", "investigation_priority")
    return display


def _priority_legend() -> None:
    items = "".join(
        (
            '<span class="rw-legend-item">'
            f'<span class="rw-legend-dot" style="background:{color}"></span>'
            f"{html.escape(label)}</span>"
        )
        for label, color in PRIORITY_COLORS.items()
    )
    st.markdown(f'<div class="rw-legend">{items}</div>', unsafe_allow_html=True)


def _download_csv(label: str, data: pd.DataFrame, filename: str, key: str) -> None:
    st.download_button(
        label,
        data=data.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
        width="stretch",
    )


_add_styles()

locations, location_warnings = load_candidate_locations()
polygons, polygon_warnings = load_candidate_polygons()
yearly_results, yearly_warnings = load_yearly_results()
input_warnings = location_warnings + polygon_warnings + yearly_warnings

candidate_data = _combine_candidates(locations, polygons)

with st.sidebar:
    st.markdown(
        """
        <div class="rw-brand">
            <div class="rw-brand-mark">≈</div>
            <div>
                <div class="rw-brand-name">RiverWatch</div>
                <div class="rw-brand-sub">MAHARASHTRA · BHIMA RIVER</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(
        "Satellite-based change monitoring near Daund, Pune. "
        "Use findings to guide review, not to draw legal conclusions."
    )
    page = st.radio(
        "Navigate",
        (
            "Overview",
            "Study Area Map",
            "Satellite Analysis",
            "Candidate Locations",
            "Reports",
        ),
        label_visibility="collapsed",
        key="riverwatch_navigation",
    )
    st.divider()
    st.markdown("**Spatial grouping**")
    eps_km = st.slider(
        "DBSCAN neighbourhood (km)",
        min_value=0.1,
        max_value=10.0,
        value=1.0,
        step=0.1,
        help="Groups nearby candidates; this is proximity, not evidence of activity.",
    )
    min_samples = st.slider(
        "Minimum group size",
        min_value=1,
        max_value=10,
        value=2,
        help="Number of nearby candidates needed to form a DBSCAN group.",
    )
    st.caption("The clustering settings change only the recomputed spatial groups.")

if not candidate_data.empty:
    try:
        candidate_data = cluster_candidates(
            candidate_data,
            eps_km=eps_km,
            min_samples=min_samples,
        )
    except ValueError as exc:
        st.error(f"Candidate clustering could not be calculated: {exc}")
    candidate_data = assess_candidates(candidate_data)

if not yearly_results.empty:
    try:
        comparison = compare_yearly_areas(yearly_results)
    except (OSError, ValueError) as exc:
        comparison = pd.DataFrame()
        st.error(f"Yearly area comparison could not be created: {exc}")
else:
    comparison = pd.DataFrame()

candidate_count = len(candidate_data)
if "cluster_id" in candidate_data.columns:
    numeric_cluster_ids = pd.to_numeric(candidate_data["cluster_id"], errors="coerce")
    cluster_count = int(numeric_cluster_ids[numeric_cluster_ids >= 0].nunique())
else:
    cluster_count = 0

if page == "Overview":
    _hero(
        "See river change with context.",
        (
            "Track annual water extent and exposed-ground signals around the Bhima "
            "River near Daund. Review mapped candidate patches alongside their "
            "measurements and spatial context."
        ),
    )
    if input_warnings:
        for message in input_warnings:
            st.warning(message)

    latest = yearly_results.iloc[-1] if not yearly_results.empty else None
    kpi_columns = st.columns(4)
    with kpi_columns[0]:
        _kpi_card(
            "Candidate locations",
            f"{candidate_count:,}",
            "Exported locations available for review",
            "#47d5e8",
        )
    with kpi_columns[1]:
        _kpi_card(
            "Recomputed DBSCAN groups",
            f"{cluster_count:,}",
            f"At {eps_km:g} km neighbourhood · proximity only",
            "#b49aff",
        )
    with kpi_columns[2]:
        _kpi_card(
            "Latest water area",
            f"{latest['water_area_ha']:,.2f} ha" if latest is not None else "No data",
            f"Year {int(latest['year'])}" if latest is not None else "Yearly export not loaded",
            "#47d5e8",
        )
    with kpi_columns[3]:
        _kpi_card(
            "Latest exposed-ground area",
            f"{latest['bare_ground_area_ha']:,.2f} ha" if latest is not None else "No data",
            f"Year {int(latest['year'])}" if latest is not None else "Yearly export not loaded",
            "#b9ed72",
        )

    st.markdown("")
    overview_columns = st.columns([1.25, 0.75], gap="large")
    with overview_columns[0]:
        st.subheader("A focused view of the Bhima")
        st.markdown(
            """
            <div class="rw-panel">
                <div class="rw-panel-title">Study area</div>
                <div class="rw-panel-copy">
                    Near Daund, Pune district, Maharashtra · WGS 84 coordinates<br>
                    Longitude 74.45–74.65° E · Latitude 18.42–18.52° N
                </div>
                <br>
                <div class="rw-panel-title">What this dashboard monitors</div>
                <div class="rw-panel-copy">
                    Annual water-area summaries, exposed bare-ground signals, and
                    candidate patches carried over from your Google Earth Engine
                    analysis. BSI indicates exposed bare surfaces; it cannot identify
                    sand by itself.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with overview_columns[1]:
        st.markdown(
            """
            <div class="rw-status">
                <strong>Investigation status: Not assessed</strong>
                <p>
                    Candidate-level water-change and repeated-change indicators are
                    not available in the current exports. No risk rating is assigned.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(
            "Satellite change can reflect floods, drought, erosion, seasonal water "
            "variation, or sediment deposition. Results are potential locations for "
            "further investigation—not proof of illegal mining."
        )

    st.subheader("Explore the dashboard")
    nav_columns = st.columns(4)
    for column, section, copy in zip(
        nav_columns,
        ("Study Area Map", "Satellite Analysis", "Candidate Locations", "Reports"),
        (
            "Explore polygons and candidate details.",
            "Compare water and exposed-ground area.",
            "Search, sort, and inspect exported candidates.",
            "Download analysis tables as CSV.",
        ),
    ):
        with column:
            st.markdown(
                f"""
                <div class="rw-panel">
                    <div class="rw-panel-title">{html.escape(section)}</div>
                    <div class="rw-panel-copy">{html.escape(copy)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

elif page == "Study Area Map":
    _hero(
        "Study Area Map",
        "Explore the study boundary and exported candidate polygons. Select a location to zoom in and inspect its measurements.",
        "Bhima River · Daund, Pune",
    )
    if input_warnings:
        for message in input_warnings:
            st.warning(message)
    _priority_legend()
    st.caption(
        "Basemap: OpenStreetMap (context only). This view does not display satellite "
        "raster imagery. Polygon colours reflect investigation status; all current "
        "candidates remain Not assessed."
    )

    map_choices = ["Study area", "All candidates"]
    if "candidate_id" in candidate_data.columns:
        map_choices.extend(
            sorted(
                candidate_data["candidate_id"].dropna().astype(str).unique().tolist()
            )
        )
    focus = st.selectbox(
        "Zoom map to",
        map_choices,
        help="Choose a candidate ID to fit the map to its polygon.",
    )
    candidate_map = _build_map(candidate_data, polygons, focus)
    st_folium(
        candidate_map,
        height=660,
        width="stretch",
        key="riverwatch_candidate_map",
    )
    st.caption(
        "Hover over a polygon for its candidate ID, BSI values, temporal changes, "
        "source cluster labels, and recomputed DBSCAN group."
    )

elif page == "Satellite Analysis":
    _hero(
        "Satellite Analysis",
        "Compare exported annual water and exposed bare-ground area. Each metric has its own chart and hectare scale.",
        "Annual summaries · 2020 / 2022 / 2024",
    )
    if input_warnings:
        for message in input_warnings:
            st.warning(message)
    if yearly_results.empty:
        st.info(
            "Yearly satellite results are not available. Add "
            "`yearly_satellite_results.csv` with year, water_area_ha, and "
            "bare_ground_area_ha columns to view the comparisons."
        )
    else:
        chart_columns = st.columns(2, gap="large")
        with chart_columns[0]:
            _area_chart(
                yearly_results,
                "water_area_ha",
                "Water area",
                "#47d5e8",
            )
        with chart_columns[1]:
            _area_chart(
                yearly_results,
                "bare_ground_area_ha",
                "Exposed bare-ground area",
                "#b9ed72",
            )
        st.markdown(
            """
            <div class="rw-panel">
                <div class="rw-panel-title">How to read these charts</div>
                <div class="rw-panel-copy">
                    Values are the exported area totals in hectares. Both charts
                    start at zero and use separate axes, so the much larger
                    exposed-ground values do not flatten the water-area comparison.
                    Year-to-year differences are changes in annual totals; they are
                    not pixel-by-pixel gain/loss maps.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.subheader("Year-to-year totals and net changes")
        if not comparison.empty:
            change_columns = [
                column
                for column in (
                    "year",
                    "water_area_ha",
                    "water_net_change_ha",
                    "water_change_percent",
                    "bare_ground_area_ha",
                    "bare_ground_net_change_ha",
                    "bare_ground_change_percent",
                )
                if column in comparison.columns
            ]
            change_view = comparison[change_columns].rename(
                columns={
                    "year": "Year",
                    "water_area_ha": "Water area (ha)",
                    "water_net_change_ha": "Water net change (ha)",
                    "water_change_percent": "Water change (%)",
                    "bare_ground_area_ha": "Exposed ground area (ha)",
                    "bare_ground_net_change_ha": "Exposed ground net change (ha)",
                    "bare_ground_change_percent": "Exposed ground change (%)",
                }
            )
            st.dataframe(
                change_view,
                hide_index=True,
                width="stretch",
            )
        st.caption(
            "The first year has no prior year in this export, so its net change is blank."
        )

elif page == "Candidate Locations":
    _hero(
        "Candidate Locations",
        "Search and sort the exported candidate table, then select an ID to review its measurements and spatial grouping.",
        "Candidate review · not a risk ranking",
    )
    if input_warnings:
        for message in input_warnings:
            st.warning(message)
    if candidate_data.empty:
        st.info(
            "No candidate records are available. Add the candidate CSV and, when "
            "available, its matching polygon GeoJSON under `data/raw/`."
        )
    else:
        status_counts = candidate_data["investigation_priority"].value_counts()
        not_assessed_count = int(status_counts.get("Not assessed", 0))
        st.markdown(
            f"""
            <div class="rw-status">
                <strong>Investigation status: Not assessed</strong>
                <p>
                    {not_assessed_count} candidate(s) are not assigned a Low, Medium,
                    or High rating because required per-candidate water-change and
                    repeated-change indicators are absent.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(
            "“Top 15” is the exported selection label, not a risk score. BSI changes "
            "describe the exposed-surface signal and do not confirm sand or mining."
        )
        st.subheader("Candidate records")
        st.caption(
            "Use the table toolbar to search and sort. Values are shown from the "
            "exports; source cluster labels and recomputed DBSCAN groups are separate."
        )
        candidate_view = _candidate_table(candidate_data)
        st.dataframe(
            candidate_view,
            hide_index=True,
            width="stretch",
            height=420,
        )

        candidate_ids = candidate_data["candidate_id"].dropna().tolist()
        selected_id = st.selectbox(
            "Select a candidate for details",
            candidate_ids,
            format_func=lambda value: f"Candidate {value}",
        )
        selected_rows = candidate_data.loc[
            candidate_data["candidate_id"].astype(str) == str(selected_id)
        ]
        if not selected_rows.empty:
            row = selected_rows.iloc[0]
            st.subheader(f"Candidate {selected_id}")
            detail_columns = st.columns(4)
            with detail_columns[0]:
                _kpi_card(
                    "Candidate area",
                    f"{_display_value(row, 'Area_ha')} ha",
                    "Area from candidate CSV export",
                    "#47d5e8",
                )
            with detail_columns[1]:
                _kpi_card(
                    "Coordinates",
                    f"{_display_value(row, 'latitude')}, {_display_value(row, 'longitude')}",
                    "Latitude, longitude (WGS 84)",
                    "#b49aff",
                )
            with detail_columns[2]:
                _kpi_card(
                    "Recomputed DBSCAN group",
                    (
                        "Noise"
                        if pd.notna(row.get("cluster_id"))
                        and int(row["cluster_id"]) == -1
                        else (
                            f"Group {int(row['cluster_id'])}"
                            if pd.notna(row.get("cluster_id"))
                            else "Not available"
                        )
                    ),
                    f"Group size: {_display_value(row, 'cluster_size')}",
                    "#ffb86b",
                )
            with detail_columns[3]:
                _kpi_card(
                    "Investigation status",
                    str(row.get("investigation_priority", "Not assessed")),
                    "No risk score is assigned",
                    "#47d5e8",
                )

            st.markdown("**Exposed-ground signal (BSI index)**")
            bsi_columns = st.columns(3)
            for column, year in zip(bsi_columns, (2020, 2022, 2024)):
                with column:
                    _kpi_card(
                        f"BSI {year}",
                        _display_value(row, f"BSI_{year}"),
                        "Source CSV value",
                        "#b9ed72",
                    )
            delta = row.get("Change_2020_2024")
            if pd.notna(delta):
                delta_value = float(delta)
                delta_class = (
                    "positive"
                    if delta_value > 0
                    else "negative"
                    if delta_value < 0
                    else "neutral"
                )
                delta_label = (
                    "increased" if delta_value > 0 else "decreased" if delta_value < 0 else "unchanged"
                )
                st.markdown(
                    f'<span class="rw-delta {delta_class}">BSI change 2020-2024: '
                    f'{delta_value:+.4f} · {delta_label}</span>',
                    unsafe_allow_html=True,
                )
            change_fields = (
                ("BSI change 2020-2022", "Change_2020_2022"),
                ("BSI change 2022-2024", "Change_2022_2024"),
                ("BSI change 2020-2024", "Change_2020_2024"),
                ("Bare cover 2020 (%)", "Bare_2020_pct"),
                ("Bare cover 2024 (%)", "Bare_2024_pct"),
                ("Bare-cover change (percentage points)", "Change_2020_2024_polygon"),
                ("Exported cluster (CSV)", "Cluster"),
                ("Exported cluster (GeoJSON)", "Cluster_polygon"),
            )
            selection_source = next(
                (
                    column
                    for column in ("Priority_polygon", "Priority")
                    if column in candidate_data.columns
                ),
                None,
            )
            if selection_source:
                change_fields += (
                    (
                        "Exported selection label (not a risk score)",
                        selection_source,
                    ),
                )
            detail_rows = [
                {"Measurement or label": label, "Exported value": _display_value(row, source)}
                for label, source in change_fields
                if source in candidate_data.columns
            ]
            if detail_rows:
                with st.expander("Temporal changes and source properties", expanded=True):
                    st.dataframe(
                        pd.DataFrame(detail_rows),
                        hide_index=True,
                        use_container_width=True,
                    )

elif page == "Reports":
    _hero(
        "Reports & Downloads",
        "Download reproducible CSV tables built from the data currently loaded in the dashboard.",
        "Export center",
    )
    if input_warnings:
        for message in input_warnings:
            st.warning(message)
    st.markdown(
        """
        <div class="rw-panel">
            <div class="rw-panel-title">Source data stays unchanged</div>
            <div class="rw-panel-copy">
                Downloads retain exported measurements and labels. Candidate
                assessments add the current DBSCAN grouping and the status
                “Not assessed” where required indicators are unavailable.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("")
    report_columns = st.columns(3, gap="medium")
    with report_columns[0]:
        st.markdown("**Yearly area comparison**")
        if not comparison.empty:
            _download_csv(
                "Download yearly comparison",
                comparison,
                "yearly_change_comparison.csv",
                "download_yearly_comparison",
            )
        else:
            st.info("Available after valid yearly results are loaded.")
    with report_columns[1]:
        st.markdown("**Candidate assessment**")
        if not candidate_data.empty:
            report = candidate_data.drop(columns="geometry", errors="ignore")
            _download_csv(
                "Download candidate assessment",
                report,
                "candidate_assessment.csv",
                "download_candidate_assessment",
            )
        else:
            st.info("Available after candidate records are loaded.")
    with report_columns[2]:
        st.markdown("**Candidate cluster membership**")
        if not candidate_data.empty:
            cluster_columns = [
                column
                for column in (
                    "candidate_id",
                    "cluster_id",
                    "cluster_size",
                    "investigation_priority",
                )
                if column in candidate_data.columns
            ]
            _download_csv(
                "Download cluster table",
                candidate_data[cluster_columns],
                "candidate_clusters.csv",
                "download_candidate_clusters",
            )
        else:
            st.info("Available after candidate records are loaded.")

    with st.expander("Input files used by this dashboard"):
        st.code(
            "\n".join(
                (
                    str(YEARLY_RESULTS_FILE),
                    str(CANDIDATE_LOCATIONS_FILE),
                    str(CANDIDATE_POLYGONS_FILE),
                )
            )
        )

st.markdown(
    """
    <div class="rw-footer">
        RiverWatch Maharashtra · Bhima River near Daund, Pune ·
        Satellite-derived change is a screening signal, not confirmation of illegal activity.
    </div>
    """,
    unsafe_allow_html=True,
)
