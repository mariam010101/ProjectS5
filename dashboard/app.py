from pathlib import Path
import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import plotly.express as px
import requests

ROOT = Path(__file__).resolve().parents[1]

API = "http://127.0.0.1:8001"

st.set_page_config(
    page_title="Berlin Rental Intelligence",
    page_icon="🏙️",
    layout="wide"
)

from design import apply_design, estimator_header
import hashlib

apply_design()

def read_json(path):
    return json.loads((ROOT / path).read_text())

@st.cache_data(ttl=60)
def cached_csv(path, version, modified_at):
    return pd.read_csv(
        ROOT / path,
        dtype={"postal_code": str}
    )


def read_csv(path):

    version_file = (
        ROOT / "reports/automation/data_version.json"
    )

    version = (
        version_file.read_text()
        if version_file.exists()
        else "initial"
    )

    return cached_csv(
        path,
        version,
        (ROOT / path).stat().st_mtime_ns
    )

def show_map(path):
    file = ROOT / path
    if file.exists():
        components.html(
            file.read_text(),
            height=650,
            scrolling=True
        )
    else:
        st.warning("Map unavailable")

def gallery(path):
    files = sorted((ROOT / path).glob("*.png"))
    cols = st.columns(2)
    for i, file in enumerate(files):
        with cols[i % 2]:
            st.image(str(file))

market = read_json(
    "reports/market/market_summary.json"
)

metrics = read_json(
    "reports/metrics/best_model_metrics.json"
)

valuation = read_json(
    "reports/valuation/valuation_summary.json"
)

df = read_csv(
    "data/features/listings_valuated.csv"
)

districts = read_csv(
    "reports/market/district_price_index.csv"
)

postal = read_csv(
    "reports/market/postal_price_index.csv"
)

st.sidebar.title("Berlin Living")
st.sidebar.caption("RENTAL MARKET INTELLIGENCE")

page = st.sidebar.radio(
    "Navigation",
    [
        "Market Overview",
        "Rental Price Estimator",
        "Neighborhood Analysis",
        "Machine Learning",
        "Anomaly Detection",
        "Knowledge Engineering",
        "Automation & History"
    ]
)

st.sidebar.divider()
st.sidebar.caption(
    "Algorithmic Rental Housing Market "
    "Fair-Price Estimator"
)
st.sidebar.caption(
    "Python · CatBoost · RDF · FastAPI · OSM"
)

try:
    health = requests.get(
        API + "/health", timeout=3
    )
    health.raise_for_status()
    st.sidebar.success("REST API Online")
except requests.RequestException:
    st.sidebar.error("REST API Offline")


# 1. MARKET OVERVIEW

if page == "Market Overview":

    st.title("Berlin Rental Market")
    st.caption(
        "Data-driven rental valuation and "
        "neighborhood intelligence"
    )

    a, b, c, d = st.columns(4)

    a.metric("Analyzed Listings", len(df))
    b.metric(
        "Median Monthly Rent",
        f"€{df.rent_eur.median():,.0f}"
    )
    c.metric(
        "Median Rent / m²",
        f"€{(df.rent_eur / df.area_m2_checked).median():.2f}"
    )
    d.metric("Districts", df.district.nunique())

    st.divider()

    left, right = st.columns(2)

    with left:
        st.plotly_chart(
            px.histogram(
                df,
                x="rent_eur",
                nbins=60,
                title="Monthly Rent Distribution",
                labels={"rent_eur": "Rent (€)"}
            ),
            use_container_width=True
        )

    with right:
        st.plotly_chart(
            px.bar(
                districts.sort_values(
                    "median_price_per_m2"
                ),
                x="median_price_per_m2",
                y="district",
                orientation="h",
                color="median_price_per_m2",
                title="Rental Prices by District",
                labels={
                    "median_price_per_m2": "€/m²",
                    "district": "District"
                }
            ),
            use_container_width=True
        )

    st.subheader("Berlin Market Map")

    show_map(
        "reports/market/neighborhood_price_map.html"
    )

    st.subheader("Property Characteristics")

    st.plotly_chart(
        px.scatter(
            df,
            x="area_m2_checked",
            y="rent_eur",
            color="district",
            hover_data=["rooms", "postal_code"],
            labels={
                "area_m2_checked": "Area (m²)",
                "rent_eur": "Monthly Rent (€)"
            },
            title="Relationship Between Area and Rent"
        ),
        use_container_width=True
    )

    with st.expander("Exploratory Data Analysis"):
        gallery("reports/figures")


# 2. RENTAL PRICE ESTIMATOR

elif page == "Rental Price Estimator":

    estimator_header()

    st.caption(
        "Estimate the expected advertised monthly "
        "rent of an apartment in Berlin."
    )

    from property_selector import property_selector

    defaults, selected_listing = property_selector(df)

    st.divider()
    st.subheader("02 — Property details")

    form_signature = hashlib.sha256(
        repr((
            st.session_state.get("property_mode"),
            st.session_state.get("chosen_listing"),
            sorted(defaults.items())
        )).encode()
    ).hexdigest()[:12]

    with st.form("prediction_" + form_signature):

        left, right = st.columns(2)

        with left:
            latitude = st.number_input(
                "Latitude",
                value=defaults["latitude"],
                format="%.6f"
            )

            longitude = st.number_input(
                "Longitude",
                value=defaults["longitude"],
                format="%.6f"
            )

            area = st.number_input(
                "Living area (m²)",
                min_value=0.1,
                max_value=1000.0,
                value=defaults["area_m2"]
            )

            rooms = st.number_input(
                "Rooms",
                min_value=0.1,
                max_value=30.0,
                value=defaults["rooms"],
                step=0.5
            )

            rent = st.number_input(
                "Monthly asking rent (€)",
                min_value=0.0,
                value=defaults["rent"]
            )

        with right:
            balcony = st.checkbox("Balcony", value=defaults["balcony"])
            terrace = st.checkbox("Terrace", value=defaults["terrace"])
            garden = st.checkbox("Garden", value=defaults["garden"])
            new_build = st.checkbox("New building", value=defaults["new_build"])
            furnished = st.checkbox("Furnished", value=defaults["furnished"])
            temporary = st.checkbox("Temporary rental", value=defaults["temporary"])
            time_limit = st.checkbox("Fixed-term rental", value=defaults["time_limit"])
            incentive = st.checkbox("Rental incentive", value=defaults["incentive"])

        radius_km = st.slider(
            "Nearby search radius (km)",
            min_value=0.5,
            max_value=5.0,
            value=2.0,
            step=0.5
        )

        submitted = st.form_submit_button(
            "Calculate market value",
            type="primary",
            use_container_width=True
        )

    if submitted:

        payload = {
            "latitude": latitude,
            "longitude": longitude,
            "area_m2": area,
            "rooms": rooms,
            "advertised_rent_eur": rent or None,
            "balcony": balcony,
            "terrace": terrace,
            "garden": garden,
            "new_build": new_build,
            "furnished": furnished,
            "temporary": temporary,
            "time_limit": time_limit,
            "rent_incentive": incentive
        }

        try:
            response = requests.post(
                API + "/predict",
                json=payload,
                timeout=30
            )

            response.raise_for_status()
            result = response.json()

            v = result["valuation"]

            st.divider()

            a, b, c = st.columns(3)

            a.metric(
                "Estimated Fair Rent",
                f"€{v['fair_rent_eur']:,.0f}"
            )

            b.metric(
                "Expected Price Range",
                f"€{v['expected_lower_eur']:,.0f}"
                f" – €{v['expected_upper_eur']:,.0f}"
            )

            deviation = v.get("deviation_percent")

            c.metric(
                "Price Deviation",
                f"{deviation:+.1f}%"
                if deviation is not None else "N/A"
            )

            status = v["price_status"]

            if status == "Overpriced":
                st.error("Above the expected market range")
            elif status == "Underpriced":
                st.warning("Below the expected market range")
            elif status == "Fair range":
                st.success("Within the expected market range")
            else:
                st.info("No advertised price supplied")

            comparison = pd.DataFrame({
                "Category": [
                    "Expected lower bound",
                    "Estimated rent",
                    "Advertised rent",
                    "Expected upper bound"
                ],
                "Rent (€)": [
                    v["expected_lower_eur"],
                    v["fair_rent_eur"],
                    rent or None,
                    v["expected_upper_eur"]
                ]
            })

            st.plotly_chart(
                px.bar(
                    comparison,
                    x="Category",
                    y="Rent (€)",
                    color="Category",
                    text_auto=".0f",
                    title="Rental Valuation Comparison"
                ).update_layout(
                    showlegend=False,
                    yaxis_rangemode="tozero"
                ),
                use_container_width=True
            )

            st.subheader("Nearby Market & Infrastructure")

            from rental_map import build_rental_map

            rental_map, nearby, nearest = build_rental_map(
                latitude=latitude,
                longitude=longitude,
                listings=df,
                fair_rent=v["fair_rent_eur"],
                radius_km=radius_km
            )

            a, b, c, d = st.columns(4)

            a.metric(
                "Nearby Listings",
                len(nearby)
            )

            b.metric(
                "Nearby Median Rent",
                f"€{nearby.rent_eur.median():,.0f}"
                if len(nearby) else "N/A"
            )

            c.metric(
                "Nearest Metro",
                f"{nearest['Metro stations']:.2f} km"
                if "Metro stations" in nearest else "N/A"
            )

            d.metric(
                "Nearest University",
                f"{nearest['Universities']:.2f} km"
                if "Universities" in nearest else "N/A"
            )

            components.html(
                rental_map.get_root().render(),
                height=650
            )

            st.caption(
                "Listing locations are approximate postal "
                "centroids. Distances are straight-line estimates."
            )

            if len(nearby):

                st.subheader("Nearby Rental Listings")

                st.dataframe(
                    nearby[[
                        "title",
                        "district",
                        "rent_eur",
                        "area_m2_checked",
                        "distance_km",
                        "price_status"
                    ]].sort_values("distance_km"),
                    use_container_width=True
                )

            st.subheader("Geographic Features")
            location = result["location"]

            x, y, z = st.columns(3)

            x.metric(
                "District",
                location.get("district", "N/A")
            )

            y.metric(
                "Postal code",
                location.get("postal_code", "N/A")
            )

            z.metric(
                "Distance to center",
                f"{location.get('distance_to_center_km', 0):.2f} km"
            )

            with st.expander("Detailed geographic data"):
                st.json(location)

            st.subheader("Knowledge Engine")
            knowledge = result["knowledge_engine"]

            cols = st.columns(2)

            for i, (key, value) in enumerate(
                knowledge.items()
            ):
                with cols[i % 2]:
                    st.metric(
                        key.replace("_", " ").title(),
                        str(value)
                    )

            st.subheader("Prediction Uncertainty")
            uncertainty = result["uncertainty"]

            x, y, z = st.columns(3)

            x.metric(
                "Average model error",
                f"€{uncertainty.get('test_mae_eur', 0):.0f}"
            )

            y.metric(
                "Model R²",
                f"{uncertainty.get('test_r2', 0):.3f}"
            )

            z.metric(
                "Test interval coverage",
                f"{uncertainty.get('empirical_test_coverage_percent', 0):.1f}%"
            )

            with st.expander("Technical uncertainty details"):
                st.json(uncertainty)

            for warning in result.get("warnings", []):
                st.caption(warning)

            with st.expander("Full REST API Response"):
                st.json(result)

        except requests.RequestException as error:
            st.error(f"API request failed: {error}")
            if error.response is not None:
                st.code(error.response.text)


# 3. NEIGHBORHOOD ANALYSIS

elif page == "Neighborhood Analysis":

    st.title("Neighborhood Price Intelligence")

    show_map(
        "reports/market/neighborhood_price_map.html"
    )

    selected = st.selectbox(
        "Select a district",
        sorted(districts.district.unique())
    )

    district = districts.loc[
        districts.district.eq(selected)
    ].iloc[0]

    a, b, c, d = st.columns(4)

    a.metric(
        "Neighborhood Price Index",
        f"{district.neighborhood_price_index:.1f}"
    )
    b.metric(
        "Median Rent / m²",
        f"€{district.median_price_per_m2:.2f}"
    )
    c.metric(
        "Rent Standard Deviation",
        f"€{district.rent_std_eur:,.0f}"
    )
    d.metric(
        "Listings",
        int(district.listing_count)
    )

    st.info(
        f"Market Value Tier: {district.market_value_tier}"
    )

    subset = df.loc[df.district.eq(selected)]

    st.plotly_chart(
        px.histogram(
            subset,
            x="rent_eur",
            title=f"Rent Distribution — {selected}"
        ),
        use_container_width=True
    )

    st.subheader("District Price Index")
    st.dataframe(districts, use_container_width=True)

    st.subheader("Postal Code Price Index")
    st.dataframe(postal, use_container_width=True)

    st.download_button(
        "Download District Statistics",
        districts.to_csv(index=False),
        "district_price_index.csv",
        "text/csv"
    )

    gallery("reports/figures/market")


# 4. MACHINE LEARNING

elif page == "Machine Learning":

    st.title("Machine Learning Performance")

    st.success(
        f"Selected model: {metrics['best_model']}"
    )

    a, b, c, d = st.columns(4)

    a.metric("Test R²", f"{metrics['r2']:.3f}")
    b.metric("Test MAE", f"€{metrics['mae']:.2f}")
    c.metric("Test RMSE", f"€{metrics['rmse']:.2f}")
    d.metric(
        "Test MAPE",
        f"{metrics['mape_percent']:.1f}%"
    )

    st.subheader("Model Comparison")

    comparison = read_csv(
        "reports/metrics/model_comparison.csv"
    )

    st.dataframe(
        comparison,
        use_container_width=True
    )

    gallery("reports/figures/ml")

    with st.expander("Model Evaluation Details"):
        st.json(metrics)


# 5. ANOMALY DETECTION

elif page == "Anomaly Detection":

    st.title("Price Anomalies & Rental Risk")

    counts = df.price_status.value_counts()

    a, b, c, d = st.columns(4)

    a.metric(
        "Fair Range",
        int(counts.get("Fair range", 0))
    )
    b.metric(
        "Overpriced",
        int(counts.get("Overpriced", 0))
    )
    c.metric(
        "Underpriced",
        int(counts.get("Underpriced", 0))
    )
    d.metric(
        "Review Queue",
        valuation["review_queue_size"]
    )

    st.warning(
        "Price anomalies are screening indicators, "
        "not confirmed fraud or legal violations."
    )

    st.plotly_chart(
        px.pie(
            names=counts.index,
            values=counts.values,
            hole=0.5,
            title="Price Status Distribution"
        ),
        use_container_width=True
    )

    show_map(
        "reports/valuation/price_anomaly_map.html"
    )

    queue = read_csv(
        "reports/valuation/anomaly_review_queue.csv"
    )

    selected = st.multiselect(
        "Price Status",
        sorted(queue.price_status.unique()),
        default=sorted(queue.price_status.unique())
    )

    filtered = queue.loc[
        queue.price_status.isin(selected)
    ]

    columns = [
        "listing_id", "title", "district",
        "rent_eur", "fair_rent_eur",
        "price_deviation_percent",
        "price_status", "review_priority"
    ]

    columns = [
        col for col in columns
        if col in filtered.columns
    ]

    st.dataframe(
        filtered[columns],
        use_container_width=True
    )

    st.download_button(
        "Download Review Queue",
        filtered.to_csv(index=False),
        "anomaly_review_queue.csv",
        "text/csv"
    )

    gallery("reports/figures/valuation")


# 6. KNOWLEDGE ENGINEERING

elif page == "Knowledge Engineering":

    st.title("Geospatial Knowledge Engineering")

    knowledge = read_csv(
        "data/features/listings_knowledge_features.csv"
    )

    summary = read_json(
        "reports/ontology/ontology_summary.json"
    )

    a, b, c = st.columns(3)

    a.metric("Apartment Individuals", len(knowledge))
    b.metric("Metro Stations", 178)
    c.metric("University Objects", 122)

    st.subheader("Geospatial Intelligence")

    show_map(
        "reports/geo/02_geo_features_map.html"
    )

    left, right = st.columns(2)

    with left:
        st.plotly_chart(
            px.histogram(
                knowledge,
                x="distance_to_metro_km",
                title="Distance to Nearest Metro"
            ),
            use_container_width=True
        )

    with right:
        st.plotly_chart(
            px.histogram(
                knowledge,
                x="distance_to_university_km",
                title="Distance to Nearest University"
            ),
            use_container_width=True
        )

    for feature in [
        "metro_accessibility",
        "university_proximity",
        "centrality",
        "apartment_size_category"
    ]:

        counts = knowledge[feature].value_counts()

        st.plotly_chart(
            px.bar(
                x=counts.index,
                y=counts.values,
                title=feature.replace("_", " ").title(),
                labels={
                    "x": "Category",
                    "y": "Listings"
                }
            ),
            use_container_width=True
        )

    st.subheader("Ontology Statistics")
    st.json(summary)

    ontology = ROOT / "ontology/berlin_market_knowledge.owl"

    if ontology.exists():
        st.download_button(
            "Download OWL Ontology",
            ontology.read_bytes(),
            "berlin_market_knowledge.owl"
        )


# 7. AUTOMATION

elif page == "Automation & History":

    st.title("Automation & Market History")

    st.info(
        "Configured schedule: Monday, 09:00 local time. "
        "Actual execution depends on cron and computer availability."
    )

    inventory_path = (
        ROOT / "data/inventory/inventory_summary.json"
    )

    if inventory_path.exists():

        inventory = json.loads(
            inventory_path.read_text()
        )

        a, b, c = st.columns(3)

        a.metric(
            "Total Inventory",
            inventory["total_inventory"]
        )
        b.metric(
            "Observed Active",
            inventory["active_inventory"]
        )
        c.metric(
            "Observed Listings",
            inventory["observed_listings"]
        )

        status = inventory["status_counts"]

        st.plotly_chart(
            px.bar(
                x=list(status),
                y=list(status.values()),
                title="Inventory Status"
            ),
            use_container_width=True
        )

    history = []

    for folder in sorted(
        (ROOT / "data/history").glob("*")
    ):

        summary_file = folder / "market_summary.json"
        run_file = folder / "run_summary.json"

        if not summary_file.exists() or not run_file.exists():
            continue

        run = json.loads(run_file.read_text())

        if run.get("published") is not True:
            continue

        row = json.loads(summary_file.read_text())
        row["snapshot"] = folder.name
        history.append(row)

    if history:
        historical = pd.DataFrame(history)

        st.subheader("Published Market Snapshots")
        st.dataframe(historical, use_container_width=True)

        for column in historical.columns:
            if column != "snapshot" and (
                pd.api.types.is_numeric_dtype(
                    historical[column]
                )
            ):
                if "median" in column:
                    st.plotly_chart(
                        px.line(
                            historical,
                            x="snapshot",
                            y=column,
                            markers=True
                        ),
                        use_container_width=True
                    )

    else:
        st.info(
            "No completed weekly snapshots yet. "
            "Historical charts will appear after "
            "successful pipeline runs."
        )

    summary_path = (
        ROOT / "reports/automation/run_summary.json"
    )

    if summary_path.exists():
        st.subheader("Latest Validated Run")
        st.json(json.loads(summary_path.read_text()))

    st.subheader("Pipeline Logs")

    logs = sorted(
        (ROOT / "logs").glob("*.log"),
        reverse=True
    )

    if logs:
        selected_log = st.selectbox(
            "Select log",
            logs,
            format_func=lambda p: p.name
        )

        st.code(
            selected_log.read_text(
                errors="replace"
            )[-15000:],
            language="text"
        )

st.divider()

st.caption(
    "Research prototype · Berlin Rental Market · "
    "Advertised rental prices, not legally regulated rent. "
    "Geographic features use approximate postal centroids."
)

