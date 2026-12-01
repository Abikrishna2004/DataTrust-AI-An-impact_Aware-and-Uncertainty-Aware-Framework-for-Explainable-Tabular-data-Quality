# Benchmark Datasets for Data Trust Research

This directory contains metadata, checksums, schemas, and download instructions for the benchmark datasets specified in `docs/EXPERIMENT_PROTOCOL.md`.

> **SCIENTIFIC INTEGRITY NOTICE (Scientific Rule 5 & Repository Policy)**:  
> In compliance with project rules, no proprietary or third-party datasets are bundled or fabricated in this repository. All real-world datasets must be acquired directly from their original published academic repositories. Loaders verify the integrity and SHA-256 checksums of raw files upon loading.

---

## 1. Real-World Error Benchmarks

Place downloaded raw files in the respective subdirectory under `research/datasets/raw/<dataset_name>/`.

### 1.1 Hospital (HDC Benchmark)
- **Domain**: Healthcare / Patient Quality Indicators
- **Dimensions**: 1,000 tuples, 17 attributes
- **Characteristics**: Real-world conditional functional dependency (CFD) violations, typographical noise, inconsistent ZIP codes and state mappings, missing values.
- **Source**: [QCRI Raha Benchmark Repository](https://github.com/qcri/raha) / US Department of Health & Human Services (HHS).
- **Files**:
  - `clean.csv`: Ground-truth clean dataset
  - `dirty.csv`: Dirty version with natural and injected errors
- **License**: Public Domain / CC0
- **Download Instructions**:
  ```bash
  mkdir -p research/datasets/raw/hospital
  curl -L -o research/datasets/raw/hospital/clean.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/hospital/clean.csv
  curl -L -o research/datasets/raw/hospital/dirty.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/hospital/dirty.csv
  ```
- **Expected Schema**:
  `ProviderNumber`, `HospitalName`, `Address1`, `Address2`, `Address3`, `City`, `State`, `ZipCode`, `CountyName`, `PhoneNumber`, `HospitalType`, `HospitalOwner`, `EmergencyService`, `Condition`, `MeasureCode`, `MeasureName`, `Score`
- **Expected SHA-256**:
  - `clean.csv`: `TODO` (verified upon first official download)
  - `dirty.csv`: `TODO` (verified upon first official download)

---

### 1.2 Flights
- **Domain**: Transportation / Flight Status
- **Dimensions**: 2,711 tuples, 6 attributes
- **Characteristics**: Conflicting airline flight codes, scheduled vs. actual arrival times, web-scraping extraction noise.
- **Source**: [CleanML Benchmark Suite](https://github.com/WWords/CleanML) / Raha Repository.
- **Files**:
  - `clean.csv`: Ground-truth clean dataset
  - `dirty.csv`: Dirty flight reports
- **License**: Creative Commons Attribution 4.0 (CC-BY 4.0)
- **Download Instructions**:
  ```bash
  mkdir -p research/datasets/raw/flights
  curl -L -o research/datasets/raw/flights/clean.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/flights/clean.csv
  curl -L -o research/datasets/raw/flights/dirty.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/flights/dirty.csv
  ```
- **Expected Schema**:
  `tuple_id`, `src`, `flight`, `sched_dep_time`, `act_dep_time`, `sched_arr_time`, `act_arr_time`

---

### 1.3 Beers
- **Domain**: Consumer Products / Breweries
- **Dimensions**: 2,410 tuples, 11 attributes
- **Characteristics**: Unit discrepancies (ounces vs. ml, ABV percentages), non-standard brand names, fuzzy duplicate brewery entities, missing style classifications.
- **Source**: [Craft Cans / Kaggle](https://www.kaggle.com/datasets/nickhould/craft-cans) / [Raha Suite](https://github.com/qcri/raha).
- **Files**:
  - `clean.csv`: Ground-truth clean dataset
  - `dirty.csv`: Raw scraped beer and brewery records
- **License**: Open Data Commons Attribution License (ODC-By)
- **Download Instructions**:
  ```bash
  mkdir -p research/datasets/raw/beers
  curl -L -o research/datasets/raw/beers/clean.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/beers/clean.csv
  curl -L -o research/datasets/raw/beers/dirty.csv https://raw.githubusercontent.com/qcri/raha/master/datasets/beers/dirty.csv
  ```
- **Expected Schema**:
  `index`, `abv`, `ibu`, `id`, `name`, `style`, `brewery_id`, `ounces`

---

### 1.4 Online Retail (UCI)
- **Domain**: Transactional E-Commerce
- **Dimensions**: 541,909 tuples, 8 attributes
- **Characteristics**: Negative quantities (cancellations and returns), unit price anomalies, missing customer identifiers, non-standard invoice codes.
- **Source**: [UCI Machine Learning Repository: Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail).
- **File**: `Online Retail.xlsx` or `online_retail.csv`
- **License**: Creative Commons Attribution 4.0 (CC-BY 4.0)
- **Download Instructions**:
  ```bash
  mkdir -p research/datasets/raw/retail
  curl -L -o research/datasets/raw/retail/online_retail.xlsx "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
  ```
- **Expected Schema**:
  `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`

---

## 2. Synthetic Retail Generator

When physical benchmark files are not pre-downloaded, the framework provides a reproducible, seeded synthetic retail generator:
```python
from app.experiments.benchmark import generate_synthetic_retail

# Generates clean, compliant retail transaction dataset
df_clean = generate_synthetic_retail(n_rows=5000, seed=42)
```
This generator satisfies all domain invariants (Quantity > 0, UnitPrice > 0, valid dates, compliant customer IDs) and serves as the clean baseline for controlled synthetic corruption experiments ($\eta \in \{0.05, 0.10, 0.15, 0.20\}$).
