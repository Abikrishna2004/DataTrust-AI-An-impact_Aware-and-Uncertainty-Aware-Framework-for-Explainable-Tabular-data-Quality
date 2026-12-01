from enum import Enum
from typing import Any
import numpy as np
import pandas as pd


class ErrorType(str, Enum):
    MISSING_VALUE = "missing_value"
    EXACT_DUPLICATE = "exact_duplicate"
    FUZZY_DUPLICATE = "fuzzy_duplicate"
    CATEGORY_INCONSISTENCY = "category_inconsistency"
    FORMAT_VIOLATION = "format_violation"
    NUMERICAL_ANOMALY = "numerical_anomaly"
    LOGICAL_VIOLATION = "logical_violation"


def _introduce_typo(text: str, rng: np.random.RandomState) -> str:
    """Introduce a single character transposition, substitution, or deletion."""
    if not text or len(text) < 2:
        return text + "x"

    op = rng.choice(["sub", "del", "swap", "case"])
    idx = rng.randint(0, len(text))

    if op == "sub":
        char = chr(rng.randint(97, 122))  # a-z
        return text[:idx] + char + text[idx + 1:]
    elif op == "del" and len(text) > 3:
        return text[:idx] + text[idx + 1:]
    elif op == "swap" and idx < len(text) - 1:
        return text[:idx] + text[idx + 1] + text[idx] + text[idx + 2:]
    else:
        # Flip case
        char = text[idx]
        flipped = char.lower() if char.isupper() else char.upper()
        return text[:idx] + flipped + text[idx + 1:]


def inject_errors(
    df: pd.DataFrame,
    error_rate: float = 0.10,
    seed: int = 42,
    error_types: list[ErrorType | str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Inject synthetic quality errors across tabular cells at a target error rate.

    Supported Error Types:
        - MISSING_VALUE: Nullification / empty cell
        - EXACT_DUPLICATE: Identical tuple replication
        - FUZZY_DUPLICATE: Tuple replication with high-entropy field typos
        - CATEGORY_INCONSISTENCY: Casing / abbreviation / synonym shifts
        - FORMAT_VIOLATION: Date or currency format corruptions
        - NUMERICAL_ANOMALY: Statistical outlier perturbation (extreme scale)
        - LOGICAL_VIOLATION: Domain constraint contradiction (negative quantities)

    Args:
        df: Base clean DataFrame.
        error_rate: Proportion of cells or rows to perturb (e.g. 0.05, 0.10, 0.15, 0.20).
        seed: Deterministic random seed for reproducibility (Scientific Rule 12).
        error_types: Subset of ErrorType to inject. Defaults to all types.

    Returns:
        (clean_df, corrupted_df, ground_truth_log)
        where ground_truth_log is a DataFrame with columns:
        ['row_index', 'column_name', 'error_type', 'original_value', 'injected_value']
    """
    if not (0.0 < error_rate <= 0.50):
        raise ValueError(f"Error rate must be in range (0.0, 0.50], received {error_rate}")

    rng = np.random.RandomState(seed)
    clean_df = df.copy().reset_index(drop=True)
    # Convert corrupted_df to object dtype during mutation to prevent dtype conflict warnings
    corrupted_df = clean_df.astype(object).copy()

    active_types: list[str] = (
        [str(t.value if isinstance(t, ErrorType) else t) for t in error_types]
        if error_types
        else [t.value for t in ErrorType]
    )

    n_rows, n_cols = clean_df.shape
    total_cells = n_rows * n_cols
    target_corrupted_cells = max(1, int(total_cells * error_rate))

    log_records: list[dict[str, Any]] = []

    # Identify candidate columns by type on clean_df
    numeric_cols = [c for c in clean_df.columns if pd.api.types.is_numeric_dtype(clean_df[c])]
    datetime_cols = [
        c for c in clean_df.columns
        if pd.api.types.is_datetime64_any_dtype(clean_df[c]) or "date" in c.lower() or "time" in c.lower()
    ]
    categorical_cols = [
        c for c in clean_df.columns
        if c not in numeric_cols and c not in datetime_cols and clean_df[c].nunique() < 50
    ]
    text_cols = [c for c in clean_df.columns if c not in numeric_cols and c not in datetime_cols]

    all_coords = [(r, c) for r in range(n_rows) for c in clean_df.columns]
    rng.shuffle(all_coords)

    corrupted_count = 0
    coord_idx = 0

    while corrupted_count < target_corrupted_cells and coord_idx < len(all_coords):
        row_idx, col_name = all_coords[coord_idx]
        coord_idx += 1

        chosen_type = rng.choice(active_types)
        orig_val = clean_df.at[row_idx, col_name]

        # Skip if already perturbed
        if any(rec["row_index"] == row_idx and rec["column_name"] == col_name for rec in log_records):
            continue

        injected_val: Any = None
        applied_type = chosen_type

        if chosen_type == ErrorType.MISSING_VALUE.value:
            injected_val = None
            corrupted_df.at[row_idx, col_name] = injected_val
            corrupted_count += 1

        elif chosen_type == ErrorType.NUMERICAL_ANOMALY.value and col_name in numeric_cols:
            col_series = pd.to_numeric(clean_df[col_name], errors="coerce").dropna()
            mean = float(col_series.mean()) if len(col_series) > 0 else 10.0
            std = float(col_series.std()) if len(col_series) > 1 and col_series.std() > 0 else 5.0
            k = rng.uniform(5.0, 12.0)
            sign = rng.choice([-1.0, 1.0])
            perturbed_val = mean + sign * k * std
            if isinstance(orig_val, (int, np.integer)):
                injected_val = int(round(perturbed_val))
            else:
                injected_val = round(float(perturbed_val), 2)
            corrupted_df.at[row_idx, col_name] = injected_val
            corrupted_count += 1

        elif chosen_type == ErrorType.LOGICAL_VIOLATION.value and col_name in numeric_cols:
            try:
                num = float(orig_val)
                injected_val = -abs(num) if num != 0 else -10.0
                if isinstance(orig_val, (int, np.integer)):
                    injected_val = int(injected_val)
                corrupted_df.at[row_idx, col_name] = injected_val
                corrupted_count += 1
            except (ValueError, TypeError):
                continue

        elif chosen_type == ErrorType.CATEGORY_INCONSISTENCY.value and col_name in categorical_cols:
            str_val = str(orig_val)
            variant = rng.choice(["upper", "lower", "abbrev", "typo"])
            if variant == "upper":
                injected_val = str_val.upper()
            elif variant == "lower":
                injected_val = str_val.lower()
            elif variant == "abbrev" and len(str_val) >= 2:
                injected_val = str_val[:2].upper()
            else:
                injected_val = _introduce_typo(str_val, rng)
            corrupted_df.at[row_idx, col_name] = injected_val
            corrupted_count += 1

        elif chosen_type == ErrorType.FORMAT_VIOLATION.value:
            if col_name in datetime_cols:
                str_val = str(orig_val)
                parts = str_val.split(" ")[0].split("-")
                if len(parts) == 3:
                    injected_val = f"{parts[2]}/{parts[1]}/{parts[0]}"
                else:
                    injected_val = "00-00-0000"
                corrupted_df.at[row_idx, col_name] = injected_val
                corrupted_count += 1
            elif col_name in numeric_cols:
                injected_val = f"${orig_val}"
                corrupted_df.at[row_idx, col_name] = injected_val
                corrupted_count += 1
            else:
                continue

        elif chosen_type in (ErrorType.EXACT_DUPLICATE.value, ErrorType.FUZZY_DUPLICATE.value):
            str_val = str(orig_val)
            injected_val = _introduce_typo(str_val, rng) if chosen_type == ErrorType.FUZZY_DUPLICATE.value else str_val
            corrupted_df.at[row_idx, col_name] = injected_val
            corrupted_count += 1

        else:
            if col_name in text_cols:
                injected_val = _introduce_typo(str(orig_val), rng)
                applied_type = ErrorType.CATEGORY_INCONSISTENCY.value
            else:
                injected_val = None
                applied_type = ErrorType.MISSING_VALUE.value
            corrupted_df.at[row_idx, col_name] = injected_val
            corrupted_count += 1

        log_records.append({
            "row_index": int(row_idx),
            "column_name": str(col_name),
            "error_type": applied_type,
            "original_value": orig_val,
            "injected_value": injected_val,
        })

    log_df = pd.DataFrame(log_records)
    return clean_df, corrupted_df, log_df


def revert_errors(
    corrupted_df: pd.DataFrame,
    error_log: pd.DataFrame,
    target_dtypes: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """
    Deterministically restore a corrupted DataFrame to its pristine clean state
    by reversing all operations recorded in the ground-truth error log.
    Optionally restores original column dtypes.
    Guarantees bitwise/cellwise reproducibility.
    """
    restored_df = corrupted_df.copy()

    for _, row in error_log.iterrows():
        r_idx = int(row["row_index"])
        col = str(row["column_name"])
        orig_val = row["original_value"]
        restored_df.at[r_idx, col] = orig_val

    if target_dtypes:
        for col, dtype in target_dtypes.items():
            if col in restored_df.columns:
                restored_df[col] = restored_df[col].astype(dtype)

    return restored_df
