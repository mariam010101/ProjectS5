from pathlib import Path
import json
import pandas as pd
import numpy as np

from rdflib import Graph, Namespace, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD

ROOT = Path(__file__).resolve().parents[1]

OUT = ROOT / "ontology"
REPORTS = ROOT / "reports/ontology"
FEATURES = ROOT / "data/features"

OUT.mkdir(exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    FEATURES / "listings_geo_features.csv",
    dtype={"postal_code": str}
)

# Knowledge engineering rules

def classify(values, first, second, labels):
    return np.select(
        [
            values.isna(),
            values <= first,
            values <= second
        ],
        ["Unknown", labels[0], labels[1]],
        default=labels[2]
    )

df["metro_accessibility"] = classify(
    df["distance_to_metro_km"],
    0.5, 1.0,
    ["High", "Medium", "Low"]
)

df["university_proximity"] = classify(
    df["distance_to_university_km"],
    1.0, 3.0,
    ["Near", "Medium", "Far"]
)

df["centrality"] = classify(
    df["distance_to_center_km"],
    3.0, 8.0,
    ["Central", "Intermediate", "Peripheral"]
)

df["apartment_size_category"] = np.select(
    [
        df["area_m2_checked"].isna(),
        df["area_m2_checked"] < 40,
        df["area_m2_checked"] <= 80
    ],
    ["Unknown", "Small", "Medium"],
    default="Large"
)

df["wbs_review_required"] = (
    df["wbs_title_evidence"] == "mentioned_review"
)

# RDF / OWL ontology

EX = Namespace("https://example.org/berlin-rental#")

g = Graph()

g.bind("rental", EX)
g.bind("owl", OWL)
g.bind("rdfs", RDFS)
g.bind("xsd", XSD)

g.add((EX.Ontology, RDF.type, OWL.Ontology))

classes = [
    "RentalProperty",
    "Apartment",
    "Location",
    "District",
    "PostalArea",
    "Accessibility",
    "MetroAccessibility",
    "UniversityProximity",
    "Centrality",
    "ApartmentSize"
]

for name in classes:
    g.add((EX[name], RDF.type, OWL.Class))
    g.add((EX[name], RDFS.label, Literal(name)))

for child, parent in [
    ("Apartment", "RentalProperty"),
    ("District", "Location"),
    ("PostalArea", "Location"),
    ("MetroAccessibility", "Accessibility"),
    ("UniversityProximity", "Accessibility"),
    ("Centrality", "Accessibility")
]:
    g.add((
        EX[child],
        RDFS.subClassOf,
        EX[parent]
    ))

object_properties = {
    "locatedInDistrict": "District",
    "locatedInPostalArea": "PostalArea",
    "hasMetroAccessibility": "MetroAccessibility",
    "hasUniversityProximity": "UniversityProximity",
    "hasCentrality": "Centrality",
    "hasApartmentSize": "ApartmentSize"
}

for prop, target in object_properties.items():
    g.add((EX[prop], RDF.type, OWL.ObjectProperty))
    g.add((EX[prop], RDFS.domain, EX.RentalProperty))
    g.add((EX[prop], RDFS.range, EX[target]))

data_properties = {
    "advertisedRentEUR": XSD.double,
    "areaM2": XSD.double,
    "rooms": XSD.double,
    "latitude": XSD.double,
    "longitude": XSD.double,
    "distanceToMetroKm": XSD.double,
    "distanceToUniversityKm": XSD.double,
    "distanceToCenterKm": XSD.double,
    "geoPrecision": XSD.string,
    "rentType": XSD.string,
    "wbsReviewRequired": XSD.boolean
}

for prop, datatype in data_properties.items():
    g.add((EX[prop], RDF.type, OWL.DatatypeProperty))
    g.add((EX[prop], RDFS.domain, EX.RentalProperty))
    g.add((EX[prop], RDFS.range, datatype))

# Save ontology schema separately

g.serialize(
    destination=str(OUT / "rental_schema.ttl"),
    format="turtle"
)

def individual(prefix, value, cls):
    identifier = str(value).replace(" ", "_")
    uri = EX[f"{prefix}_{identifier}"]

    g.add((uri, RDF.type, EX[cls]))
    g.add((uri, RDFS.label, Literal(str(value))))

    return uri

# Populate ontology with actual rental listings

for _, row in df.iterrows():
    apartment = EX[f"Apartment_{row['listing_id']}"]

    g.add((apartment, RDF.type, EX.Apartment))

    relations = [
        ("locatedInDistrict", "district",
         "District", "District"),
        ("locatedInPostalArea", "postal_code",
         "Postal", "PostalArea"),
        ("hasMetroAccessibility", "metro_accessibility",
         "Metro", "MetroAccessibility"),
        ("hasUniversityProximity", "university_proximity",
         "University", "UniversityProximity"),
        ("hasCentrality", "centrality",
         "Center", "Centrality"),
        ("hasApartmentSize", "apartment_size_category",
         "Size", "ApartmentSize")
    ]

    for prop, column, prefix, cls in relations:
        if pd.notna(row[column]):
            target = individual(
                prefix, row[column], cls
            )
            g.add((apartment, EX[prop], target))

    numeric = {
        "advertisedRentEUR": "rent_eur",
        "areaM2": "area_m2_checked",
        "rooms": "rooms",
        "latitude": "latitude",
        "longitude": "longitude",
        "distanceToMetroKm": "distance_to_metro_km",
        "distanceToUniversityKm":
            "distance_to_university_km",
        "distanceToCenterKm": "distance_to_center_km"
    }

    for prop, column in numeric.items():
        if pd.notna(row[column]):
            g.add((
                apartment,
                EX[prop],
                Literal(
                    float(row[column]),
                    datatype=XSD.double
                )
            ))

    for prop, column in [
        ("geoPrecision", "geo_precision"),
        ("rentType", "rent_type_checked")
    ]:
        g.add((
            apartment,
            EX[prop],
            Literal(str(row[column]))
        ))

    g.add((
        apartment,
        EX.wbsReviewRequired,
        Literal(bool(row["wbs_review_required"]))
    ))

g.serialize(
    destination=str(OUT / "berlin_rental_knowledge.ttl"),
    format="turtle"
)

g.serialize(
    destination=str(OUT / "berlin_rental_knowledge.owl"),
    format="xml"
)

df.to_csv(
    FEATURES / "listings_knowledge_features.csv",
    index=False
)

# Validation

apartments = set(
    g.subjects(RDF.type, EX.Apartment)
)

assert len(apartments) == len(df), (
    "Apartment count mismatch"
)

summary = {
    "listings": len(df),
    "columns": len(df.columns),
    "ontology_classes": len(classes),
    "object_properties": len(object_properties),
    "data_properties": len(data_properties),
    "rdf_triples": len(g),
    "apartment_individuals": len(apartments),
    "wbs_review_required": int(
        df["wbs_review_required"].sum()
    )
}

(REPORTS / "ontology_summary.json").write_text(
    json.dumps(summary, indent=2)
)

print(json.dumps(summary, indent=2))

for column in [
    "metro_accessibility",
    "university_proximity",
    "centrality",
    "apartment_size_category"
]:
    print("\n", column.upper())
    print(df[column].value_counts())

print("\nONTOLOGY COMPLETED")
