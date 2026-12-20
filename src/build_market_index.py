from pathlib import Path
import json
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns
import folium

from rdflib import Graph, Namespace, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD

ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "reports/market"
FIGURES = ROOT / "reports/figures/market"
FEATURES = ROOT / "data/features"

REPORTS.mkdir(parents=True, exist_ok=True)
FIGURES.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

# =====================================
# 1. LOAD DATA
# =====================================

df = pd.read_csv(
    FEATURES / "listings_valuated.csv",
    dtype={"postal_code": str}
)

assert df["listing_id"].is_unique
assert df["area_m2_checked"].gt(0).all()

df["market_price_per_m2"] = (
    df["rent_eur"] / df["area_m2_checked"]
)

city_median = float(
    df["market_price_per_m2"].median()
)

print("Listings:", len(df))
print("Berlin median EUR/m2:", round(city_median, 2))

# =====================================
# 2. MARKET VALUE TIERS
# =====================================

def market_tier(index):
    if index < 75:
        return "Budget"
    if index < 90:
        return "Affordable"
    if index <= 110:
        return "Standard"
    if index <= 125:
        return "Premium"
    return "Luxury price tier"

# =====================================
# 3. AGGREGATED MARKET STATISTICS
# =====================================

def build_index(group_column, min_count):

    result = df.groupby(group_column).agg(
        listing_count=("listing_id", "count"),
        mean_rent_eur=("rent_eur", "mean"),
        median_rent_eur=("rent_eur", "median"),
        rent_std_eur=("rent_eur", "std"),
        rent_q25_eur=(
            "rent_eur",
            lambda x: x.quantile(0.25)
        ),
        rent_q75_eur=(
            "rent_eur",
            lambda x: x.quantile(0.75)
        ),
        mean_price_per_m2=(
            "market_price_per_m2", "mean"
        ),
        median_price_per_m2=(
            "market_price_per_m2", "median"
        ),
        price_per_m2_std=(
            "market_price_per_m2", "std"
        ),
        median_fair_price_per_m2=(
            "fair_price_per_m2", "median"
        ),
        median_area_m2=(
            "area_m2_checked", "median"
        ),
        overpriced_share=(
            "price_status",
            lambda x: x.eq("Overpriced").mean() * 100
        ),
        underpriced_share=(
            "price_status",
            lambda x: x.eq("Underpriced").mean() * 100
        )
    ).reset_index()

    result["neighborhood_price_index"] = (
        result["median_price_per_m2"]
        / city_median * 100
    )

    result["model_based_price_index"] = (
        result["median_fair_price_per_m2"]
        / df["fair_price_per_m2"].median()
        * 100
    )

    result["market_value_tier"] = (
        result["neighborhood_price_index"]
        .map(market_tier)
    )

    result["sufficient_sample"] = (
        result["listing_count"] >= min_count
    )

    result.loc[
        ~result["sufficient_sample"],
        "market_value_tier"
    ] = "Insufficient data"

    return result.sort_values(
        "neighborhood_price_index",
        ascending=False
    )

districts = build_index("district", 30)
postal = build_index("postal_code", 10)

districts.to_csv(
    REPORTS / "district_price_index.csv",
    index=False
)

postal.to_csv(
    REPORTS / "postal_price_index.csv",
    index=False
)

# =====================================
# 4. ONTOLOGY ENRICHMENT
# =====================================

EX = Namespace("https://example.org/berlin-rental#")

g = Graph()

g.parse(
    str(ROOT / "ontology/berlin_rental_knowledge.ttl"),
    format="turtle"
)

g.add((EX.MarketValueTier, RDF.type, OWL.Class))

g.add((
    EX.hasMarketValueTier,
    RDF.type,
    OWL.ObjectProperty
))

g.add((
    EX.hasMarketValueTier,
    RDFS.range,
    EX.MarketValueTier
))

properties = {
    "neighborhoodPriceIndex": XSD.double,
    "medianRentPerM2": XSD.double,
    "rentStandardDeviation": XSD.double,
    "marketListingCount": XSD.integer
}

for prop, datatype in properties.items():
    g.add((EX[prop], RDF.type, OWL.DatatypeProperty))
    g.add((EX[prop], RDFS.range, datatype))

for table, column, prefix in [
    (districts, "district", "District"),
    (postal, "postal_code", "Postal")
]:

    for _, row in table.iterrows():

        identifier = str(row[column]).replace(" ", "_")
        location = EX[f"{prefix}_{identifier}"]

        tier = EX[
            "Tier_" +
            row["market_value_tier"].replace(" ", "_")
        ]

        g.add((tier, RDF.type, EX.MarketValueTier))

        g.add((
            location,
            EX.hasMarketValueTier,
            tier
        ))

        values = {
            "neighborhoodPriceIndex":
                row["neighborhood_price_index"],
            "medianRentPerM2":
                row["median_price_per_m2"],
            "rentStandardDeviation":
                row["rent_std_eur"],
            "marketListingCount":
                row["listing_count"]
        }

        for prop, value in values.items():
            if pd.notna(value):
                datatype = properties[prop]
                number = (
                    int(value)
                    if datatype == XSD.integer
                    else float(value)
                )

                g.add((
                    location,
                    EX[prop],
                    Literal(number, datatype=datatype)
                ))

g.serialize(
    destination=str(
        ROOT / "ontology/berlin_market_knowledge.ttl"
    ),
    format="turtle"
)

g.serialize(
    destination=str(
        ROOT / "ontology/berlin_market_knowledge.owl"
    ),
    format="xml"
)

# =====================================
# 5. VISUAL EVIDENCE
# =====================================

def save(name):
    plt.tight_layout()
    plt.savefig(
        FIGURES / name,
        dpi=180,
        bbox_inches="tight"
    )
    plt.close()

# 1. Median price per m2

plt.figure(figsize=(11, 7))

sns.barplot(
    data=districts,
    x="median_price_per_m2",
    y="district"
)

plt.axvline(
    city_median,
    color="red",
    linestyle="--",
    label="Berlin median"
)

plt.legend()
plt.xlabel("Median advertised rent (EUR/m2)")
plt.title("Rental Prices by Berlin District")

save("01_district_price_per_m2.png")

# 2. Neighborhood price index

plt.figure(figsize=(11, 7))

sns.barplot(
    data=districts,
    x="neighborhood_price_index",
    y="district"
)

plt.axvline(100, color="red", linestyle="--")
plt.xlabel("Neighborhood Price Index")
plt.title("Berlin Neighborhood Price Index")

save("02_neighborhood_price_index.png")

# 3. Rent variability

plt.figure(figsize=(11, 7))

sns.barplot(
    data=districts.sort_values(
        "rent_std_eur",
        ascending=False
    ),
    x="rent_std_eur",
    y="district"
)

plt.xlabel("Standard Deviation (EUR)")
plt.title("Rental Price Variability by District")

save("03_district_standard_deviation.png")

# 4. Advertised vs estimated price per m2

plot_data = districts.melt(
    id_vars="district",
    value_vars=[
        "median_price_per_m2",
        "median_fair_price_per_m2"
    ],
    var_name="price_type",
    value_name="eur_per_m2"
)

plt.figure(figsize=(12, 8))

sns.barplot(
    data=plot_data,
    x="eur_per_m2",
    y="district",
    hue="price_type"
)

plt.xlabel("EUR/m2")
plt.title("Advertised vs Model-Estimated Rent")

save("04_actual_vs_fair_by_district.png")

# 5. Price distributions

plt.figure(figsize=(12, 8))

sns.boxplot(
    data=df,
    x="market_price_per_m2",
    y="district",
    order=districts["district"]
)

plt.xlabel("Advertised Rent (EUR/m2)")
plt.title("Price Distribution by District")

save("05_district_price_boxplots.png")

# 6. Postal code ranking

top = postal.loc[
    postal["sufficient_sample"]
].head(20)

if not top.empty:

    plt.figure(figsize=(10, 8))

    sns.barplot(
        data=top,
        x="neighborhood_price_index",
        y="postal_code"
    )

    plt.axvline(100, color="red", linestyle="--")
    plt.title("Top 20 Eligible Postal Areas by Price Index")

    save("06_top_postal_price_indexes.png")

# 7. Market value tiers

plt.figure(figsize=(10, 5))

districts["market_value_tier"].value_counts().plot(
    kind="bar"
)

plt.ylabel("Number of Districts")
plt.title("District Market Value Tiers")
plt.xticks(rotation=20)

save("07_market_value_tiers.png")

# 8. Accessibility and rent

plt.figure(figsize=(10, 6))

sns.boxplot(
    data=df,
    x="metro_accessibility",
    y="market_price_per_m2",
    order=["High", "Medium", "Low"]
)

plt.ylabel("Advertised Rent (EUR/m2)")
plt.title("Metro Accessibility and Rental Prices")

save("08_metro_accessibility_prices.png")

# 9. Centrality and rent

plt.figure(figsize=(10, 6))

sns.boxplot(
    data=df,
    x="centrality",
    y="market_price_per_m2",
    order=["Central", "Intermediate", "Peripheral"]
)

plt.ylabel("Advertised Rent (EUR/m2)")
plt.title("Centrality and Rental Prices")

save("09_centrality_prices.png")

# 10. University proximity and rent

plt.figure(figsize=(10, 6))

sns.boxplot(
    data=df,
    x="university_proximity",
    y="market_price_per_m2",
    order=["Near", "Medium", "Far"]
)

plt.ylabel("Advertised Rent (EUR/m2)")
plt.title("University Proximity and Rental Prices")

save("10_university_proximity_prices.png")

# =====================================
# 6. INTERACTIVE MARKET MAP
# =====================================

geo = gpd.read_file(
    ROOT / "data/geo/berlin_districts_validated.geojson"
).to_crs(4326)

geo = geo.merge(
    districts,
    on="district",
    how="left",
    validate="one_to_one"
)

colors = {
    "Budget": "#4575b4",
    "Affordable": "#91bfdb",
    "Standard": "#fee090",
    "Premium": "#fc8d59",
    "Luxury price tier": "#d73027",
    "Insufficient data": "#999999"
}

m = folium.Map(
    location=[52.52, 13.405],
    zoom_start=11,
    tiles="OpenStreetMap"
)

map_fields = [
    "district",
    "listing_count",
    "median_rent_eur",
    "median_price_per_m2",
    "rent_std_eur",
    "neighborhood_price_index",
    "market_value_tier"
]

geo[geo.select_dtypes(include="number").columns] = (
    geo.select_dtypes(include="number").round(2)
)

folium.GeoJson(
    geo.to_json(),
    name="District Price Index",
    style_function=lambda feature: {
        "fillColor": colors.get(
            feature["properties"]["market_value_tier"],
            "#999999"
        ),
        "color": "#333333",
        "weight": 1.5,
        "fillOpacity": 0.65
    },
    highlight_function=lambda feature: {
        "weight": 3,
        "fillOpacity": 0.85
    },
    tooltip=folium.GeoJsonTooltip(
        fields=map_fields,
        aliases=[
            "District:",
            "Listings:",
            "Median rent (EUR):",
            "Median rent (EUR/m2):",
            "Rent std (EUR):",
            "Price index:",
            "Market tier:"
        ]
    )
).add_to(m)

# Postal code layer

layer = folium.FeatureGroup(
    name="Postal Code Price Index",
    show=False
)

coordinates = df.groupby("postal_code")[
    ["latitude", "longitude"]
].first().reset_index()

postal_map = postal.merge(
    coordinates,
    on="postal_code"
)

for _, row in postal_map.iterrows():

    color = colors[row["market_value_tier"]]

    folium.CircleMarker(
        location=[
            row["latitude"],
            row["longitude"]
        ],
        radius=min(
            16,
            4 + np.sqrt(row["listing_count"])
        ),
        color=color,
        fill=True,
        fill_opacity=0.85,
        tooltip=(
            f"Postal code: {row['postal_code']}<br>"
            f"Listings: {row['listing_count']}<br>"
            f"EUR/m2: {row['median_price_per_m2']:.2f}<br>"
            f"NPI: {row['neighborhood_price_index']:.1f}<br>"
            f"Tier: {row['market_value_tier']}"
        )
    ).add_to(layer)

layer.add_to(m)

folium.LayerControl().add_to(m)

legend = """
<div style="
position:fixed;
bottom:30px;
left:30px;
z-index:9999;
background:white;
color:#222;
padding:15px;
border:1px solid #aaa;
border-radius:6px;
font-size:13px;">
<b>Market Value Tiers</b><br>
"""

for tier, color in colors.items():
    legend += (
        f'<span style="display:inline-block;'
        f'width:12px;height:12px;'
        f'background:{color};"></span> '
        f'{tier}<br>'
    )

legend += "</div>"

m.get_root().html.add_child(
    folium.Element(legend)
)

m.save(
    str(REPORTS / "neighborhood_price_map.html")
)

# =====================================
# 7. SUMMARY
# =====================================

summary = {
    "total_listings": len(df),
    "berlin_median_price_per_m2": city_median,
    "berlin_median_rent_eur": float(
        df["rent_eur"].median()
    ),
    "berlin_rent_std_eur": float(
        df["rent_eur"].std()
    ),
    "district_count": len(districts),
    "postal_code_count": len(postal),
    "postal_codes_sufficient_sample": int(
        postal["sufficient_sample"].sum()
    ),
    "postal_codes_insufficient_sample": int(
        (~postal["sufficient_sample"]).sum()
    ),
    "minimum_postal_sample": 10,
    "minimum_district_sample": 30,
    "ontology_triples": len(g),
    "target_definition":
        "Advertised monthly rent, rent type mostly unknown"
}

(REPORTS / "market_summary.json").write_text(
    json.dumps(summary, indent=2)
)

print(json.dumps(summary, indent=2))

print("\nDISTRICT PRICE INDEX:")

print(districts[[
    "district",
    "listing_count",
    "median_price_per_m2",
    "rent_std_eur",
    "neighborhood_price_index",
    "market_value_tier"
]].round(2).to_string(index=False))

print("\nMARKET VALUE TIERS:")
print(districts["market_value_tier"].value_counts())

print("\nMARKET INDEX COMPLETED")
