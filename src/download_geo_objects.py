from pathlib import Path
import osmnx as ox
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/geo"
OUT.mkdir(parents=True, exist_ok=True)

ox.settings.use_cache = True
ox.settings.cache_folder = str(OUT / "osm_cache")
ox.settings.requests_timeout = 180
ox.settings.log_console = True

PLACE = "Berlin, Germany"

print("\n1. Downloading Berlin boundary...")

boundary = ox.geocode_to_gdf(PLACE)
boundary = boundary[["geometry"]]
boundary.to_file(
    OUT / "berlin_boundary.geojson",
    driver="GeoJSON"
)

print("\n2. Downloading subway stations...")

metro = ox.features_from_polygon(
    boundary.geometry.iloc[0],
    tags={"station": "subway"}
)

metro = metro.reset_index()

metro = metro[
    metro.geometry.geom_type == "Point"
].copy()

if metro.empty:
    raise RuntimeError("No subway station points found")

metro = metro[
    [c for c in ["name", "osmid", "id", "geometry"]
     if c in metro.columns]
]

metro.to_file(
    OUT / "metro_stations.geojson",
    driver="GeoJSON"
)

print("Metro station points:", len(metro))

print("\n3. Downloading universities...")

universities = ox.features_from_polygon(
    boundary.geometry.iloc[0],
    tags={"amenity": "university"}
)

universities = universities.reset_index()

universities = universities[
    [c for c in ["name", "osmid", "id", "geometry"]
     if c in universities.columns]
].copy()

if universities.empty:
    raise RuntimeError("No universities found")

universities = universities.to_crs(25833)
universities["geometry"] = (
    universities.geometry.representative_point()
)
universities = universities.to_crs(4326)

universities.to_file(
    OUT / "universities.geojson",
    driver="GeoJSON"
)

print("University objects:", len(universities))

print("\n4. Downloading administrative districts...")

districts = ox.features_from_polygon(
    boundary.geometry.iloc[0],
    tags={"boundary": "administrative"}
)

districts = districts[
    districts["admin_level"].astype(str) == "9"
].copy()

districts = districts[
    districts.geometry.geom_type.isin(
        ["Polygon", "MultiPolygon"]
    )
]

districts = districts.reset_index()

districts = districts[
    [c for c in ["name", "admin_level", "geometry"]
     if c in districts.columns]
]

districts.to_file(
    OUT / "berlin_districts.geojson",
    driver="GeoJSON"
)

print("District objects:", len(districts))

print("\nDOWNLOAD COMPLETED")
