import requests
import json
from pathlib import Path
from datetime import datetime, timezone

BASE = "http://127.0.0.1:8001"

results = []


def check(name, method, endpoint,
          expected=200, payload=None, validate=None):

    try:

        response = requests.request(
            method,
            BASE + endpoint,
            json=payload,
            timeout=60
        )

        assert response.status_code == expected, (
            f"Expected {expected}, "
            f"received {response.status_code}: "
            f"{response.text[:200]}"
        )

        if validate:
            assert validate(response.json()), (
                "Response validation failed"
            )

        result = {
            "test": name,
            "endpoint": endpoint,
            "status": "PASSED",
            "http_code": response.status_code,
            "response_ms": round(
                response.elapsed.total_seconds() * 1000, 2
            )
        }

    except Exception as error:

        result = {
            "test": name,
            "endpoint": endpoint,
            "status": "FAILED",
            "error": str(error)
        }

    results.append(result)

    print(f'{result["status"]:7} | {name}')

    if result["status"] == "FAILED":
        print(result["error"])


check("API availability", "GET", "/")

check(
    "Health check", "GET", "/health",
    validate=lambda x: x["model_loaded"] is True
)

check("Model metadata", "GET", "/model")

check(
    "Market statistics", "GET", "/market",
    validate=lambda x: x["district_count"] == 12
)

check("District index", "GET", "/districts")

check("Mitte statistics", "GET", "/districts/Mitte")

check(
    "Unknown district", "GET",
    "/districts/UnknownDistrict",
    expected=404
)

check("Postal index", "GET", "/postal/10115")

check("Anomaly review queue", "GET", "/anomalies?limit=10")

check(
    "Overpriced listings", "GET",
    "/anomalies?limit=10&status=Overpriced"
)

property_data = {
    "latitude": 52.5200,
    "longitude": 13.4050,
    "area_m2": 65,
    "rooms": 2,
    "advertised_rent_eur": 1800,
    "balcony": True
}


def valid_prediction(data):

    v = data["valuation"]

    return (
        v["fair_rent_eur"] > 0
        and v["expected_lower_eur"]
        <= v["fair_rent_eur"]
        <= v["expected_upper_eur"]
    )


check(
    "Valid apartment valuation",
    "POST", "/predict",
    payload=property_data,
    validate=valid_prediction
)

check(
    "Valuation without asking rent",
    "POST", "/predict",
    payload={
        **property_data,
        "advertised_rent_eur": None
    },
    validate=valid_prediction
)

check(
    "Reject negative apartment area",
    "POST", "/predict",
    expected=422,
    payload={
        **property_data,
        "area_m2": -50
    }
)

check(
    "Reject invalid latitude",
    "POST", "/predict",
    expected=422,
    payload={
        **property_data,
        "latitude": 100
    }
)

check(
    "Reject negative asking rent",
    "POST", "/predict",
    expected=422,
    payload={
        **property_data,
        "advertised_rent_eur": -100
    }
)

passed = sum(
    r["status"] == "PASSED" for r in results
)

summary = {
    "tested_at": datetime.now(timezone.utc).isoformat(),
    "total_tests": len(results),
    "passed": passed,
    "failed": len(results) - passed,
    "success_rate_percent": round(
        passed / len(results) * 100, 2
    ),
    "results": results
}

output = Path("reports/testing")
output.mkdir(parents=True, exist_ok=True)

(output / "api_test_results.json").write_text(
    json.dumps(summary, indent=2)
)

print("\n" + "=" * 50)
print(f"TOTAL:  {len(results)}")
print(f"PASSED: {passed}")
print(f"FAILED: {len(results) - passed}")
print("=" * 50)

raise SystemExit(0 if passed == len(results) else 1)
