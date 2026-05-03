import pandas as pd
import numpy as np
from scipy import stats as scipy_stats


class DataAnalyzer:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.df_raw   = self._load()

    def _load(self) -> pd.DataFrame:
        ext = self.filepath.rsplit('.', 1)[-1].lower()
        loaders = {
            'csv':  lambda p: pd.read_csv(p, encoding='utf-8', on_bad_lines='skip'),
            'tsv':  lambda p: pd.read_csv(p, sep='\t', encoding='utf-8', on_bad_lines='skip'),
            'json': lambda p: pd.read_json(p),
            'xlsx': lambda p: pd.read_excel(p),
            'xls':  lambda p: pd.read_excel(p),
        }
        loader = loaders.get(ext)
        if not loader:
            raise ValueError(f'Unsupported format: {ext}')
        df = loader(self.filepath)
        # normalise column names
        df.columns = [str(c).strip() for c in df.columns]
        return df

    # ---------- static method so api.py can call it without a filepath ----------
    @staticmethod
    def compute_stats_df(df: pd.DataFrame) -> dict:
        return DataAnalyzer._stats(df)

    def compute_stats(self, df: pd.DataFrame) -> dict:
        return DataAnalyzer._stats(df)

    @staticmethod
    def _stats(df: pd.DataFrame) -> dict:
        result = {}
        for col in df.columns:
            s    = df[col]
            vals = s.dropna()
            uniq = int(vals.nunique())

            # detect dtype
            dtype = DataAnalyzer._infer_dtype(s, uniq)

            info = {
                'dtype':   dtype,
                'unique':  uniq,
                'total':   len(df),
                'missing': int(s.isna().sum()),
                'missing_pct': round(s.isna().mean() * 100, 2),
            }

            if dtype in ('numeric', 'ordinal'):
                nums = pd.to_numeric(vals, errors='coerce').dropna()
                arr  = nums.values
                info.update({
                    'min':    _safe(float(arr.min())),
                    'max':    _safe(float(arr.max())),
                    'mean':   _safe(float(arr.mean())),
                    'median': _safe(float(np.median(arr))),
                    'std':    _safe(float(arr.std())),
                    'q1':     _safe(float(np.percentile(arr, 25))),
                    'q3':     _safe(float(np.percentile(arr, 75))),
                    'skew':   _safe(float(scipy_stats.skew(arr))) if len(arr) > 2 else 0,
                    'kurt':   _safe(float(scipy_stats.kurtosis(arr))) if len(arr) > 2 else 0,
                    'outlier_count': int(_iqr_outliers(arr)),
                    'hist':   _histogram(arr),
                })
            else:
                freq = vals.astype(str).value_counts()
                info.update({
                    'top':   str(freq.index[0]) if len(freq) else '',
                    'top_n': int(freq.iloc[0]) if len(freq) else 0,
                    'freq':  [[str(k), int(v)] for k, v in freq.head(12).items()],
                })

            result[col] = info
        return result

    @staticmethod
    def _infer_dtype(s: pd.Series, uniq: int) -> str:
        vals     = s.dropna()
        n        = len(vals)
        if n == 0:
            return 'unknown'
        nums     = pd.to_numeric(vals, errors='coerce')
        num_ratio = nums.notna().mean()
        if num_ratio > 0.85:
            if uniq <= 2:
                return 'boolean'
            if uniq <= 15 and uniq / max(n, 1) < 0.12:
                return 'ordinal'
            return 'numeric'
        str_vals = vals.astype(str).str.lower()
        if uniq <= 2 and str_vals.isin(['yes','no','true','false','0','1']).all():
            return 'boolean'
        if uniq / max(n, 1) < 0.20 and uniq <= 30:
            return 'categorical'
        return 'text'


# ── helpers ──────────────────────────────────────────────────────────────
def _safe(v):
    if v != v or v == float('inf') or v == float('-inf'):
        return None
    return round(v, 4)

def _iqr_outliers(arr):
    if len(arr) < 4:
        return 0
    q1, q3 = np.percentile(arr, [25, 75])
    iqr     = q3 - q1
    lo, hi  = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return int(((arr < lo) | (arr > hi)).sum())

def _histogram(arr, bins=12):
    if len(arr) == 0:
        return {'labels': [], 'counts': []}
    mn, mx   = arr.min(), arr.max()
    step     = (mx - mn) / bins if mx != mn else 1
    edges    = [mn + i * step for i in range(bins + 1)]
    counts   = [0] * bins
    for v in arr:
        idx = min(bins - 1, int((v - mn) / step))
        counts[idx] += 1
    labels = [round(edges[i], 2) for i in range(bins)]
    return {'labels': labels, 'counts': counts}
