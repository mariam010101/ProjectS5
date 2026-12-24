[README (1).md](https://github.com/user-attachments/files/36611274/README.1.md)
# Berlin Living — Rental Fair-Price Estimator

**Algorithmic Rental Housing Market Fair-Price Estimator**  
Academic group project · Berlin, Germany

Group Members · Mariam Ghevondyan and Maria Danielyan

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![ML](https://img.shields.io/badge/ML-CatBoost-DAA520)
![Status](https://img.shields.io/badge/Status-Academic%20implementation%20complete-2E7D32)


Google Colab : [click here] (https://colab.research.google.com/drive/1EcQbp70G00Cg9YU5YsaI0yu_jZ5KMm72?usp=sharing)


## Project overview

Berlin Living is a rental market intelligence application combining automated web scraping, statistical analysis, machine learning, geographical enrichment, and ontology-based knowledge representation.

The system estimates advertised monthly rental prices using property characteristics and location, provides neighborhood-level price statistics, and flags unusual advertisements for further investigation. Its purpose is to improve rental market transparency and support informed decisions by tenants, property owners, and researchers.

The study focuses on Berlin, Germany. The data were collected from Immosuchmaschine.de rather than obtained from a pre-existing Kaggle dataset.

## Objectives and key features

- Collect rental advertisements automatically and maintain a structured inventory.
- Clean, validate, classify, and deduplicate property records.
- Analyze rental distributions, standard deviations, correlations, and statistical outliers.
- Enrich listings with geographical proximity to metro stations, universities, and Alexanderplatz.
- Represent municipal real estate knowledge using an RDF/OWL ontology and rule-based features.
- Calculate district and postal-code rental price indices.
- Compare regression models and estimate market-based rental prices.
- Flag potentially overpriced, underpriced, or otherwise unusual listings.
- Expose valuation results and market statistics through a REST API and interactive dashboard.
- Support scheduled weekly data collection, inventory maintenance, model retraining, and review queues.

## System architecture

```mermaid
flowchart TD
    A[Rental listings] --> B[Web collection and HTML parsing]
    B --> C[Validation and preprocessing]
    C --> D[Geospatial enrichment]
    D --> E[Ontology and semantic features]
    E --> F[Market indices]
    E --> G[Model training and evaluation]
    G --> H[Fair-price estimation and anomaly detection]
    F --> I[FastAPI REST service]
    H --> I
    I --> J[Streamlit dashboard]
    K[Weekly scheduler] --> B
    H --> L[Review queue]
    K --> M[Inventory, snapshots and logs]
```

## Dataset and preprocessing

The project initially collected **2,000 unique rental listing IDs across 200 pages**, with 19 original variables and 73 distinct locality labels. The first integrated preparation run retained 1,689 listings (84.45%). A later published refresh produced 1,669 prepared listings and 1,628 modeling records.

The results below refer to the saved application snapshot published on **19 December 2026 (UTC)**, unless marked as initial results.

| Stage | Listings |
| --- | ---: |
| Initial web collection | 2,000 |
| Initial candidate sample after category and validity filtering | 1,703 |
| Initial sample after duplicate and price review | 1,699 |
| First integrated preparation output | 1,689 |
| Later published preparation output | 1,669 |
| Final modeling and market analysis sample (later snapshot) | 1,628 |

```mermaid
flowchart LR
    A["Initial collection: 2,000"] --> B["Initial candidates: 1,703"]
    B --> C["Duplicate and price review: 1,699"]
    C --> D["First prepared dataset: 1,689"]
    D -. "Later weekly refresh; not a direct row-by-row filter" .-> E["Published prepared dataset: 1,669"]
    E --> F["Modeling sample: 1,628"]
    E --> G["WBS review: 41"]
```

Key attributes include advertised rent, living area, number of rooms, postal code, locality, property descriptions, geographical features, and the original listing source.

### Data quality assessment

The preprocessing pipeline handles missing values, inconsistent numerical fields, potential duplicate properties, apartment exchange offers, shared accommodation, ambiguous advertisements, and rental price terminology. Original records and exclusion reasons are preserved for reproducibility.

Statistical outliers were investigated using the interquartile range (IQR):

- `IQR = Q3 - Q1`
- `Lower bound = Q1 - 1.5 × IQR`
- `Upper bound = Q3 + 1.5 × IQR`

Two unverified living areas (50,981 m² and 8,893 m²) were identified in the original dataset. After checking the source HTML, the working values were marked missing rather than replaced with guessed figures.

| Initial area statistic | Before correction | After correction |
| --- | ---: | ---: |
| Mean (m²) | 99.31 | 69.44 |
| Median (m²) | 62.00 | 62.00 |
| Standard deviation (m²) | 1,155.84 | 35.56 |
| Maximum (m²) | 50,981 | 350 |

Valid market outliers were not automatically deleted.

### Exploratory data analysis

![Monthly rental price distribution](reports/figures/01_distribution_rent_eur.png)

*Monthly rental price distribution from the project's saved EDA output.*

![Correlation heatmap](reports/figures/06_correlation_heatmap.png)

*Correlation analysis of numerical property characteristics, generated by the project.*

## Geospatial analysis and knowledge engineering

The published snapshot contains:

| Indicator | Value |
| --- | ---: |
| Prepared listings geocoded | 1,669 |
| Geocoding coverage | 100% |
| Districts | 12 |
| Postal codes geocoded | 183 |
| Metro points | 178 |
| University objects | 122 |
| Ontology classes | 10 |
| Object properties | 6 |
| Data properties | 11 |
| Base rental ontology RDF triples | 30,534 |

The system uses postal-code centroids, district boundaries, and projected straight-line distances. Semantic features describe apartment size, centrality, metro accessibility, university proximity, and property attributes. Coordinates approximate location at postal-code level and should not be interpreted as precise building coordinates.

The ontology is stored in `ontology/` as Turtle and OWL files.

## Market analysis

District and postal-code price indices include rental price medians, prices per square meter, sample counts, and dispersion statistics. Small groups are flagged to avoid overstating the reliability of local comparisons.

| Published market indicator | Value |
| --- | ---: |
| Listings in market analysis | 1,628 |
| Median advertised monthly rent | €1,236 |
| Median advertised rent per m² | €20.31 |
| Monthly rent standard deviation | €852.72 |
| Postal codes in market sample | 182 |
| Postal codes with at least 10 listings | 55 |

![Rental prices by district](reports/figures/market/01_district_price_per_m2.png)

*District-level comparison of advertised rental prices per square meter.*

## Machine learning

Seven regression approaches were compared using 24 numerical, geographical, categorical, and property-related features. Group-based train/test splitting and five-fold GroupKFold cross-validation reduce the risk of leakage between potentially duplicate properties. Target-derived features such as price per square meter are not used to predict the same advertised rent.

The saved model was selected by the lowest cross-validation mean absolute error (MAE).

| Model | CV MAE (€) |
| --- | ---: |
| **CatBoost** | **260.34** |
| Gradient Boosting | 262.28 |
| Random Forest | 266.37 |
| Extra Trees | 267.77 |
| Ridge Regression | 268.92 |
| Linear Regression | 284.63 |
| Dummy baseline | 518.09 |

![Cross-validation model comparison](reports/figures/ml/01_model_comparison_mae.png)

*Mean absolute error comparison; lower is better.*

### Selected model: CatBoost

| Held-out test metric | Result |
| --- | ---: |
| Training observations | 1,301 |
| Test observations | 327 |
| Mean Absolute Error (MAE) | €261.05 |
| Root Mean Squared Error (RMSE) | €407.64 |
| R² | 0.7725 |
| Median absolute error | €168.59 |
| Mean absolute percentage error (MAPE) | 19.19% |

![Actual versus predicted rental prices](reports/figures/ml/04_actual_vs_predicted.png)

*Held-out prediction results from the saved ML evaluation.*

The trained model is stored in `models/best_rent_model.joblib`, with its feature definitions in `models/model_metadata.json`. The results quantify performance on the collected sample rather than guaranteeing accuracy for every Berlin apartment.

## Fair-price estimation and anomaly detection

The predicted advertised monthly rent is compared with the asking rent using an empirical expected price range calibrated from out-of-fold relative prediction errors. The system reports price deviations, residual z-scores, and price status. Isolation Forest provides an additional anomaly signal.

```mermaid
pie showData
    title Published valuation results (1,628 listings)
    "Within expected range" : 1464
    "Potentially overpriced" : 86
    "Potentially underpriced" : 78
```

| Indicator | Result |
| --- | ---: |
| Within expected range | 1,464 (89.93%) |
| Potentially overpriced | 86 (5.28%) |
| Potentially underpriced | 78 (4.79%) |
| Isolation Forest anomalies | 90 |
| Listings in review queue | 230 |
| Empirical test interval coverage | 89.60% |

Anomaly signals can overlap and are not evidence of fraud or unlawful pricing.

## Application and REST API

The Streamlit dashboard contains seven sections:

- Market Overview
- Rental Price Estimator
- Neighborhood Analysis
- Machine Learning
- Anomaly Detection
- Knowledge Engineering
- Automation & History

The FastAPI service returns market statistics, valuation assessments, geographical features, uncertainty information, and review indicators.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Service availability |
| GET | `/model` | Model metadata |
| GET | `/market` | Berlin market statistics |
| GET | `/districts` | District-level price indices |
| GET | `/districts/{name}` | Statistics for a district |
| GET | `/postal/{code}` | Postal-code statistics |
| GET | `/anomalies` | Filterable review queue |
| POST | `/predict` | Rental price estimation |

Example request body for `POST /predict`:

```json
{
  "latitude": 52.52,
  "longitude": 13.405,
  "area_m2": 65,
  "rooms": 2,
  "advertised_rent_eur": 1350
}
```

The saved API test report records **15 passed tests out of 15**, including endpoint availability, market statistics, prediction requests, and rejection of invalid input.

## Technologies

| Technology | Purpose |
| --- | --- |
| Python 3.12 | Core development |
| Requests, BeautifulSoup, lxml | Web scraping and HTML parsing |
| Pandas, NumPy, SciPy | Data preprocessing and statistics |
| Scikit-learn, CatBoost, Joblib | Machine learning, anomaly detection and model persistence |
| GeoPandas, OSMnx, pgeocode, Shapely | Geospatial data and calculations |
| RDFLib, RDF/OWL, Turtle | Knowledge representation |
| Matplotlib, Seaborn, Plotly, Folium | Charts, analysis and interactive maps |
| Jupyter Notebook | Statistical and ML experimentation |
| FastAPI, Uvicorn | REST API |
| Streamlit | User interface |
| Windows Task Scheduler / cron-compatible Python pipeline | Weekly orchestration |
| Git and GitHub | Version control and collaboration |

## Getting started

### Windows (recommended for the packaged release)

1. Install [Python 3.12 (64-bit)](https://www.python.org/downloads/) with the Python launcher.
2. Open the project directory in File Explorer.
3. Double-click `start.bat`. It creates the virtual environment, installs dependencies, starts the API and launches the dashboard.
4. Open [http://127.0.0.1:8501](http://127.0.0.1:8501) in your browser.

The packaged release includes the prepared data, trained model and reports, so an initial scrape or retraining is not required. Internet access is needed for dependency installation, online map tiles and address search. Keep the terminal open; press Ctrl+C to stop the application.

### Manual launch (macOS / Linux)

From the repository root, with the packaged model and data assets present:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8001
```

In a second terminal:

```bash
source .venv/bin/activate
python -m streamlit run dashboard/app.py --server.port 8501 --server.address 127.0.0.1
```

- Dashboard: [http://127.0.0.1:8501](http://127.0.0.1:8501)
- API documentation: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

The Windows launcher is supplied in the release; manual macOS/Linux commands are provided as an alternative and may require platform-specific dependency adjustments.

## Automation and orchestration

The weekly pipeline updates the listing inventory, distinguishes new, active, updated and missing listings, processes the new snapshot, rebuilds statistics and model artifacts, and updates the review queue. It keeps logs, history and backups and protects concurrent runs with a lock.

The Windows release implements weekly orchestration with **Windows Task Scheduler**, the Windows counterpart to the cron-based scheduling requirement.

| Script | Function |
| --- | --- |
| `install_scheduler.bat` | Register the weekly task for Monday at 09:00 local time |
| `update_now.bat` | Trigger an immediate update |
| `remove_scheduler.bat` | Disable the weekly task |
| `automation/run_weekly.py` | Run the guarded Python pipeline |

A published pipeline execution is recorded in the supplied reports. Enable live collection only after checking the source's applicable access and data-use terms. On POSIX systems the Python entry point can be scheduled with cron; a cron installation has not been verified in the Windows release.

## Repository structure

```text
rental-fair-price-estimator/
├── api/                  # FastAPI service
├── automation/           # Weekly updates and inventory management
├── dashboard/            # Streamlit application and maps
├── data/                 # Processed, prepared and geographical data
├── models/               # Trained model and model metadata
├── notebooks/            # Notebook analysis
├── ontology/             # Turtle and OWL knowledge base
├── parsers/              # Web collection and parsing
├── reports/              # EDA, ML, valuation and testing outputs
├── src/                  # Preprocessing, analysis and modeling
├── tests/                # API tests
├── requirements.txt
├── start.bat
├── launch_windows.py
└── README.md
```

## Project status

**Completed — Academic Group Project**

- [x] Project setup, data collection and HTML parsing
- [x] Statistical audit, classification, cleaning and deduplication
- [x] Geospatial enrichment and ontology development
- [x] Feature engineering and neighborhood price indices
- [x] Machine learning development and model evaluation
- [x] Fair-price estimation and anomaly detection
- [x] REST API and interactive user interface
- [x] Automated update pipeline and scheduled-task implementation
- [x] System integration and API testing
- [x] Jupyter Notebook analysis

## Team members

| Maria Danielyan | Mariam Ghevondyan |
| --- | --- |
| **Data Engineering and Machine Learning** | **Knowledge Engineering and Application Development** |
| Data collection and preprocessing | Geographical enrichment |
| Statistical analysis and neighborhood indices | Ontology and knowledge representation |
| Machine learning and model evaluation | Anomaly detection and fair-price estimation |
| REST API development | User interface development |
| Jupyter Notebook analysis | System integration |
| Scheduled data updates | Report and technical documentation |

Both members contribute to project planning, research, feature engineering, testing, and final presentation preparation.

## Limitations and ethical considerations

- The predicted target is **advertised monthly rent**, not a verified contracted rent or legally permitted rent.
- In the published preparation snapshot, 1,668 of 1,669 rental price types remain unknown. Cold and warm rents must not be assumed comparable.
- The original dataset is concentrated in one dominant listing source, introducing potential sampling bias.
- Postal-code locations are approximate, and distance features describe straight-line rather than actual travel distances.
- Statistical or algorithmic anomaly indicators are review signals, not proof of fraud.
- The estimator is an academic decision-support tool, not an official valuation or legal assessment.
- Automated access and redistribution must comply with source terms and applicable privacy and intellectual property requirements. Do not publish raw HTML or listing-level personal information without the necessary rights and safeguards.

## Future improvements

- Expand coverage to additional cities and diversify data sources.
- Improve rental price-type identification and geographic precision.
- Evaluate model generalization on later time periods.
- Enhance model explainability, accessibility and risk verification.
- Monitor model performance and market changes over time.

---

Developed by **Maria Danielyan and Mariam Ghevondyan** as an academic group project.
