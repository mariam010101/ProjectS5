from pathlib import Path
import osmnx as ox
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "data/geo"

ox.settings.use_cache = True
ox.settings.cache_folder = str(GEO / "osm_cache")
ox.settings.requests_timeout = 180

boundary = gpd.read_file(GEO / "berlin_boundary.geojson")

districts = ox.features_from_polygon(
    boundary.geometry.iloc[0],
    tags={"boundary": "administrative"}
).reset_index()

expected = {
    "Mitte",
    "Friedrichshain-Kreuzberg",
    "Pankow",
    "Charlottenburg-Wilmersdorf",
    "Spandau",
    "Steglitz-Zehlendorf",
    "Tempelhof-Schöneberg",
    "Neukölln",
    "Treptow-Köpenick",
    "Marzahn-Hellersdorf",
    "Lichtenberg",
    "Reinickendorf"
}

districts = districts[
    districts.geometry.geom_type.isin(
        ["Polygon", "MultiPolygon"]
    )
].copy()

districts["district"] = (
    districts["name"]
    .fillna("")
    .str.replace(r"^Bezirk\s+", "", regex=True)
    .str.strip()
)

districts = districts[
    districts["district"].isin(expected)
    & districts["admin_level"].astype(str).eq("9")
].copy()

city = boundary.to_crs(25833).geometry.iloc[0]
districts = districts.to_crs(25833)

districts["inside_ratio"] = (
    districts.geometry.intersection(city).area
    / districts.geometry.area
)

districts = districts[
    districts["inside_ratio"] > 0.95
].copy()

districts = districts.sort_values(
    "inside_ratio", ascending=False
).drop_duplicates("district")

print(districts[
    ["district", "admin_level", "inside_ratio"]
].to_string(index=False))

missing = expected - set(districts["district"])

print("\nDistricts found:", len(districts))
print("Missing districts:", sorted(missing))

if missing:
    raise RuntimeError("District validation failed")

districts = districts.to_crs(4326)

districts[
    ["district", "admin_level", "geometry"]
].to_file(
    GEO / "berlin_districts_validated.geojson",
    driver="GeoJSON"
)

print("\nDISTRICTS VALIDATED")
