from pathlib import Path
import json
import numpy as np
import pandas as pd
import geopandas as gpd
import folium

from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "data/geo"
OUT = ROOT / "data/features"
REPORTS = ROOT / "reports/geo"

OUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    GEO / "listings_postal_geocoded.csv",
    dtype={"postal_code": str}
)

metro = gpd.read_file(
    GEO / "metro_stations.geojson"
).to_crs(25833)

universities = gpd.read_file(
    GEO / "universities.geojson"
).to_crs(25833)

districts = gpd.read_file(
    GEO / "berlin_districts_validated.geojson"
).to_crs(25833)

boundary = gpd.read_file(
    GEO / "berlin_boundary.geojson"
).to_crs(25833)

valid = df[["latitude", "longitude"]].notna().all(axis=1)

points = gpd.GeoDataFrame(
    df.loc[valid].copy(),
    geometry=gpd.points_from_xy(
        df.loc[valid, "longitude"],
        df.loc[valid, "latitude"]
    ),
    crs=4326
).to_crs(25833)

def coordinates(gdf):
    return np.column_stack([
        gdf.geometry.x,
        gdf.geometry.y
    ])

def clean_points(gdf):
    gdf = gdf[
        gdf.geometry.notna()
        & ~gdf.geometry.is_empty
    ].copy()

    gdf = gdf.drop_duplicates("geometry")

    if gdf.empty:
        raise RuntimeError("Empty geographic dataset")

    return gdf

metro = clean_points(metro)
universities = clean_points(universities)

xy = coordinates(points)

metro_dist = cdist(xy, coordinates(metro))
uni_dist = cdist(xy, coordinates(universities))

points["distance_to_metro_km"] = (
    metro_dist.min(axis=1) / 1000
)

points["distance_to_university_km"] = (
    uni_dist.min(axis=1) / 1000
)

points["metro_count_1km"] = (
    metro_dist <= 1000
).sum(axis=1)

points["university_object_count_2km"] = (
    uni_dist <= 2000
).sum(axis=1)

# Alexanderplatz: reference city center
center = gpd.GeoSeries(
    gpd.points_from_xy([13.4132], [52.5219]),
    crs=4326
).to_crs(25833).iloc[0]

points["distance_to_center_km"] = (
    points.geometry.distance(center) / 1000
)

points["inside_berlin"] = (
    points.geometry.intersects(
        boundary.geometry.iloc[0]
    )
)

joined = gpd.sjoin(
    points,
    districts[["district", "geometry"]],
    how="left",
    predicate="within"
)

if joined.index.duplicated().any():
    raise RuntimeError("Overlapping district assignments")

features = [
    "distance_to_metro_km",
    "distance_to_university_km",
    "metro_count_1km",
    "university_object_count_2km",
    "distance_to_center_km",
    "inside_berlin",
    "district"
]

df = df.join(joined[features])

df.to_csv(
    OUT / "listings_geo_features.csv",
    index=False
)

summary = {
    "total_listings": len(df),
    "total_columns": len(df.columns),
    "geocoded_listings": int(valid.sum()),
    "districts_available": len(districts),
    "metro_points": len(metro),
    "university_objects": len(universities),
    "district_assigned": int(
        df["district"].notna().sum()
    ),
    "outside_berlin": int(
        df["inside_berlin"].eq(False).sum()
    ),
    "geo_precision": "postal_code",
    "distance_method": "projected straight-line",
    "center_reference": "Alexanderplatz"
}

with open(REPORTS / "geo_features_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

print("\nDISTRICT DISTRIBUTION:")
print(df["district"].value_counts(dropna=False))

print("\nDISTANCE STATISTICS:")
print(df[[
    "distance_to_metro_km",
    "distance_to_university_km",
    "distance_to_center_km"
]].describe().round(3))

m = folium.Map(
    location=[52.52, 13.405],
    zoom_start=11,
    tiles="OpenStreetMap"
)

folium.GeoJson(
    districts.to_crs(4326),
    name="Administrative districts",
    style_function=lambda x: {
        "color": "#555555",
        "weight": 2,
        "fillOpacity": 0.04
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["district"]
    )
).add_to(m)

for objects, label, color in [
    (metro, "Metro stations", "green"),
    (universities, "University objects", "purple")
]:
    layer = folium.FeatureGroup(name=label)

    for _, row in objects.to_crs(4326).iterrows():
        folium.CircleMarker(
            [row.geometry.y, row.geometry.x],
            radius=4,
            color=color,
            fill=True,
            fill_opacity=0.8,
            tooltip=str(row.get("name", label))
        ).add_to(layer)

    layer.add_to(m)

layer = folium.FeatureGroup(name="Rental listings")

for postal, group in df.loc[valid].groupby("postal_code"):
    folium.CircleMarker(
        [
            group["latitude"].iloc[0],
            group["longitude"].iloc[0]
        ],
        radius=min(18, 3 + len(group)**0.5),
        color="blue",
        fill=True,
        fill_opacity=0.5,
        tooltip=f"{postal}: {len(group)} listings"
    ).add_to(layer)

layer.add_to(m)

folium.Marker(
    [52.5219, 13.4132],
    tooltip="Alexanderplatz - center reference"
).add_to(m)

folium.LayerControl().add_to(m)

m.save(str(REPORTS / "02_geo_features_map.html"))

print("\nGEO FEATURES COMPLETED")
