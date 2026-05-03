import pandas as pd
import numpy as np


class DataCleaner:
    """
    Applies a deterministic cleaning pipeline:
      1. Drop fully-duplicate rows
      2. Drop columns with >70% missing
      3. Impute numeric nulls with median
      4. Impute categorical nulls with mode
      5. Coerce numeric columns to float
      6. Flag IQR outliers (not removed)
    """

    def __init__(self, df: pd.DataFrame):
        self.df  = df.copy()
        self.log = []

    # ─────────────────────────────────────────────────────────────
    def clean(self) -> dict:
        self._step_duplicates()
        self._step_drop_cols()
        self._step_impute()
        self._step_coerce()
        self._step_outliers()
        return {'df': self.df, 'log': self.log}

    # ── steps ────────────────────────────────────────────────────
    def _step_duplicates(self):
        before = len(self.df)
        self.df.drop_duplicates(inplace=True)
        self.df.reset_index(drop=True, inplace=True)
        removed = before - len(self.df)
        self.log.append({
            'type':   'dup',
            'label':  'Duplicate rows',
            'count':  removed,
            'action': f'{removed} exact duplicate rows detected and removed',
            'ok':     removed == 0,
        })

    def _step_drop_cols(self):
        threshold = 0.70
        to_drop   = []
        for col in self.df.columns:
            pct = self.df[col].isna().mean()
            if pct > threshold:
                to_drop.append((col, round(pct * 100, 1)))
        for col, pct in to_drop:
            self.df.drop(columns=[col], inplace=True)
            self.log.append({
                'type':   'drop',
                'label':  f"Column '{col}' dropped",
                'count':  int(self.df.shape[0]),
                'action': f"'{col}' had {pct}% missing values — dropped (threshold >70%)",
                'ok':     False,
            })

    def _step_impute(self):
        for col in self.df.columns:
            n_miss = int(self.df[col].isna().sum())
            if n_miss == 0:
                continue
            dtype = _infer(self.df[col])
            if dtype in ('numeric', 'ordinal', 'boolean_num'):
                fill_val = _safe_median(self.df[col])
                strategy = f'median ({round(fill_val, 4)})'
            else:
                fill_val = _safe_mode(self.df[col])
                strategy = f'mode ("{fill_val}")'

            self.df[col] = self.df[col].fillna(fill_val)
            self.log.append({
                'type':   'impute',
                'label':  f"'{col}' nulls imputed",
                'count':  n_miss,
                'action': f"{n_miss} null(s) in '{col}' filled with {strategy}",
                'ok':     True,
            })

    def _step_coerce(self):
        for col in self.df.columns:
            if _infer(self.df[col]) in ('numeric', 'ordinal'):
                self.df[col] = pd.to_numeric(self.df[col], errors='coerce').fillna(0)

    def _step_outliers(self):
        for col in self.df.select_dtypes(include=[np.number]).columns:
            arr  = self.df[col].dropna().values
            if len(arr) < 4:
                continue
            q1, q3 = np.percentile(arr, [25, 75])
            iqr     = q3 - q1
            lo, hi  = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            cnt     = int(((arr < lo) | (arr > hi)).sum())
            if cnt:
                self.log.append({
                    'type':   'outlier',
                    'label':  f"'{col}' outliers",
                    'count':  cnt,
                    'action': (f"{cnt} outlier(s) in '{col}' detected via IQR "
                               f"[{lo:.2f}, {hi:.2f}] — flagged, not removed"),
                    'ok':     None,
                })


# ── helpers ──────────────────────────────────────────────────────
def _infer(s: pd.Series) -> str:
    vals    = s.dropna()
    n       = len(vals)
    if n == 0:
        return 'unknown'
    nums    = pd.to_numeric(vals, errors='coerce')
    if nums.notna().mean() > 0.85:
        uniq = nums.nunique()
        if uniq <= 2:
            return 'boolean_num'
        if uniq <= 15 and uniq / n < 0.12:
            return 'ordinal'
        return 'numeric'
    return 'categorical'

def _safe_median(s: pd.Series) -> float:
    nums = pd.to_numeric(s.dropna(), errors='coerce').dropna()
    if len(nums) == 0:
        return 0.0
    return float(np.median(nums.values))

def _safe_mode(s: pd.Series) -> object:
    vals = s.dropna()
    if len(vals) == 0:
        return ''
    m = vals.mode()
    return m.iloc[0] if len(m) else ''
