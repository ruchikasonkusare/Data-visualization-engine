import pandas as pd
import numpy as np
import random


def generate(name: str) -> pd.DataFrame | None:
    rng = np.random.default_rng(42)

    if name == 'sales':
        return _sales(rng)
    if name == 'hr':
        return _hr(rng)
    if name == 'ecom':
        return _ecom(rng)
    return None


def _inject(df: pd.DataFrame, dup_rate=0.05, null_rate=0.07, rng=None) -> pd.DataFrame:
    """Inject duplicates and nulls into a dataframe for demo realism."""
    rng = rng or np.random.default_rng()
    rows = df.values.tolist()
    n    = len(rows)
    # duplicate rows
    dup_idxs = rng.choice(n, int(n * dup_rate), replace=False)
    extras   = [rows[i] for i in dup_idxs]
    all_rows = rows + extras
    df2 = pd.DataFrame(all_rows, columns=df.columns)
    # inject nulls
    numeric_cols = df2.select_dtypes(include='number').columns.tolist()
    for col in numeric_cols:
        mask = rng.random(len(df2)) < null_rate
        df2.loc[mask, col] = np.nan
    return df2.sample(frac=1, random_state=42).reset_index(drop=True)


def _sales(rng) -> pd.DataFrame:
    n       = 200
    products = ['Laptop', 'Phone', 'Tablet', 'Monitor', 'Keyboard', 'Mouse', 'Headset', 'Camera']
    regions  = ['North', 'South', 'East', 'West', 'Central']
    quarters = ['Q1', 'Q2', 'Q3', 'Q4']
    df = pd.DataFrame({
        'id':            [f'S{1000+i}' for i in range(n)],
        'product':       rng.choice(products, n),
        'region':        rng.choice(regions, n),
        'sales':         rng.integers(5000, 80001, n).astype(float),
        'units':         rng.integers(1, 201, n).astype(float),
        'profit_margin': np.round(rng.uniform(0.05, 0.45, n), 3),
        'quarter':       rng.choice(quarters, n),
        'year':          rng.choice([2022, 2023, 2024], n),
        'rating':        rng.integers(1, 6, n).astype(float),
        'discount':      np.round(rng.uniform(0, 0.4, n), 2),
        'returned':      rng.choice(['Yes', 'No'], n, p=[0.15, 0.85]),
    })
    return _inject(df, rng=rng)


def _hr(rng) -> pd.DataFrame:
    n        = 150
    depts    = ['Engineering', 'Marketing', 'Sales', 'HR', 'Finance', 'Operations']
    positions = ['Junior', 'Senior', 'Lead', 'Manager', 'Director']
    df = pd.DataFrame({
        'emp_id':          [f'E{2000+i}' for i in range(n)],
        'department':      rng.choice(depts, n),
        'position':        rng.choice(positions, n),
        'salary':          rng.integers(28000, 130001, n).astype(float),
        'age':             rng.integers(22, 59, n).astype(float),
        'tenure_years':    np.round(rng.uniform(0, 15, n), 1),
        'satisfaction':    np.round(rng.uniform(1, 5, n), 1),
        'performance':     rng.integers(60, 101, n).astype(float),
        'remote_days':     rng.integers(0, 6, n).astype(float),
        'active':          rng.choice(['Yes', 'No'], n, p=[0.88, 0.12]),
    })
    return _inject(df, rng=rng)


def _ecom(rng) -> pd.DataFrame:
    n       = 180
    cats    = ['Electronics', 'Clothing', 'Books', 'Home', 'Sports', 'Beauty', 'Food']
    pmts    = ['Card', 'PayPal', 'UPI', 'COD']
    df = pd.DataFrame({
        'order_id':      [f'ORD{3000+i}' for i in range(n)],
        'category':      rng.choice(cats, n),
        'price':         np.round(rng.uniform(5, 601, n), 2),
        'quantity':      rng.integers(1, 13, n).astype(float),
        'discount_pct':  rng.integers(0, 51, n).astype(float),
        'revenue':       np.round(rng.uniform(50, 3001, n), 2),
        'shipping_days': rng.integers(1, 15, n).astype(float),
        'customer_age':  rng.integers(18, 69, n).astype(float),
        'rating':        np.round(rng.uniform(1, 5, n), 1),
        'payment':       rng.choice(pmts, n),
        'refunded':      rng.choice(['Yes', 'No'], n, p=[0.12, 0.88]),
    })
    return _inject(df, rng=rng)
