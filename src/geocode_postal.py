from pathlib import Path
import json
import pandas as pd
import pgeocode
import folium

ROOT = Path(__file__).resolve().parents[1]

INPUT = ROOT / "data/prepared_v1/listings_prepared.csv"
OUTPUT = ROOT / "data/geo/listings_postal_geocoded.csv"
REPORTS = ROOT / "reports/geo"

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT, dtype={"postal_code": str})

df["postal_code"] = (
    df["postal_code"].str.strip().str.zfill(5)
)

postal_codes = sorted(df["postal_code"].unique())

print("Listings:", len(df))
print("Unique postal codes:", len(postal_codes))

nomi = pgeocode.Nominatim("de")

geo = nomi.query_postal_code(postal_codes)

geo = geo[
    ["postal_code", "latitude", "longitude", "place_name"]
].copy()

geo = geo.drop_duplicates("postal_code")

geo = geo.rename(columns={
    "place_name": "geo_place_name"
})

df = df.merge(
    geo,
    on="postal_code",
    how="left",
    validate="many_to_one"
)

valid = (
    df["latitude"].between(52.30, 52.70)
    & df["longitude"].between(13.05, 13.80)
)

df.loc[~valid, ["latitude", "longitude"]] = float("nan")

df["geo_precision"] = "unresolved"
df.loc[valid, "geo_precision"] = "postal_code"

df["geo_source"] = "unresolved"
df.loc[valid, "geo_source"] = "GeoNames"

df.to_csv(OUTPUT, index=False)

matched = df["latitude"].notna() & df["longitude"].notna()

summary = {
    "total_listings": len(df),
    "unique_postal_codes": len(postal_codes),
    "geocoded_listings": int(matched.sum()),
    "unresolved_listings": int((~matched).sum()),
    "coverage_pct": round(float(matched.mean() * 100), 2),
    "precision": "postal_code"
}

with open(REPORTS / "geocoding_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

df.loc[~matched, ["listing_id", "postal_code", "street"]].to_csv(
    REPORTS / "unresolved_locations.csv",
    index=False
)

m = folium.Map(
    location=[52.5200, 13.4050],
    zoom_start=11,
    tiles="OpenStreetMap"
)

groups = (
    df.loc[matched]
    .groupby(["postal_code", "latitude", "longitude"])
    .size()
    .reset_index(name="listings")
)

for _, row in groups.iterrows():
    folium.CircleMarker(
        location=[row["latitude"], row["longitude"]],
        radius=min(18, 3 + row["listings"] ** 0.5),
        color="#2563eb",
        fill=True,
        fill_opacity=0.65,
        tooltip=(
            f"Postal code: {row['postal_code']} | "
            f"Listings: {row['listings']}"
        )
    ).add_to(m)

m.save(str(REPORTS / "01_postal_locations.html"))

print(json.dumps(summary, indent=2))
print("Saved:", OUTPUT)
print("Map:", REPORTS / "01_postal_locations.html")
