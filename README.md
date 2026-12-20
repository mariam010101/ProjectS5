# ProjectS5
An intelligent rental housing price estimation system combining machine learning, geospatial analysis, ontology-based knowledge representation, and anomaly detection to support fair rental market valuation.

# Algorithmic Rental Housing Market Fair-Price Estimator

## Project Overview

The Algorithmic Rental Housing Market Fair-Price Estimator is an academic project that analyzes rental housing markets and estimates reasonable rental prices using machine learning, statistical analysis, geospatial data, and ontology-based knowledge representation.

The system improves rental market transparency, identifies potentially overpriced or suspicious listings, and supports informed decision-making for tenants, property owners, and market analysts.

The implementation focuses on the rental housing market in Berlin, Germany.

## Project Objectives

- Automate rental housing data collection and preprocessing.
- Analyze rental market trends and neighborhood-level price variations.
- Develop machine learning models for rental price prediction.
- Incorporate geographical and semantic property characteristics.
- Estimate market-based fair rental prices.
- Identify unusual and potentially suspicious rental listings.
- Provide an accessible user interface and REST API.
- Automate periodic rental market data updates.

## System Architecture

The system consists of the following components:

1. **Data Collection:** Automated web scraping and HTML parsing.
2. **Data Preprocessing:** Cleaning, validation, classification, and duplicate detection.
3. **Geospatial Enrichment:** Analysis of property locations and proximity to public transportation, universities, and the city center.
4. **Knowledge Engineering:** Ontology-based property representation and rule-based inference.
5. **Machine Learning:** Rental price prediction and model evaluation.
6. **Fair-Price Estimation:** Comparison of advertised and estimated market prices.
7. **Anomaly Detection:** Identification of unusual rental advertisements.
8. **Application Layer:** REST API and interactive user interface.
9. **Automation:** Scheduled data collection and processing.

## Technologies

| Technology | Purpose |
|---|---|
| Python | Core system development |
| Requests | Web data collection |
| BeautifulSoup | HTML parsing |
| Pandas | Data preprocessing and analysis |
| NumPy | Numerical computations |
| Scikit-learn | Machine learning and model evaluation |
| Matplotlib / Seaborn | Statistical visualization |
| Jupyter Notebook | Exploratory analysis and experimentation |
| REST API | Application communication |
| Cron | Scheduled automation |
| Git & GitHub | Version control and collaboration |

## Dataset

The initial dataset consists of rental housing advertisements collected from the Berlin rental market.

| Dataset characteristic | Value |
|---|---:|
| Initial listings collected | 2,000 |
| Initial dataset attributes | 19 |
| Locality labels identified | 73 |
| Prepared listings | 1,689 |
| Data retention rate | 84.45% |

The dataset includes rental prices, property size, number of rooms, geographical information, listing descriptions, and source information.

Data preprocessing addresses missing values, numerical inconsistencies, duplicate listings, and advertisements outside the intended analytical scope.

## Project Status

**Completed — Academic Group Project**

### Completed Tasks

- [x] Project planning and environment setup
- [x] Automated web scraping
- [x] HTML parsing and data extraction
- [x] Exploratory statistical analysis
- [x] Numerical error identification
- [x] Listing classification
- [x] Duplicate detection
- [x] Data cleaning and validation
- [x] Integrated data preparation pipeline
- [x] Geospatial data enrichment
- [x] Ontology development
- [x] Feature engineering
- [x] Neighborhood price indices
- [x] Machine learning model development
- [x] Model evaluation and optimization
- [x] Fair-price estimation
- [x] Anomaly detection
- [x] REST API development
- [x] User interface development
- [x] Automated weekly updates
- [x] System integration and testing
- [x] Final Jupyter Notebook analysis

## Machine Learning Methodology

The project applies supervised regression techniques to estimate rental prices based on property characteristics, geographical information, and market conditions.

The model development methodology includes:

- Linear Regression
- Random Forest Regression
- Gradient Boosting Regression

Model evaluation metrics include:

- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)
- Coefficient of Determination (R²)

The evaluation methodology considers potential data leakage, duplicate properties, feature relevance, and model generalization.

## Key Features

- Automated rental listing collection and processing.
- Data cleaning and duplicate detection.
- Neighborhood-level rental market analysis.
- Geospatial proximity analysis.
- Ontology-based knowledge representation.
- Machine learning-based rental price prediction.
- Market-based fair-price estimation.
- Suspicious and anomalous listing identification.
- Interactive user interface.
- REST API integration.
- Automated weekly data updates.
- Comprehensive statistical analysis through Jupyter Notebooks.

## Team Members

### Maria Danielyan

**Data Engineering and Machine Learning**

- Data collection and preprocessing
- Statistical analysis
- Neighborhood price indices
- Machine learning development
- Model evaluation
- REST API development
- Jupyter Notebook analysis
- Scheduled data updates

### Mariam Ghevondyan

**Knowledge Engineering and Application Development**

- Geographical enrichment
- Ontology development
- Knowledge representation and inference
- Anomaly detection
- Fair-price estimation
- User interface development
- System integration
- Report preparation and technical documentation

Both members contribute to project planning, research, feature engineering, testing, and final presentation preparation.

## Limitations and Ethical Considerations

The system is intended for academic research and decision support rather than official property valuation or legal rental price assessment.

Current limitations include incomplete geographical information, inconsistent rental price definitions, and limited diversity of listing sources.

Predicted prices represent estimated advertised market rents rather than legally regulated rental prices. Anomaly indicators identify potentially unusual listings and do not constitute proof of fraud.

Data collection, redistribution, and automated updates must comply with applicable website terms, privacy requirements, and data protection regulations.

## Future Improvements

- Expansion to additional German cities.
- Integration of more diverse rental data sources.
- Further improvement of prediction accuracy.
- Enhanced geographical and semantic analysis.
- Improved model explainability.
- Additional interactive market visualization features.
- Continuous system performance monitoring.

## Conclusion

The Algorithmic Rental Housing Market Fair-Price Estimator provides an integrated, data-driven solution combining artificial intelligence, knowledge engineering, statistical analysis, and software development to support rental housing market transparency and informed decision-making.

Developed by **Maria Danielyan and Mariam Ghevondyan** as an academic group project.
