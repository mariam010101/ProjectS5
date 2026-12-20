from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.compose import (
    ColumnTransformer,
    TransformedTargetRegressor
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler
)
from sklearn.impute import SimpleImputer
from sklearn.model_selection import (
    GroupShuffleSplit,
    GroupKFold,
    cross_validate,
    cross_val_predict
)
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import (
    LinearRegression,
    Ridge
)
from sklearn.ensemble import (
    RandomForestRegressor,
    ExtraTreesRegressor,
    GradientBoostingRegressor
)
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    mean_absolute_percentage_error,
    r2_score
)
from sklearn.inspection import permutation_importance
from catboost import CatBoostRegressor

ROOT = Path(__file__).resolve().parents[1]

MODELS = ROOT / "models"
REPORTS = ROOT / "reports/ml"
METRICS = ROOT / "reports/metrics"
FIGURES = ROOT / "reports/figures/ml"

for folder in [MODELS, REPORTS, METRICS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)

SEED = 42
sns.set_theme(style="whitegrid")

# =====================================
# 1. LOAD DATA
# =====================================

df = pd.read_csv(
    ROOT / "data/features/listings_knowledge_features.csv",
    dtype={"postal_code": str}
)

print("Original dataset:", df.shape)

# =====================================
# 2. DEFINE MARKET SCOPE
# =====================================

wbs_mask = df["wbs_review_required"].eq(True)

df.loc[wbs_mask].to_csv(
    REPORTS / "wbs_review_listings.csv",
    index=False
)

work = df.loc[~wbs_mask].copy()

work = work[
    work["rent_eur"].gt(0)
    & work["area_m2_checked"].gt(0)
].reset_index(drop=True)

print("WBS review excluded:", int(wbs_mask.sum()))
print("Modeling dataset:", work.shape)

# =====================================
# 3. FEATURE SELECTION
# =====================================

numeric_features = [
    "area_m2_checked",
    "rooms",
    "latitude",
    "longitude",
    "distance_to_metro_km",
    "distance_to_university_km",
    "distance_to_center_km",
    "metro_count_1km",
    "university_object_count_2km"
]

categorical_features = [
    "district",
    "postal_code",
    "metro_accessibility",
    "university_proximity",
    "centrality",
    "apartment_size_category",
    "wbs_title_evidence"
]

boolean_features = [
    "mentions_balcony",
    "mentions_terrace",
    "mentions_garden",
    "mentions_new_build",
    "mentions_furnishing",
    "mentions_time_limit",
    "mentions_rent_incentive",
    "flag_temporary"
]

features = (
    numeric_features
    + categorical_features
    + boolean_features
)

target = "rent_eur"

X = work[features].copy()
y = work[target].astype(float)
groups = work["split_group_id"]

for column in boolean_features:
    X[column] = X[column].astype(int)

assert groups.notna().all()
assert target not in features
assert not any(
    "price_per_m2" in f for f in features
)

print("Selected features:", len(features))

# =====================================
# 4. GROUP-BASED TRAIN/TEST SPLIT
# =====================================

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.20,
    random_state=SEED
)

train_idx, test_idx = next(
    splitter.split(X, y, groups)
)

X_train = X.iloc[train_idx]
X_test = X.iloc[test_idx]

y_train = y.iloc[train_idx]
y_test = y.iloc[test_idx]

groups_train = groups.iloc[train_idx]
groups_test = groups.iloc[test_idx]

assert not (
    set(groups_train) & set(groups_test)
)

print("Training rows:", len(X_train))
print("Testing rows:", len(X_test))
print("Group leakage: 0")

split_report = work[
    ["listing_id", "split_group_id"]
].copy()

split_report["split"] = "train"
split_report.loc[test_idx, "split"] = "test"

split_report.to_csv(
    REPORTS / "train_test_split.csv",
    index=False
)

# =====================================
# 5. PREPROCESSING
# =====================================

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])

categorical_pipeline = Pipeline([
    (
        "imputer",
        SimpleImputer(strategy="most_frequent")
    ),
    (
        "encoder",
        OneHotEncoder(
            handle_unknown="ignore",
            sparse_output=False
        )
    )
])

boolean_pipeline = Pipeline([
    (
        "imputer",
        SimpleImputer(strategy="most_frequent")
    )
])

def make_preprocessor():
    return ColumnTransformer([
        ("numeric", numeric_pipeline, numeric_features),
        (
            "categorical",
            categorical_pipeline,
            categorical_features
        ),
        ("boolean", boolean_pipeline, boolean_features)
    ])

# =====================================
# 6. DEFINE MODELS
# =====================================

estimators = {
    "Dummy": DummyRegressor(strategy="median"),

    "LinearRegression": LinearRegression(),

    "Ridge": Ridge(alpha=10.0),

    "RandomForest": RandomForestRegressor(
        n_estimators=300,
        min_samples_leaf=3,
        random_state=SEED,
        n_jobs=-1
    ),

    "ExtraTrees": ExtraTreesRegressor(
        n_estimators=300,
        min_samples_leaf=3,
        random_state=SEED,
        n_jobs=-1
    ),

    "GradientBoosting": GradientBoostingRegressor(
        n_estimators=250,
        learning_rate=0.04,
        max_depth=3,
        loss="huber",
        random_state=SEED
    ),

    "CatBoost": CatBoostRegressor(
        iterations=500,
        depth=6,
        learning_rate=0.04,
        loss_function="RMSE",
        random_seed=SEED,
        verbose=False,
        allow_writing_files=False,
        thread_count=4
    )
}

def make_model(name, estimator):
    pipeline = Pipeline([
        ("preprocessor", make_preprocessor()),
        ("regressor", estimator)
    ])

    if name == "Dummy":
        return pipeline

    return TransformedTargetRegressor(
        regressor=pipeline,
        func=np.log1p,
        inverse_func=np.expm1
    )

cv = GroupKFold(n_splits=5)

scoring = {
    "mae": "neg_mean_absolute_error",
    "rmse": "neg_root_mean_squared_error",
    "r2": "r2"
}

results = []
candidate_models = {}

# =====================================
# 7. CROSS-VALIDATION
# =====================================

for name, estimator in estimators.items():

    start = time.time()

    print("\n" + "=" * 55)
    print("TRAINING:", name)

    model = make_model(name, estimator)

    scores = cross_validate(
        model,
        X_train,
        y_train,
        groups=groups_train,
        cv=cv,
        scoring=scoring,
        n_jobs=1,
        error_score="raise"
    )

    result = {
        "model": name,
        "cv_mae": float(-scores["test_mae"].mean()),
        "cv_mae_std": float(scores["test_mae"].std()),
        "cv_rmse": float(-scores["test_rmse"].mean()),
        "cv_r2": float(scores["test_r2"].mean()),
        "seconds": round(time.time() - start, 2)
    }

    results.append(result)
    candidate_models[name] = model

    print(json.dumps(result, indent=2))

comparison = pd.DataFrame(results).sort_values(
    "cv_mae"
).reset_index(drop=True)

comparison.to_csv(
    METRICS / "model_comparison.csv",
    index=False
)

best_name = comparison.iloc[0]["model"]
best_model = candidate_models[best_name]

print("\nBEST MODEL BY CV MAE:", best_name)

# =====================================
# 8. OUT-OF-FOLD PREDICTIONS
# =====================================

oof_predictions = cross_val_predict(
    best_model,
    X_train,
    y_train,
    groups=groups_train,
    cv=cv,
    n_jobs=1
)

oof = work.iloc[train_idx][[
    "listing_id",
    "district",
    "postal_code",
    "rent_eur"
]].copy()

oof["predicted_rent_eur"] = oof_predictions

oof["residual_eur"] = (
    oof["rent_eur"] - oof["predicted_rent_eur"]
)

oof.to_csv(
    REPORTS / "out_of_fold_predictions.csv",
    index=False
)

# =====================================
# 9. FINAL TEST EVALUATION
# =====================================

best_model.fit(X_train, y_train)

pred = best_model.predict(X_test)

test_metrics = {
    "best_model": best_name,
    "target": "advertised_monthly_rent_eur",
    "total_original_rows": len(df),
    "modeling_rows": len(work),
    "training_rows": len(X_train),
    "testing_rows": len(X_test),
    "features": len(features),
    "mae": float(mean_absolute_error(y_test, pred)),
    "rmse": float(
        np.sqrt(mean_squared_error(y_test, pred))
    ),
    "r2": float(r2_score(y_test, pred)),
    "median_absolute_error": float(
        median_absolute_error(y_test, pred)
    ),
    "mape_percent": float(
        mean_absolute_percentage_error(y_test, pred) * 100
    )
}

(METRICS / "best_model_metrics.json").write_text(
    json.dumps(test_metrics, indent=2)
)

joblib.dump(
    best_model,
    MODELS / "best_rent_model.joblib"
)

predictions = work.iloc[test_idx][[
    "listing_id",
    "district",
    "postal_code",
    "rent_eur"
]].copy()

predictions["predicted_rent_eur"] = pred

predictions["residual_eur"] = (
    predictions["rent_eur"]
    - predictions["predicted_rent_eur"]
)

predictions["absolute_error_eur"] = (
    predictions["residual_eur"].abs()
)

predictions.to_csv(
    REPORTS / "test_predictions.csv",
    index=False
)

metadata = {
    "model": best_name,
    "target": target,
    "target_definition": "Advertised monthly rent in EUR",
    "numeric_features": numeric_features,
    "categorical_features": categorical_features,
    "boolean_features": boolean_features,
    "features": features,
    "random_state": SEED,
    "geolocation_precision": "postal_code",
    "market_scope": "WBS title review excluded",
    "rent_type_limitation": "Mostly unknown"
}

(MODELS / "model_metadata.json").write_text(
    json.dumps(metadata, indent=2)
)

# =====================================
# 10. VISUAL EVIDENCE
# =====================================

def save_figure(name):
    plt.tight_layout()
    plt.savefig(
        FIGURES / name,
        dpi=180,
        bbox_inches="tight"
    )
    plt.close()

# Figure 1: MAE comparison

plt.figure(figsize=(10, 5))

plt.barh(
    comparison["model"],
    comparison["cv_mae"],
    xerr=comparison["cv_mae_std"],
    capsize=4
)

plt.gca().invert_yaxis()
plt.xlabel("Cross-validation MAE (EUR)")
plt.title("Model Comparison - Lower MAE is Better")

save_figure("01_model_comparison_mae.png")

# Figure 2: RMSE comparison

plt.figure(figsize=(10, 5))

sns.barplot(
    data=comparison,
    x="cv_rmse",
    y="model"
)

plt.xlabel("Cross-validation RMSE (EUR)")
plt.title("Model Comparison - RMSE")

save_figure("02_model_comparison_rmse.png")

# Figure 3: R2 comparison

plt.figure(figsize=(10, 5))

sns.barplot(
    data=comparison,
    x="cv_r2",
    y="model"
)

plt.axvline(0, linestyle="--")
plt.xlabel("Cross-validation R-squared")
plt.title("Model Comparison - R2")

save_figure("03_model_comparison_r2.png")

# Figure 4: Actual vs predicted

plt.figure(figsize=(8, 7))

plt.scatter(
    y_test,
    pred,
    alpha=0.55
)

low = min(y_test.min(), pred.min())
high = max(y_test.max(), pred.max())

plt.plot(
    [low, high],
    [low, high],
    linestyle="--"
)

plt.xlabel("Actual Rent (EUR)")
plt.ylabel("Predicted Rent (EUR)")
plt.title(f"Actual vs Predicted - {best_name}")

save_figure("04_actual_vs_predicted.png")

# Figure 5: Residual distribution

plt.figure(figsize=(9, 5))

sns.histplot(
    predictions["residual_eur"],
    bins=40,
    kde=True
)

plt.axvline(0, linestyle="--")
plt.xlabel("Actual - Predicted Rent (EUR)")
plt.title("Test Residual Distribution")

save_figure("05_residual_distribution.png")

# Figure 6: Residuals vs predicted

plt.figure(figsize=(9, 5))

plt.scatter(
    pred,
    predictions["residual_eur"],
    alpha=0.55
)

plt.axhline(0, linestyle="--")
plt.xlabel("Predicted Rent (EUR)")
plt.ylabel("Residual (EUR)")
plt.title("Residuals vs Predicted Rent")

save_figure("06_residuals_vs_predicted.png")

# Figure 7: Absolute error by district

plt.figure(figsize=(11, 7))

sns.boxplot(
    data=predictions,
    x="absolute_error_eur",
    y="district"
)

plt.xlabel("Absolute Error (EUR)")
plt.title("Prediction Error by District")

save_figure("07_error_by_district.png")

# Figure 8: Permutation importance

importance = permutation_importance(
    best_model,
    X_test,
    y_test,
    scoring="neg_mean_absolute_error",
    n_repeats=8,
    random_state=SEED,
    n_jobs=1
)

importance_df = pd.DataFrame({
    "feature": features,
    "importance": importance.importances_mean,
    "std": importance.importances_std
}).sort_values(
    "importance",
    ascending=False
)

importance_df.to_csv(
    METRICS / "feature_importance.csv",
    index=False
)

plt.figure(figsize=(11, 8))

sns.barplot(
    data=importance_df.head(15),
    x="importance",
    y="feature"
)

plt.xlabel("Increase in MAE after permutation (EUR)")
plt.title("Top 15 Feature Importances")

save_figure("08_feature_importance.png")

# Figure 9: Train/test distribution

plt.figure(figsize=(10, 5))

sns.kdeplot(
    y_train,
    label="Train",
    fill=True,
    alpha=0.25
)

sns.kdeplot(
    y_test,
    label="Test",
    fill=True,
    alpha=0.25
)

plt.legend()
plt.xlabel("Advertised Rent (EUR)")
plt.title("Train vs Test Rent Distribution")

save_figure("09_train_test_distribution.png")

# Figure 10: Actual/predicted distribution

plt.figure(figsize=(10, 5))

sns.kdeplot(
    y_test,
    label="Actual",
    fill=True,
    alpha=0.25
)

sns.kdeplot(
    pred,
    label="Predicted",
    fill=True,
    alpha=0.25
)

plt.legend()
plt.xlabel("Rent (EUR)")
plt.title("Actual vs Predicted Rent Distribution")

save_figure("10_prediction_distribution.png")

# =====================================
# 11. FINAL REPORT
# =====================================

print("\n" + "=" * 55)
print("MODEL COMPARISON")
print(comparison.round(4).to_string(index=False))

print("\nBEST MODEL TEST METRICS")
print(json.dumps(test_metrics, indent=2))

print("\nTOP 10 FEATURES")
print(
    importance_df.head(10)
    .round(4)
    .to_string(index=False)
)

print("\nSaved model:", MODELS / "best_rent_model.joblib")
print("Saved figures:", len(list(FIGURES.glob("*.png"))))
print("\nMACHINE LEARNING COMPLETED")
