from pathlib import Path
import json
import portalocker
import threading
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
import math
import joblib
import numpy as np
import pandas as pd
import geopandas as gpd

from shapely.geometry import Point
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "data/geo"
REPORTS = ROOT / "reports"

app = FastAPI(
    title="Berlin Rental Fair-Price Estimator",
    description=(
        "Machine Learning, Geospatial Analysis, "
        "Knowledge Engineering and Market Valuation"
    ),
    version="1.0.0"
)

# =====================================
# 1. LOAD MODEL AND MARKET DATA
# =====================================

def read_json(path):
    return json.loads(path.read_text())

def records(df):
    return json.loads(
        df.to_json(orient="records")
    )

# =====================================
# 2. LOAD GEOGRAPHIC OBJECTS
# =====================================

def load_points(filename):

    data = gpd.read_file(
        GEO / filename
    ).to_crs(25833)

    data = data[
        data.geometry.notna()
        & ~data.geometry.is_empty
    ].drop_duplicates("geometry")

    return np.column_stack([
        data.geometry.x,
        data.geometry.y
    ])

def project(lon, lat):

    return gpd.GeoSeries(
        [Point(lon, lat)],
        crs=4326
    ).to_crs(25833).iloc[0]



VERSION_FILE = ROOT / "reports/automation/data_version.json"
PUBLICATION_LOCK = ROOT / "automation/.publication.lock"

reload_lock = threading.Lock()
loaded_version = None


def current_version():

    if VERSION_FILE.exists():
        return VERSION_FILE.read_text()

    return "initial"


def load_runtime_data():

    global model, metadata, metrics, valuation
    global market, district_index, postal_index, anomalies
    global metro_xy, university_xy, districts, boundary
    global center, postal_locations, postal_points

    model = joblib.load(
        ROOT / "models/best_rent_model.joblib"
    )

    metadata = read_json(
        ROOT / "models/model_metadata.json"
    )

    metrics = read_json(
        REPORTS / "metrics/best_model_metrics.json"
    )

    valuation = read_json(
        REPORTS / "valuation/valuation_summary.json"
    )

    market = read_json(
        REPORTS / "market/market_summary.json"
    )

    district_index = pd.read_csv(
        REPORTS / "market/district_price_index.csv"
    )

    postal_index = pd.read_csv(
        REPORTS / "market/postal_price_index.csv",
        dtype={"postal_code": str}
    )

    anomalies = pd.read_csv(
        REPORTS / "valuation/anomaly_review_queue.csv",
        dtype={"postal_code": str}
    )

    metro_xy = load_points(
        "metro_stations.geojson"
    )

    university_xy = load_points(
        "universities.geojson"
    )

    districts = gpd.read_file(
        GEO / "berlin_districts_validated.geojson"
    ).to_crs(25833)

    boundary = gpd.read_file(
        GEO / "berlin_boundary.geojson"
    ).to_crs(25833)

    center = project(13.4132, 52.5219)

    # Postal centroids used during training

    postal_locations = pd.read_csv(
        GEO / "listings_postal_geocoded.csv",
        dtype={"postal_code": str}
    )

    postal_locations = (
        postal_locations
        .dropna(subset=[
            "latitude", "longitude", "postal_code"
        ])
        .drop_duplicates("postal_code")
        .reset_index(drop=True)
    )

    postal_points = gpd.GeoDataFrame(
        postal_locations,
        geometry=gpd.points_from_xy(
            postal_locations["longitude"],
            postal_locations["latitude"]
        ),
        crs=4326
    ).to_crs(25833)

    # =====================================


def ensure_current_version():

    global loaded_version

    with reload_lock:

        version = current_version()

        if version != loaded_version:

            load_runtime_data()

            loaded_version = version

            print("Runtime data loaded:", version)


with PUBLICATION_LOCK.open("a+") as lock:

    portalocker.lock(lock, portalocker.LOCK_SH)

    ensure_current_version()


@app.middleware("http")
async def version_middleware(request, call_next):

    lock = PUBLICATION_LOCK.open("a+")

    try:

        await run_in_threadpool(
            portalocker.lock, lock, portalocker.LOCK_SH
        )

        await run_in_threadpool(
            ensure_current_version
        )

        response = await call_next(request)

        return response

    except Exception as error:

        print("Runtime update error:", error)

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Runtime data temporarily unavailable"
            }
        )

    finally:

        portalocker.unlock(lock)

        lock.close()


# =====================================
# 3. REQUEST SCHEMA
# =====================================

class ApartmentRequest(BaseModel):

    latitude: float = Field(
        default=52.5200,
        ge=-90,
        le=90
    )

    longitude: float = Field(
        default=13.4050,
        ge=-180,
        le=180
    )

    area_m2: float = Field(
        default=65,
        gt=0,
        le=1000
    )

    rooms: float = Field(
        default=2,
        gt=0,
        le=30
    )

    advertised_rent_eur: float | None = Field(
        default=None,
        gt=0
    )

    postal_code: str | None = Field(
        default=None,
        pattern=r"^\d{5}$"
    )

    balcony: bool = False
    terrace: bool = False
    garden: bool = False
    new_build: bool = False
    furnished: bool = False
    time_limit: bool = False
    rent_incentive: bool = False
    temporary: bool = False

    wbs_title_evidence: Literal[
        "not_mentioned",
        "explicit_without"
    ] = "not_mentioned"

# =====================================
# 4. GEOSPATIAL ENGINE
# =====================================

def geographic_features(request):

    point = project(
        request.longitude,
        request.latitude
    )

    if not boundary.geometry.intersects(point).any():
        raise HTTPException(
            status_code=422,
            detail="Coordinates are outside Berlin"
        )

    exact_district = districts.loc[
        districts.geometry.covers(point)
    ]

    if exact_district.empty:
        raise HTTPException(
            status_code=422,
            detail="District could not be determined"
        )

    distances = postal_points.geometry.distance(
        point
    )

    if request.postal_code is not None:

        matches = postal_points.loc[
            postal_points["postal_code"]
            == request.postal_code
        ]

        if matches.empty:
            raise HTTPException(
                status_code=422,
                detail="Postal code unavailable in dataset"
            )

        postal = matches.iloc[0]

    else:

        postal = postal_points.loc[
            distances.idxmin()
        ]

    # Use postal centroid for consistency
    # with the model training data.

    model_point = postal.geometry

    model_district = districts.loc[
        districts.geometry.within(model_point)
    ]

    model_district = districts.loc[
        districts.geometry.covers(model_point)
    ]

    if model_district.empty:
        raise HTTPException(
            status_code=422,
            detail="Postal centroid district unavailable"
        )

    xy = np.array([
        model_point.x,
        model_point.y
    ])

    metro_distances = np.linalg.norm(
        metro_xy - xy,
        axis=1
    )

    university_distances = np.linalg.norm(
        university_xy - xy,
        axis=1
    )

    return {
        "latitude": float(postal["latitude"]),
        "longitude": float(postal["longitude"]),
        "postal_code": str(postal["postal_code"]),
        "district": str(
            model_district.iloc[0]["district"]
        ),
        "distance_to_metro_km": float(
            metro_distances.min() / 1000
        ),
        "distance_to_university_km": float(
            university_distances.min() / 1000
        ),
        "distance_to_center_km": float(
            model_point.distance(center) / 1000
        ),
        "metro_count_1km": int(
            (metro_distances <= 1000).sum()
        ),
        "university_object_count_2km": int(
            (university_distances <= 2000).sum()
        ),
        "input_district": str(
            exact_district.iloc[0]["district"]
        ),
        "postal_centroid_distance_km": float(
            point.distance(model_point) / 1000
        )
    }

# =====================================
# 5. KNOWLEDGE ENGINE
# =====================================

def classify(value, first, second, labels):

    if value <= first:
        return labels[0]

    if value <= second:
        return labels[1]

    return labels[2]

def knowledge_features(request, geo):

    return {
        "metro_accessibility": classify(
            geo["distance_to_metro_km"],
            0.5, 1.0,
            ["High", "Medium", "Low"]
        ),

        "university_proximity": classify(
            geo["distance_to_university_km"],
            1.0, 3.0,
            ["Near", "Medium", "Far"]
        ),

        "centrality": classify(
            geo["distance_to_center_km"],
            3.0, 8.0,
            ["Central", "Intermediate", "Peripheral"]
        ),

        "apartment_size_category": (
            "Small" if request.area_m2 < 40
            else "Medium" if request.area_m2 <= 80
            else "Large"
        ),

        "wbs_title_evidence":
            request.wbs_title_evidence
    }

# =====================================
# 6. BASIC REST ENDPOINTS
# =====================================

@app.get("/")
def home():

    return {
        "service": "Berlin Rental Fair-Price Estimator",
        "status": "online",
        "documentation": "/docs",
        "model": metadata["model"]
    }

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "model_loaded": True,
        "metro_points": len(metro_xy),
        "university_objects": len(university_xy),
        "districts": len(districts),
        "features": len(metadata["features"])
    }

@app.get("/model")
def model_information():

    return {
        "metadata": metadata,
        "performance": metrics
    }

@app.get("/market")
def market_information():

    return market

@app.get("/districts")
def all_districts():

    return records(district_index)

@app.get("/districts/{name}")
def district_information(name: str):

    result = district_index.loc[
        district_index["district"]
        .str.casefold() == name.casefold()
    ]

    if result.empty:
        raise HTTPException(
            status_code=404,
            detail="District not found"
        )

    return records(result)[0]

@app.get("/postal/{code}")
def postal_information(code: str):

    result = postal_index.loc[
        postal_index["postal_code"] == code
    ]

    if result.empty:
        raise HTTPException(
            status_code=404,
            detail="Postal code not found"
        )

    return records(result)[0]

@app.get("/anomalies")
def anomaly_list(
    limit: int = Query(20, ge=1, le=500),
    status: Literal[
        "Overpriced",
        "Underpriced",
        "Fair range"
    ] | None = None
):

    result = anomalies.copy()

    if status is not None:

        result = result.loc[
            result["price_status"] == status
        ]

    columns = [
        "listing_id",
        "district",
        "postal_code",
        "rent_eur",
        "fair_rent_eur",
        "price_deviation_percent",
        "price_status",
        "review_priority"
    ]

    return {
        "total": len(result),
        "listings": records(
            result[columns].head(limit)
        )
    }

# =====================================
# 7. FAIR PRICE PREDICTION
# =====================================

@app.post("/predict")
def predict(request: ApartmentRequest):

    geo = geographic_features(request)

    knowledge = knowledge_features(
        request, geo
    )

    features = {
        "area_m2_checked": request.area_m2,
        "rooms": request.rooms,
        **geo,
        **knowledge,

        "mentions_balcony": int(request.balcony),
        "mentions_terrace": int(request.terrace),
        "mentions_garden": int(request.garden),
        "mentions_new_build": int(request.new_build),
        "mentions_furnishing": int(request.furnished),
        "mentions_time_limit": int(request.time_limit),
        "mentions_rent_incentive": int(
            request.rent_incentive
        ),
        "flag_temporary": int(request.temporary)
    }

    X = pd.DataFrame(
        [features],
        columns=metadata["features"]
    )

    fair_price = float(
        model.predict(X)[0]
    )

    if not math.isfinite(fair_price) or fair_price <= 0:
        raise HTTPException(
            status_code=500,
            detail="Invalid model prediction"
        )

    lower = max(
        0,
        fair_price * (
            1 + valuation["relative_interval_lower"]
        )
    )

    upper = fair_price * (
        1 + valuation["relative_interval_upper"]
    )

    advertised = request.advertised_rent_eur

    deviation = None
    deviation_percent = None
    zscore = None
    status = "Not assessed"

    if advertised is not None:

        deviation = advertised - fair_price

        deviation_percent = (
            deviation / fair_price * 100
        )

        zscore = (
            deviation
            - valuation["residual_mean_eur"]
        ) / valuation["residual_std_eur"]

        if advertised < lower:
            status = "Underpriced"

        elif advertised > upper:
            status = "Overpriced"

        else:
            status = "Fair range"

    district_data = district_index.loc[
        district_index["district"]
        == geo["district"]
    ]

    postal_data = postal_index.loc[
        postal_index["postal_code"]
        == geo["postal_code"]
    ]

    warnings = [
        "Advertised rent estimate, not legal rent assessment.",
        "Model trained on postal-code centroids.",
        "Most training listings have unknown rent type.",
        "Price anomalies do not prove fraud."
    ]

    if request.postal_code is None:
        warnings.append(
            "Postal code inferred from nearest known centroid."
        )

    if geo["input_district"] != geo["district"]:
        warnings.append(
            "Input district differs from model centroid district."
        )

    return {
        "model": metadata["model"],

        "valuation": {
            "fair_rent_eur": round(fair_price, 2),
            "fair_rent_per_m2": round(
                fair_price / request.area_m2, 2
            ),
            "advertised_rent_eur": advertised,
            "expected_lower_eur": round(lower, 2),
            "expected_upper_eur": round(upper, 2),
            "deviation_eur": (
                round(deviation, 2)
                if deviation is not None else None
            ),
            "deviation_percent": (
                round(deviation_percent, 2)
                if deviation_percent is not None
                else None
            ),
            "residual_zscore": (
                round(zscore, 3)
                if zscore is not None else None
            ),
            "price_status": status,
            "price_review_required": status in [
                "Overpriced", "Underpriced"
            ]
        },

        "location": {
            "input_latitude": request.latitude,
            "input_longitude": request.longitude,
            **geo
        },

        "knowledge_engine": knowledge,

        "district_market": (
            records(district_data)[0]
            if not district_data.empty else None
        ),

        "postal_market": (
            records(postal_data)[0]
            if not postal_data.empty else None
        ),

        "uncertainty": {
            "test_mae_eur": metrics["mae"],
            "test_rmse_eur": metrics["rmse"],
            "test_r2": metrics["r2"],
            "residual_std_eur":
                valuation["residual_std_eur"],
            "empirical_test_coverage_percent":
                valuation["test_interval_coverage_percent"]
        },

        "warnings": warnings
    }
