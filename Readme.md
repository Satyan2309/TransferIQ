# TransferIQ ⚽

### Dynamic Football Player Transfer Value Prediction Using AI and Multi-Source Data

TransferIQ is a machine learning project that estimates the future market value of professional football players using historical market valuations, player performance statistics, player profiles, and transfer history.

The project was developed as part of the Infosys Springboard AI/ML internship project.

Rather than predicting market value directly, TransferIQ models the change in market value over an approximately one-year prediction horizon and reconstructs the estimated future value.

---

## Project Objectives

- Predict future football player market values using historical data.
- Combine information from multiple football data sources.
- Engineer time-aware performance, profile, valuation, and transfer features.
- Prevent temporal data leakage during training and evaluation.
- Compare different model experiments and calibration strategies.
- Evaluate generalization through chronological validation and rolling backtesting.

## Technology Stack

| Category                | Technologies                                 |
| ----------------------- | -------------------------------------------- |
| Programming Language    | Python                                       |
| Data Processing         | Pandas, NumPy                                |
| Machine Learning        | Scikit-learn                                 |
| Model Persistence       | Joblib                                       |
| Visualization           | Matplotlib, Seaborn                          |
| Development Environment | Jupyter Notebook, Python Virtual Environment |

## Project Structure

```text
TransferIQ/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── intermediate/
│
├── models/
│   ├── transferiq_baseline.joblib
│   ├── transferiq_relative_change.joblib
│   └── transferiq_experiment_c.joblib
│
├── notebooks/
│
├── reports/
│   ├── experiment_c_final_metadata.json
│   ├── experiment_c_calibration_metrics.csv
│   ├── experiment_c_validation_predictions.csv
│   ├── experiment_c_validation_by_date.csv
│   ├── experiment_c_rolling_predictions.csv
│   ├── experiment_c_rolling_by_date.csv
│   ├── experiment_c_rolling_summary.csv
│   └── other experiment and evaluation reports
│
├── src/
│   ├── data/
│   │   ├── audit_valuation_snapshots.py
│   │   ├── build_injury_events.py
│   │   ├── build_performance_features.py
│   │   ├── build_profile_features.py
│   │   ├── build_training_dataset.py
│   │   ├── build_transfer_events.py
│   │   ├── build_transfer_features.py
│   │   └── build_valuation_snapshots.py
│   │
│   ├── models/
│   │   ├── compare_model_experiments.py
│   │   ├── train_baseline.py
│   │   ├── train_experiment_c.py
│   │   └── train_relative_change.py
│   │
│   └── evaluation/
│       ├── calibrate_transfer_model.py
│       ├── calibrate_relative_change.py
│       ├── rolling_backtest_experiment_c.py
│       ├── rolling_backtest.py
│       ├── evaluate_calibrated_test.py
│       ├── run_feature_ablation.py
│       └── error analysis scripts
│
├── .gitignore
├── project_structure.txt
├── requirements.txt
└── README.md
```

_Note: The structure above highlights the main project components. Additional diagnostic scripts and evaluation reports are also present in the repository._

## Data Processing and Feature Engineering

TransferIQ uses multiple categories of football data to construct a time-aware training dataset.

### Feature categories

**1. Market Valuation Features**

- Current market value
- Age of the latest available valuation
- Indicator for zero-valued current market observations
- Log-transformed current market value

**2. Player Performance Features**

- Appearances and squad selections
- Competition and team counts
- Goals, assists, and own goals
- Yellow and red cards
- Penalty goals
- Minutes played and minutes-record coverage
- Goals, assists, and goal contributions per 90 minutes

**3. Player Profile Features**

- Player age
- Availability of performance history
- Time since the latest available season

**4. Transfer History Features**

- Cumulative transfer events
- Permanent transfers
- Loans and loan returns
- Draft events
- Latest known positive transfer fee
- Latest known positive value at transfer
- Time since previous transfer-related events

The final Experiment C model uses 33 engineered features. Injury-related features were explored during development but are not included in the final model.

## Prediction Strategy

The final model predicts the change in log market value:

\[
y = \log(1 + V*{future})-\log(1+V*{current})
\]

Where:

- \(V\_{current}\) is the latest available market value at the prediction date.
- \(V\_{future}\) is the target market value approximately one year later.

The target valuation is selected from a 45-day window beginning 365 days after the prediction date. The earliest available valuation in that window is used.

### Prediction reconstruction

The predicted log change is calibrated using alpha = 0.7.

\[
V*{predicted} =
\exp\left(
\max(0,\log(1+V*{current})+
0.7\hat{y})
\right)-1
\]

This reconstruction ensures that the predicted market value cannot be negative. It does not prevent the model from predicting depreciation.

## Final Model: Experiment C

The final model is a Scikit-learn pipeline consisting of:

1. Median imputation with missing-value indicators.
2. HistGradientBoostingRegressor.

### Model configuration

| Parameter                |                         Value |
| ------------------------ | ----------------------------: |
| Algorithm                | HistGradientBoostingRegressor |
| Training examples        |                        59,784 |
| Input features           |                            33 |
| Maximum iterations       |                           300 |
| Learning rate            |                          0.05 |
| Maximum leaf nodes       |                            31 |
| Minimum samples per leaf |                            30 |
| L2 regularization        |                           1.0 |
| Early stopping           |                         False |
| Random state             |                            42 |
| Calibration alpha        |                           0.7 |

### Training data period

| Description                        | Date       |
| ---------------------------------- | ---------- |
| Earliest training prediction date  | 2005-01-01 |
| Latest training prediction date    | 2024-07-01 |
| Earliest target valuation date     | 2006-01-01 |
| Latest target valuation date       | 2025-08-10 |
| Zero current market value examples | 561        |

## Temporal Validation and Leakage Prevention

Preventing future information from entering model training was a central design consideration.

The project applies chronological data splitting and temporal checks.

Key safeguards include:

- Current valuation dates must not be later than the prediction date.
- Target valuation dates must be later than the prediction date.
- Current valuation observations must be no more than 90 days old.
- Performance information is restricted to data available by the prediction date.
- Transfer events must occur before the prediction date.
- Rolling backtest training labels must have target dates strictly before the test cutoff.
- Validation and test periods are kept chronologically separate.

### Calibration split

The Experiment C calibration workflow uses:

- Training prediction dates before 2019-01-01, with target dates before the same cutoff.
- Validation prediction dates from 2019-01-01 through 2021-12-31, with target dates before 2022-01-01.
- Final rolling evaluation beginning in 2022.

This allows calibration to be selected without using future rolling test outcomes.

## Model Evaluation

### Rolling Backtest

The final Experiment C model was evaluated using an expanding-window rolling backtest.

At each prediction-date cohort:

1. Training data was restricted to observations available before the cohort cutoff.
2. Training labels were required to have target dates before that cutoff.
3. A fresh model was trained.
4. Predictions were generated for the corresponding test cohort.
5. Results were aggregated across the evaluation period.

### Overall results

| Metric                | Naive Baseline |      Experiment C |
| --------------------- | -------------: | ----------------: |
| MAE                   |    €370,281.68 |   **€350,344.03** |
| RMSE                  |  €1,870,634.04 | **€1,840,163.81** |
| R²                    |         0.8020 |        **0.8084** |
| Median Absolute Error |     €75,000.00 |    **€64,956.57** |

**Evaluation dataset:** 4,775 test examples across 6 chronological cohorts.

The final model reduced Mean Absolute Error by approximately **5.38%** compared with the naive baseline.

### Cohort-level MAE

| Prediction cohort | Test examples | Experiment C MAE |
| ----------------- | ------------: | ---------------: |
| 2022-01-01        |           593 |      €107,031.61 |
| 2022-07-01        |         2,042 |      €475,790.39 |
| 2023-01-01        |           876 |       €88,934.69 |
| 2023-07-01        |           317 |    €1,479,511.02 |
| 2024-01-01        |           889 |       €96,737.52 |
| 2024-07-01        |            58 |       €85,303.01 |

The model performs differently across cohorts. In particular, exceptional increases in player valuations remain difficult to predict.

## Saved Model Artifacts

The final trained model is stored at:

```text
models/transferiq_experiment_c.joblib
```

The saved bundle contains:

- Trained Scikit-learn pipeline
- Ordered feature column list
- Calibration alpha
- Log transformation mappings
- Target definition
- Experiment metadata

The corresponding configuration and training metadata are stored in:

```text
reports/experiment_c_final_metadata.json
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/Satyan2309/TransferIQ.git
cd TransferIQ
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Model Inference

The saved Experiment C bundle can be loaded using Joblib.

The input must contain the engineered features expected by the model. The four raw numerical source columns used for log transformation must also be available.

```python
import joblib
import numpy as np
import pandas as pd

# Load the saved model bundle
bundle = joblib.load(
    "models/transferiq_experiment_c.joblib"
)

model = bundle["model"]
feature_columns = bundle["feature_columns"]
alpha = bundle["calibration_alpha"]
log_sources = bundle["log_transform_sources"]

# Example: prepared input DataFrame
# input_df must contain all required engineered features
# and the raw columns referenced by log_sources.

for source, feature in log_sources.items():
    input_df[feature] = np.log1p(
        input_df[source].clip(lower=0)
    )

X = input_df[feature_columns].apply(
    pd.to_numeric,
    errors="coerce"
)

# Predict log market value change
predicted_log_change = model.predict(X)

# Reconstruct future market value
current_value = input_df["current_market_value"].to_numpy()

predicted_market_value = np.expm1(
    np.maximum(
        0,
        np.log1p(current_value)
        + alpha * predicted_log_change
    )
)

print("Predicted market values:")
print(predicted_market_value)
```

This example assumes that feature engineering has already been performed. It does not replace the project's data preparation pipeline.

## Reports and Analysis

The `reports/` directory contains outputs from model experiments, calibration, feature ablation, validation, test evaluation, and rolling backtesting.

Important final Experiment C reports:

| File                                      | Description                      |
| ----------------------------------------- | -------------------------------- |
| `experiment_c_final_metadata.json`        | Final model configuration        |
| `experiment_c_calibration_metrics.csv`    | Validation calibration results   |
| `experiment_c_validation_predictions.csv` | Validation predictions           |
| `experiment_c_validation_by_date.csv`     | Validation results by cohort     |
| `experiment_c_rolling_predictions.csv`    | Rolling test predictions         |
| `experiment_c_rolling_by_date.csv`        | Cohort-level rolling results     |
| `experiment_c_rolling_summary.csv`        | Overall rolling backtest metrics |

Older experiment reports and models are retained separately for comparison and reproducibility. They should not be confused with the final Experiment C evaluation.

## Limitations

- Football player valuations can change suddenly due to transfers, injuries, contracts, form, and market conditions.
- Exceptional market-value increases are difficult to predict from historical performance alone.
- The dataset's valuation dates and coverage influence the prediction horizon.
- The model's performance varies across chronological cohorts.
- A historical backtest does not guarantee accuracy for future transfers or market conditions.
- The current implementation is a research and prediction pipeline, not a live production valuation service.

## Future Improvements

- Add more recent and comprehensive player performance data.
- Incorporate contract duration and contract-related information.
- Explore richer competition-strength and player-position features.
- Investigate uncertainty estimation and prediction intervals.
- Develop an interactive dashboard for player valuation analysis.
- Build an API for serving predictions.
- Evaluate model performance on additional unseen seasons and competitions.

## Author

**Satyan Sinha**

### Connect

- GitHub: [Satyan2309](https://github.com/Satyan2309/TransferIQ.git)
- LinkedIn: [Satyan Sinha](https://www.linkedin.com/in/satyan-sinha-b6ab3a262/)

---

_TransferIQ — AI-driven football player market value prediction using multi-source data and time-aware machine learning._
