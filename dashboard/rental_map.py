from pathlib import Path
from html import escape
import numpy as np
import pandas as pd
import geopandas as gpd
import folium
from folium.plugins import MarkerCluster, Fullscreen

ROOT = Path(__file__).resolve().parents[1]


def distance_km(lat1, lon1, lat2, lon2):
    lat1 = np.radians(lat1)
    lon1 = np.radians(lon1)
    lat2 = np.radians(lat2)
    lon2 = np.radians(lon2)

    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2)
        * np.sin((lon2 - lon1) / 2) ** 2
    )

    return 6371 * 2 * np.arcsin(
        np.sqrt(np.clip(a, 0, 1))
    )


def build_rental_map(
    latitude,
    longitude,
    listings,
    fair_rent,
    radius_km=2
):

    m = folium.Map(
        location=[latitude, longitude],
        zoom_start=13,
        tiles="CartoDB positron",
        control_scale=True
    )

    Fullscreen().add_to(m)

    folium.Circle(
        location=[latitude, longitude],
        radius=radius_km * 1000,
        color="#2563eb",
        fill=True,
        fill_opacity=0.05,
        tooltip=f"Search radius: {radius_km} km"
    ).add_to(m)

    folium.Marker(
        location=[latitude, longitude],
        tooltip="Selected apartment",
        popup=folium.Popup(
            f"<b>Selected apartment</b><br>"
            f"Estimated rent: €{fair_rent:,.0f}",
            max_width=300
        ),
        icon=folium.Icon(
            color="blue",
            icon="home"
        )
    ).add_to(m)

    nearby = listings.copy()

    nearby["distance_km"] = distance_km(
        latitude,
        longitude,
        nearby["latitude"],
        nearby["longitude"]
    )

    nearby = nearby.loc[
        nearby.distance_km <= radius_km
    ].copy()

    colors = {
        "Fair range": "#26966c",
        "Overpriced": "#dc4545",
        "Underpriced": "#16b8cb"
    }

    for status, color in colors.items():

        layer = folium.FeatureGroup(
            name=status + " listings"
        )

        cluster = MarkerCluster().add_to(layer)

        subset = nearby.loc[
            nearby.price_status.eq(status)
        ]

        for row in subset.itertuples():

            title = escape(str(row.title))
            district = escape(str(row.district))

            price_m2 = (
                row.rent_eur / row.area_m2_checked
            )

            popup = f"""
            <b>{title}</b><br>
            District: {district}<br>
            Monthly rent: €{row.rent_eur:,.0f}<br>
            Area: {row.area_m2_checked:.1f} m²<br>
            Price/m²: €{price_m2:.2f}<br>
            Status: {status}<br>
            Approx. distance: {row.distance_km:.2f} km
            """

            folium.CircleMarker(
                location=[
                    row.latitude,
                    row.longitude
                ],
                radius=6,
                color=color,
                fill=True,
                fill_opacity=0.85,
                tooltip=f"€{row.rent_eur:,.0f}",
                popup=folium.Popup(
                    popup,
                    max_width=350
                )
            ).add_to(cluster)

        layer.add_to(m)

    infrastructure = [
        (
            "metro_stations.geojson",
            "Metro stations",
            "orange",
            "train"
        ),
        (
            "universities.geojson",
            "Universities",
            "purple",
            "graduation-cap"
        )
    ]

    nearest = {}

    for filename, label, color, icon in infrastructure:

        geo = gpd.read_file(
            ROOT / "data/geo" / filename
        )

        geo = geo.to_crs("EPSG:25833")

        geo = geo.loc[
            geo.geometry.notna()
            & ~geo.geometry.is_empty
        ].copy()

        geo.geometry = (
            geo.geometry.representative_point()
        )

        geo = geo.to_crs("EPSG:4326")

        geo["lat"] = geo.geometry.y
        geo["lon"] = geo.geometry.x

        geo["distance_km"] = distance_km(
            latitude,
            longitude,
            geo["lat"],
            geo["lon"]
        )

        geo = geo.sort_values("distance_km")

        layer = folium.FeatureGroup(name=label)

        if not geo.empty:

            closest = geo.iloc[0]

            nearest[label] = float(
                closest.distance_km
            )

            visible = geo.loc[
                geo.distance_km <= radius_km
            ]

            if visible.empty:
                visible = geo.head(1)

            for _, row in visible.iterrows():

                name = row.get("name", label)

                if pd.isna(name):
                    name = label

                name = escape(str(name))

                folium.Marker(
                    location=[row.lat, row.lon],
                    tooltip=name,
                    popup=folium.Popup(
                        f"<b>{name}</b><br>"
                        f"Distance: "
                        f"{row.distance_km:.2f} km",
                        max_width=250
                    ),
                    icon=folium.Icon(
                        color=color,
                        icon=icon,
                        prefix="fa"
                    )
                ).add_to(layer)

        layer.add_to(m)

    folium.LayerControl(
        collapsed=False
    ).add_to(m)

    return m, nearby, nearest

