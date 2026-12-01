from typing import Any
import numpy as np
import pandas as pd


def split_dataset(
    df: pd.DataFrame,
    train_ratio: float = 0.60,
    val_ratio: float = 0.20,
    test_ratio: float = 0.20,
    seed: int = 42,
    cluster_col: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Partition dataset into strictly disjoint Train (60%), Validation (20%), and Test (20%) sets.

    Enforces Scientific Rule 7:
        - Never tune thresholds or weights on test data.
        - Test split is held out completely.

    Cluster Stratification (Section 2.3 of EXPERIMENT_PROTOCOL.md):
        - If cluster_col is provided (e.g. for entity resolution / duplicate clusters),
          partitioning operates at the cluster level so that all records belonging
          to the same entity cluster reside exclusively within a single partition,
          preventing evaluation leakage.

    Args:
        df: Input tabular DataFrame.
        train_ratio: Proportion allocated to train (default 0.60).
        val_ratio: Proportion allocated to validation (default 0.20).
        test_ratio: Proportion allocated to test (default 0.20).
        seed: Deterministic random seed.
        cluster_col: Optional column name designating entity cluster IDs for group splitting.

    Returns:
        (train_df, val_df, test_df)
    """
    total_ratio = train_ratio + val_ratio + test_ratio
    if not np.isclose(total_ratio, 1.0, atol=1e-5):
        raise ValueError(
            f"Split ratios must sum to 1.0, got {train_ratio} + {val_ratio} + {test_ratio} = {total_ratio}"
        )

    rng = np.random.RandomState(seed)

    if cluster_col and cluster_col in df.columns:
        # Group-level cluster split
        unique_clusters = df[cluster_col].dropna().unique()
        rng.shuffle(unique_clusters)

        n_clusters = len(unique_clusters)
        train_end = int(n_clusters * train_ratio)
        val_end = train_end + int(n_clusters * val_ratio)

        train_clusters = set(unique_clusters[:train_end])
        val_clusters = set(unique_clusters[train_end:val_end])
        test_clusters = set(unique_clusters[val_end:])

        train_df = df[df[cluster_col].isin(train_clusters)].copy()
        val_df = df[df[cluster_col].isin(val_clusters)].copy()
        test_df = df[df[cluster_col].isin(test_clusters)].copy()

        # Handle any null cluster records by distributing across train/val/test
        null_mask = df[cluster_col].isna()
        if null_mask.any():
            null_indices = df[null_mask].index.values
            rng.shuffle(null_indices)
            n_null = len(null_indices)
            n_tr = int(n_null * train_ratio)
            n_va = n_tr + int(n_null * val_ratio)
            train_df = pd.concat([train_df, df.loc[null_indices[:n_tr]]])
            val_df = pd.concat([val_df, df.loc[null_indices[n_tr:n_va]]])
            test_df = pd.concat([test_df, df.loc[null_indices[n_va:]]])
    else:
        # Standard tuple-level shuffle
        indices = np.arange(len(df))
        rng.shuffle(indices)

        n = len(df)
        train_end = int(n * train_ratio)
        val_end = train_end + int(n * val_ratio)

        train_df = df.iloc[indices[:train_end]].copy()
        val_df = df.iloc[indices[train_end:val_end]].copy()
        test_df = df.iloc[indices[val_end:]].copy()

    return (
        train_df.reset_index(drop=True),
        val_df.reset_index(drop=True),
        test_df.reset_index(drop=True),
    )
