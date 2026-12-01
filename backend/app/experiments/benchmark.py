import os
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


BENCHMARK_NAMES = ("hospital", "flights", "beers", "retail")


def get_default_data_dir() -> Path:
    """Resolve default research/datasets/raw path relative to workspace or repository root."""
    env_dir = os.getenv("DATASET_DIR")
    if env_dir:
        return Path(env_dir).resolve()

    # Search upward for research/datasets directory
    current = Path(__file__).resolve().parent
    for _ in range(5):
        candidate = current / "research" / "datasets" / "raw"
        if candidate.parent.exists():
            return candidate
        if (current / "research").exists():
            return current / "research" / "datasets" / "raw"
        current = current.parent

    return Path("research/datasets/raw").resolve()


def load_benchmark(
    dataset_name: str,
    data_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """
    Load official benchmark datasets (Hospital, Flights, Beers, Retail).
    Returns:
        (dirty_df, clean_df) where clean_df represents the verified ground-truth.

    Raises:
        FileNotFoundError: If the raw dataset files have not been downloaded yet,
                           with explicit instructions pointing to research/datasets/README.md.
        ValueError: If an unrecognized benchmark name is supplied.
    """
    normalized_name = dataset_name.strip().lower()
    if normalized_name not in BENCHMARK_NAMES:
        raise ValueError(
            f"Unknown benchmark dataset '{dataset_name}'. Available benchmarks: {list(BENCHMARK_NAMES)}"
        )

    base_dir = Path(data_dir).resolve() if data_dir else (get_default_data_dir() / normalized_name)

    clean_file = base_dir / "clean.csv"
    dirty_file = base_dir / "dirty.csv"

    # Handle Retail Excel fallback if present
    if normalized_name == "retail":
        excel_file = base_dir / "online_retail.xlsx"
        csv_file = base_dir / "online_retail.csv"
        if csv_file.exists():
            df = pd.read_csv(csv_file, dtype=object, keep_default_na=False)
            return df, None
        elif excel_file.exists():
            df = pd.read_excel(excel_file, dtype=object)
            return df, None
        else:
            raise FileNotFoundError(
                f"Benchmark dataset '{dataset_name}' not found at {base_dir}.\n"
                "In compliance with Scientific Rule 5, data is not bundled.\n"
                "Please download following instructions in research/datasets/README.md"
            )

    if not dirty_file.exists():
        raise FileNotFoundError(
            f"Benchmark dataset '{dataset_name}' missing dirty.csv at {dirty_file}.\n"
            "Please download raw files from official repositories into research/datasets/raw/"
            f"{normalized_name}/ as documented in research/datasets/README.md"
        )

    dirty_df = pd.read_csv(dirty_file, dtype=object, keep_default_na=False)
    clean_df = pd.read_csv(clean_file, dtype=object, keep_default_na=False) if clean_file.exists() else None

    return dirty_df, clean_df


def generate_synthetic_retail(n_rows: int = 1000, seed: int = 42) -> pd.DataFrame:
    """
    Generate clean, semantically consistent synthetic retail transaction records
    matching the schema and statistical distributions of the UCI Online Retail benchmark.

    Columns:
        - InvoiceNo: 6-digit invoice code (e.g., 536365)
        - StockCode: 5-character product SKU (e.g., 85123A)
        - Description: Product catalog title
        - Quantity: Integer positive unit count [1, 120]
        - InvoiceDate: ISO timestamp (2026-01-01 to 2026-12-31)
        - UnitPrice: Decimal item price [0.42, 45.00]
        - CustomerID: 5-digit integer customer key [12344, 18287]
        - Country: Customer registration country

    Guarantees:
        - Deterministic generation for fixed seed.
        - 100% clean baseline without missing values, negatives, or typos.
    """
    rng = np.random.RandomState(seed)

    products = [
        ("85123A", "WHITE HANGING HEART T-LIGHT HOLDER", 2.55),
        ("71053", "WHITE METAL LANTERN", 3.39),
        ("84406B", "CREAM CUPID HEARTS COAT HANGER", 2.75),
        ("84029G", "KNITTED UNION FLAG HOT WATER BOTTLE", 3.39),
        ("84029E", "RED WOOLLY HOTTIE WHITE HEART.", 3.39),
        ("22752", "SET 7 BABUSHKA NESTING BOXES", 7.65),
        ("21730", "GLASS STAR FROSTED T-LIGHT HOLDER", 4.25),
        ("22633", "HAND WARMER UNION JACK", 1.85),
        ("22632", "HAND WARMER RED POLKADOT", 1.85),
        ("84879", "ASSORTED COLOUR BIRD ORNAMENT", 1.69),
        ("22745", "POPPY'S PLAYHOUSE BEDROOM", 2.10),
        ("22748", "POPPY'S PLAYHOUSE KITCHEN", 2.10),
        ("22749", "HOT WATER BOTTLE I AM SO CLEAN", 3.75),
        ("22960", "JAM MAKING SET WITH JARS", 4.25),
        ("22913", "RED ROCKING HORSE HAND TOWEL", 1.45),
    ]

    countries = ["United Kingdom", "Germany", "France", "EIRE", "Spain", "Netherlands", "Switzerland", "Australia"]
    country_weights = [0.75, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02]

    # Pre-generate customers
    num_customers = max(20, n_rows // 15)
    customer_ids = rng.randint(12344, 18287, size=num_customers)
    customer_countries = rng.choice(countries, size=num_customers, p=country_weights)
    cust_country_map = dict(zip(customer_ids, customer_countries))

    records: list[dict[str, Any]] = []

    # Invoices span batches of 1 to 8 items
    invoice_seq = 536365
    current_invoice_count = 0
    invoice_batch_size = rng.randint(1, 8)
    current_cust = rng.choice(customer_ids)

    base_timestamp = pd.Timestamp("2026-01-01 08:00:00")

    for i in range(n_rows):
        if current_invoice_count >= invoice_batch_size:
            invoice_seq += 1
            current_invoice_count = 0
            invoice_batch_size = rng.randint(1, 8)
            current_cust = rng.choice(customer_ids)
            base_timestamp += pd.Timedelta(minutes=int(rng.randint(5, 120)))

        prod_idx = rng.randint(0, len(products))
        sku, desc, base_price = products[prod_idx]

        qty = int(rng.choice([1, 2, 3, 4, 6, 12, 24, 36, 48]))
        price_noise = round(base_price * rng.uniform(0.95, 1.05), 2)

        records.append({
            "InvoiceNo": str(invoice_seq),
            "StockCode": sku,
            "Description": desc,
            "Quantity": qty,
            "InvoiceDate": base_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": price_noise,
            "CustomerID": int(current_cust),
            "Country": cust_country_map[current_cust],
        })
        current_invoice_count += 1

    return pd.DataFrame(records)
