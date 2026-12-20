from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns
import folium

from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "reports/valuation"
FIGURES = ROOT / "reports/figures/valuation"
FEATURES = ROOT / "data/features"

REPORTS.mkdir(parents=True, exist_ok=True)
FIGURES.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

# =====================================
# 1. LOAD DATA AND PREDICTIONS
# =====================================

df = pd.read_csv(
    FEATURES / "listings_knowledge_features.csv",
    dtype={"postal_code": str}
)

oof = pd.read_csv(
    ROOT / "reports/ml/out_of_fold_predictions.csv"
)

test = pd.read_csv(
    ROOT / "reports/ml/test_predictions.csv"
)

oof["prediction_source"] = "out_of_fold"
test["prediction_source"] = "held_out_test"

predictions = pd.concat([
    oof[[
        "listing_id",
        "predicted_rent_eur",
        "prediction_source"
    ]],
    test[[
        "listing_id",
        "predicted_rent_eur",
        "prediction_source"
    ]]
], ignore_index=True)

assert predictions["listing_id"].is_unique

work = df.merge(
    predictions,
    on="listing_id",
    how="inner",
    validate="one_to_one"
)

assert len(work) == len(predictions)
assert work["predicted_rent_eur"].gt(0).all()

# =====================================
# 2. ERROR CALIBRATION
# =====================================

residuals = (
    oof["rent_eur"]
    - oof["predicted_rent_eur"]
)

relative_residuals = (
    residuals / oof["predicted_rent_eur"]
)

residual_mean = float(residuals.mean())
residual_std = float(residuals.std(ddof=1))

relative_low = float(
    relative_residuals.quantile(0.05)
)

relative_high = float(
    relative_residuals.quantile(0.95)
)

# =====================================
# 3. FAIR PRICE ESTIMATION
# =====================================

work["fair_rent_eur"] = (
    work["predicted_rent_eur"]
)

work["fair_price_lower_eur"] = (
    work["fair_rent_eur"]
    * (1 + relative_low)
).clip(lower=0)

work["fair_price_upper_eur"] = (
    work["fair_rent_eur"]
    * (1 + relative_high)
)

work["price_deviation_eur"] = (
    work["rent_eur"]
    - work["fair_rent_eur"]
)

work["price_deviation_percent"] = (
    work["price_deviation_eur"]
    / work["fair_rent_eur"]
    * 100
)

work["residual_zscore"] = (
    work["price_deviation_eur"]
    - residual_mean
) / residual_std

work["price_status"] = np.select(
    [
        work["rent_eur"]
        < work["fair_price_lower_eur"],

        work["rent_eur"]
        > work["fair_price_upper_eur"]
    ],
    ["Underpriced", "Overpriced"],
    default="Fair range"
)

work["fair_price_per_m2"] = (
    work["fair_rent_eur"]
    / work["area_m2_checked"]
)

# =====================================
# 4. ISOLATION FOREST
# =====================================

anomaly_features = [
    "area_m2_checked",
    "rooms",
    "price_per_m2_checked",
    "distance_to_center_km",
    "distance_to_metro_km",
    "price_deviation_percent"
]

train_mask = (
    work["prediction_source"] == "out_of_fold"
)

forest = IsolationForest(
    n_estimators=300,
    contamination=0.05,
    random_state=42,
    n_jobs=-1
)

forest.fit(
    work.loc[train_mask, anomaly_features]
)

work["isolation_anomaly"] = (
    forest.predict(work[anomaly_features]) == -1
)

work["anomaly_score"] = (
    -forest.decision_function(
        work[anomaly_features]
    )
)

# =====================================
# 5. FRAUD-RELATED TEXT INDICATORS
# =====================================

text = (
    work["title"].fillna("")
    + " "
    + work["description"].fillna("")
).str.lower()

patterns = {
    "mentions_advance_payment":
        r"vorauszahlung|vorkasse|advance payment",

    "mentions_money_transfer":
        r"western union|moneygram|bitcoin|kryptowährung",

    "mentions_remote_landlord":
        r"vermieter.{0,40}ausland|landlord.{0,40}abroad",

    "mentions_no_viewing":
        r"keine besichtigung|no viewing possible",

    "mentions_key_shipping":
        r"schlüsselversand|schlüssel per post|send the keys"
}

for column, pattern in patterns.items():
    work[column] = text.str.contains(
        pattern,
        regex=True,
        na=False
    )

work["text_indicator_count"] = (
    work[list(patterns)].sum(axis=1)
)

work["price_anomaly"] = (
    work["price_status"] != "Fair range"
)

work["review_required"] = (
    work["price_anomaly"]
    | work["isolation_anomaly"]
    | work["text_indicator_count"].gt(0)
)

work["review_priority"] = np.select(
    [
        (
            work["price_status"].eq("Underpriced")
            & work["text_indicator_count"].gt(0)
        )
        | work["text_indicator_count"].ge(2),

        work["review_required"]
    ],
    ["High", "Medium"],
    default="Routine"
)

# =====================================
# 6. SAVE RESULTS
# =====================================

work.to_csv(
    FEATURES / "listings_valuated.csv",
    index=False
)

review = work.loc[
    work["review_required"]
].copy()

review["absolute_deviation_percent"] = (
    review["price_deviation_percent"].abs()
)

review["priority_order"] = (
    review["review_priority"]
    .map({"High": 0, "Medium": 1})
)

review = review.sort_values(
    ["priority_order", "absolute_deviation_percent"],
    ascending=[True, False]
)

review.to_csv(
    REPORTS / "anomaly_review_queue.csv",
    index=False
)

work.loc[
    work["price_status"].eq("Overpriced")
].sort_values(
    "price_deviation_percent",
    ascending=False
).to_csv(
    REPORTS / "overpriced_listings.csv",
    index=False
)

work.loc[
    work["price_status"].eq("Underpriced")
].sort_values(
    "price_deviation_percent"
).to_csv(
    REPORTS / "underpriced_listings.csv",
    index=False
)

# =====================================
# 7. VALIDATE INTERVAL COVERAGE
# =====================================

test_work = work.loc[
    work["prediction_source"] == "held_out_test"
]

coverage = float(
    test_work["price_status"]
    .eq("Fair range")
    .mean()
)

summary = {
    "valuated_listings": len(work),
    "excluded_from_valuation": len(df) - len(work),
    "calibration_rows": len(oof),
    "test_rows": len(test_work),
    "residual_mean_eur": residual_mean,
    "residual_std_eur": residual_std,
    "relative_interval_lower": relative_low,
    "relative_interval_upper": relative_high,
    "test_interval_coverage_percent": coverage * 100,
    "price_status_counts": {
        str(k): int(v)
        for k, v in
        work["price_status"].value_counts().items()
    },
    "isolation_anomalies": int(
        work["isolation_anomaly"].sum()
    ),
    "text_indicator_listings": int(
        work["text_indicator_count"].gt(0).sum()
    ),
    "review_queue_size": len(review),
    "high_priority_reviews": int(
        work["review_priority"].eq("High").sum()
    )
}

(REPORTS / "valuation_summary.json").write_text(
    json.dumps(summary, indent=2)
)

# =====================================
# 8. VISUAL EVIDENCE
# =====================================

palette = {
    "Underpriced": "#4C78A8",
    "Fair range": "#54A24B",
    "Overpriced": "#E45756"
}

def save(name):
    plt.tight_layout()
    plt.savefig(
        FIGURES / name,
        dpi=180,
        bbox_inches="tight"
    )
    plt.close()

# Figure 1: Price deviation distribution

plt.figure(figsize=(10, 5))

sns.histplot(
    work["price_deviation_percent"],
    bins=60,
    kde=True
)

plt.axvline(0, color="black", linestyle="--")
plt.axvline(relative_low * 100, linestyle="--")
plt.axvline(relative_high * 100, linestyle="--")

plt.xlabel("Price Deviation (%)")
plt.title("Distribution of Rental Price Deviations")

save("01_price_deviation_distribution.png")

# Figure 2: Price status distribution

plt.figure(figsize=(8, 5))

sns.countplot(
    data=work,
    x="price_status",
    hue="price_status",
    palette=palette,
    legend=False
)

plt.title("Rental Market Valuation Categories")
plt.xlabel("")
plt.ylabel("Number of Listings")

save("02_price_status_distribution.png")

# Figure 3: Actual vs fair price

plt.figure(figsize=(9, 7))

sns.scatterplot(
    data=work,
    x="fair_rent_eur",
    y="rent_eur",
    hue="price_status",
    palette=palette,
    alpha=0.65
)

x = np.linspace(
    0,
    work["fair_rent_eur"].max(),
    200
)

plt.plot(x, x, linestyle="--", color="black")

plt.plot(
    x,
    x * (1 + relative_low),
    linestyle=":"
)

plt.plot(
    x,
    x * (1 + relative_high),
    linestyle=":"
)

plt.xlabel("Estimated Fair Rent (EUR)")
plt.ylabel("Advertised Rent (EUR)")
plt.title("Actual vs Estimated Fair Rent")

save("03_actual_vs_fair_price.png")

# Figure 4: Deviations by district

plt.figure(figsize=(12, 8))

sns.boxplot(
    data=work,
    x="price_deviation_percent",
    y="district"
)

plt.axvline(0, linestyle="--")
plt.title("Price Deviations by Berlin District")

save("04_deviation_by_district.png")

# Figure 5: Price status by district

table = pd.crosstab(
    work["district"],
    work["price_status"],
    normalize="index"
) * 100

table = table.reindex(
    columns=list(palette),
    fill_value=0
)

table.plot(
    kind="barh",
    stacked=True,
    figsize=(11, 8),
    color=[palette[c] for c in table.columns]
)

plt.xlabel("Share of Listings (%)")
plt.title("Price Categories by District")

save("05_price_status_by_district.png")

# Figure 6: Isolation Forest anomalies

plt.figure(figsize=(10, 6))

sns.scatterplot(
    data=work,
    x="area_m2_checked",
    y="rent_eur",
    hue="isolation_anomaly",
    alpha=0.65
)

plt.xlabel("Apartment Area (m2)")
plt.ylabel("Advertised Rent (EUR)")
plt.title("Isolation Forest - Market Anomalies")

save("06_isolation_forest.png")

# Figure 7: Top overpriced listings

top = work.loc[
    work["price_status"].eq("Overpriced")
].nlargest(15, "price_deviation_percent")

if not top.empty:
    plt.figure(figsize=(10, 7))

    plt.barh(
        top["listing_id"].astype(str),
        top["price_deviation_percent"]
    )

    plt.gca().invert_yaxis()
    plt.xlabel("Price Deviation (%)")
    plt.title("Top 15 Potentially Overpriced Listings")

    save("07_top_overpriced_listings.png")

# Figure 8: Text indicators

counts = work[list(patterns)].sum()

plt.figure(figsize=(11, 5))
counts.sort_values().plot(kind="barh")

plt.xlabel("Number of Listings")
plt.title("Potential Fraud-Related Text Indicators")

save("08_text_indicators.png")

# =====================================
# 9. INTERACTIVE ANOMALY MAP
# =====================================

m = folium.Map(
    location=[52.52, 13.405],
    zoom_start=11,
    tiles="OpenStreetMap"
)

colors = {
    "Underpriced": "blue",
    "Fair range": "green",
    "Overpriced": "red"
}

for status, color in colors.items():

    layer = folium.FeatureGroup(
        name=status,
        show=(status != "Fair range")
    )

    subset = work.loc[
        work["price_status"].eq(status)
    ]

    for postal, group in subset.groupby("postal_code"):

        row = group.iloc[0]

        tooltip = (
            f"Postal code: {postal}<br>"
            f"Category: {status}<br>"
            f"Listings: {len(group)}<br>"
            f"Median deviation: "
            f"{group['price_deviation_percent'].median():.1f}%"
        )

        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            radius=min(16, 4 + np.sqrt(len(group))),
            color=color,
            fill=True,
            fill_opacity=0.65,
            tooltip=tooltip
        ).add_to(layer)

    layer.add_to(m)

folium.LayerControl().add_to(m)

m.save(str(REPORTS / "price_anomaly_map.html"))

# =====================================
# 10. FINAL OUTPUT
# =====================================

print(json.dumps(summary, indent=2))

print("\nPRICE STATUS:")
print(work["price_status"].value_counts())

print("\nREVIEW PRIORITY:")
print(work["review_priority"].value_counts())

print("\nTOP OVERPRICED:")

print(
    work.nlargest(
        10, "price_deviation_percent"
    )[[
        "listing_id",
        "district",
        "rent_eur",
        "fair_rent_eur",
        "price_deviation_percent"
    ]].round(2).to_string(index=False)
)

print("\nFAIR PRICE ESTIMATION COMPLETED")
