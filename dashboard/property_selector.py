import streamlit as st
import pandas as pd
import requests
import folium

from streamlit_folium import st_folium


@st.cache_data(ttl=86400)
def search_address(address):

    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={
            "q": address + ", Berlin, Germany",
            "format": "jsonv2",
            "countrycodes": "de",
            "limit": 5,
            "viewbox": "13.088,52.675,13.761,52.338",
            "bounded": 1
        },
        headers={
            "User-Agent": "BerlinRentalEstimatorResearch/1.0"
        },
        timeout=15
    )

    response.raise_for_status()
    return response.json()


def property_selector(df):

    defaults = {
        "latitude": 52.5200,
        "longitude": 13.4050,
        "area_m2": 65.0,
        "rooms": 2.0,
        "rent": 1800.0,
        "balcony": False,
        "terrace": False,
        "garden": False,
        "new_build": False,
        "furnished": False,
        "temporary": False,
        "time_limit": False,
        "incentive": False
    }

    selected_listing = None

    st.subheader("01 — Find your property")

    st.caption(
        "Choose the easiest way to locate your apartment."
    )

    if "property_mode" not in st.session_state:
        st.session_state.property_mode = "listing"

    options = [
        ("listing", "🏢 Browse apartments"),
        ("address", "🔎 Enter address"),
        ("map", "📍 Explore map"),
        ("manual", "⚙️ Custom property")
    ]

    cols = st.columns(4)

    for col, (key, label) in zip(cols, options):

        with col:

            if st.button(
                label,
                key=f"mode_{key}",
                type=(
                    "primary"
                    if st.session_state.property_mode == key
                    else "secondary"
                ),
                use_container_width=True
            ):
                st.session_state.property_mode = key
                st.rerun()

    mode = st.session_state.property_mode

    st.write("")

    # ADDRESS SEARCH

    if mode == "address":

        with st.container(border=True):

            st.markdown("#### Find an address")

            with st.form("address_search"):

                address = st.text_input(
                    "Street and house number",
                    placeholder="Alexanderplatz 1"
                )

                search = st.form_submit_button(
                    "Search address",
                    use_container_width=True
                )

            if search and address.strip():

                try:
                    st.session_state.address_results = (
                        search_address(address.strip())
                    )

                    if not st.session_state.address_results:
                        st.warning("No address found.")

                except requests.RequestException as error:
                    st.session_state.address_results = []
                    st.error(f"Address search failed: {error}")

            results = st.session_state.get(
                "address_results", []
            )

            if results:

                index = st.selectbox(
                    "Matching addresses",
                    range(len(results)),
                    format_func=lambda i:
                        results[i]["display_name"]
                )

                result = results[index]

                defaults["latitude"] = float(result["lat"])
                defaults["longitude"] = float(result["lon"])

                st.success("Location selected")

            st.caption("Powered by OpenStreetMap Nominatim")


    # MAP SELECTION

    elif mode == "map":

        with st.container(border=True):

            st.markdown("#### Choose a location")

            st.caption(
                "Click on the map to locate your property."
            )

            m = folium.Map(
                location=[52.52, 13.405],
                zoom_start=11,
                tiles="CartoDB positron"
            )

            point = st.session_state.get(
                "selected_coordinates"
            )

            if point:

                folium.Marker(
                    [point["lat"], point["lng"]],
                    tooltip="Selected location"
                ).add_to(m)

            result = st_folium(
                m,
                height=420,
                use_container_width=True,
                returned_objects=["last_clicked"],
                key="property_selection_map"
            )

            clicked = result.get("last_clicked")

            if clicked:
                st.session_state.selected_coordinates = clicked

            point = st.session_state.get(
                "selected_coordinates"
            )

            if point:

                defaults["latitude"] = point["lat"]
                defaults["longitude"] = point["lng"]

                st.success("Location selected")


    # APARTMENT CATALOG

    elif mode == "listing":

        st.markdown("#### Explore available listings")

        left, right = st.columns([1, 2])

        with left:

            district = st.selectbox(
                "Neighborhood",
                ["All districts"] +
                sorted(df.district.dropna().unique())
            )

        with right:

            query = st.text_input(
                "Search properties",
                placeholder="Street, title or postal code"
            )

        price_col, area_col = st.columns(2)

        with price_col:

            max_price = st.slider(
                "Monthly budget (€)",
                500, 15000, 3000, 100
            )

        with area_col:

            min_area = st.slider(
                "Minimum living area (m²)",
                0, 200, 20, 5
            )

        subset = df.loc[
            df.rent_eur.le(max_price)
            & df.area_m2_checked.ge(min_area)
        ].copy()

        if district != "All districts":

            subset = subset.loc[
                subset.district.eq(district)
            ]

        if query.strip():

            searchable = (
                subset.title.fillna("").astype(str)
                + " "
                + subset.street.fillna("").astype(str)
                + " "
                + subset.postal_code.fillna("").astype(str)
            )

            subset = subset.loc[
                searchable.str.contains(
                    query.strip(),
                    case=False,
                    regex=False
                )
            ]

        sorting = st.selectbox(
            "Sort properties",
            [
                "Price: low to high",
                "Price: high to low",
                "Largest apartments"
            ]
        )

        if sorting == "Largest apartments":
            subset = subset.sort_values(
                "area_m2_checked",
                ascending=False
            )
        else:
            subset = subset.sort_values(
                "rent_eur",
                ascending=sorting == "Price: low to high"
            )

        st.caption(f"{len(subset)} matching properties")

        if not subset.empty:

            page_size = 6

            pages = max(
                1,
                (len(subset) + page_size - 1) // page_size
            )

            page = st.selectbox(
                "Results page",
                range(1, pages + 1)
            )

            visible = subset.iloc[
                (page - 1) * page_size:
                page * page_size
            ]

            cols = st.columns(3)

            for i, row in enumerate(
                visible.itertuples()
            ):

                with cols[i % 3]:

                    with st.container(border=True):

                        st.caption(
                            f"📍 {row.district}"
                        )

                        st.subheader(
                            f"€{row.rent_eur:,.0f} / mo"
                        )

                        st.write(
                            str(row.title)[:120]
                        )

                        st.caption(
                            f"{row.area_m2_checked:.1f} m²"
                            f"  ·  {row.rooms:g} rooms"
                        )

                        st.caption(
                            f"€{row.rent_eur / row.area_m2_checked:.2f}/m²"
                        )

                        active = (
                            str(st.session_state.get(
                                "chosen_listing"
                            ))
                            == str(row.listing_id)
                        )

                        if st.button(
                            "✓ Selected"
                            if active
                            else "Select apartment",
                            key=f"listing_{row.listing_id}",
                            type=(
                                "primary" if active
                                else "secondary"
                            ),
                            use_container_width=True
                        ):

                            st.session_state.chosen_listing = (
                                str(row.listing_id)
                            )

                            st.rerun()

        else:
            st.info("No apartments match these filters.")

        chosen = st.session_state.get(
            "chosen_listing"
        )

        if chosen is not None:

            matches = df.loc[
                df.listing_id.astype(str).eq(chosen)
            ]

            if not matches.empty:

                row = matches.iloc[0]
                selected_listing = row.to_dict()

                defaults.update({
                    "latitude": float(row.latitude),
                    "longitude": float(row.longitude),
                    "area_m2": float(row.area_m2_checked),
                    "rooms": float(row.rooms),
                    "rent": float(row.rent_eur)
                })

                mapping = {
                    "balcony": "mentions_balcony",
                    "terrace": "mentions_terrace",
                    "garden": "mentions_garden",
                    "new_build": "mentions_new_build",
                    "furnished": "mentions_furnishing",
                    "temporary": "flag_temporary",
                    "time_limit": "mentions_time_limit",
                    "incentive": "mentions_rent_incentive"
                }

                for field, column in mapping.items():

                    defaults[field] = (
                        str(row.get(column, False)).lower()
                        in ["true", "1", "1.0"]
                    )

                with st.container(border=True):

                    st.success("Selected apartment")

                    st.markdown("#### " + str(row.title))

                    a, b, c = st.columns(3)

                    a.metric(
                        "Monthly rent",
                        f"€{row.rent_eur:,.0f}"
                    )

                    b.metric(
                        "Living area",
                        f"{row.area_m2_checked:.1f} m²"
                    )

                    c.metric(
                        "Rooms",
                        f"{row.rooms:g}"
                    )

                    saved = row.get("fair_rent_eur")

                    if pd.notna(saved):

                        st.write(
                            f"Stored model estimate: "
                            f"€{saved:,.0f}"
                        )

                    st.caption(
                        "Prediction source: "
                        + str(row.get(
                            "prediction_source",
                            "unknown"
                        ))
                    )

                    st.caption(
                        "Location is an approximate postal "
                        "centroid. Amenities are text mentions."
                    )

                    url = str(row.get("url", ""))

                    if url.startswith(
                        ("https://", "http://")
                    ):
                        st.link_button(
                            "View original listing",
                            url
                        )

                    if st.button("Clear selection"):

                        st.session_state.pop(
                            "chosen_listing", None
                        )

                        st.rerun()

        else:

            st.info(
                "Select an apartment to automatically "
                "load its characteristics."
            )

    return defaults, selected_listing

