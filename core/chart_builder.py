import numpy as np
import pandas as pd
from itertools import combinations

PALETTE = [
    '#6366f1','#14b8a6','#f59e0b','#f43f5e','#10b981',
    '#8b5cf6','#06b6d4','#ec4899','#84cc16','#f97316',
]

def _rgba(hex_c: str, a: float) -> str:
    h = hex_c.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f'rgba({r},{g},{b},{a})'

def _pearson(a, b):
    n = min(len(a), len(b))
    if n < 2:
        return 0.0
    a, b = np.array(a[:n], float), np.array(b[:n], float)
    ma, mb = a.mean(), b.mean()
    num  = ((a - ma) * (b - mb)).sum()
    den  = np.sqrt(((a - ma)**2).sum() * ((b - mb)**2).sum())
    return float(num / den) if den else 0.0

def _bins(arr, n=12):
    if len(arr) == 0:
        return [], []
    mn, mx = arr.min(), arr.max()
    step = (mx - mn) / n if mx != mn else 1
    counts = [0] * n
    labels = [round(mn + i * step, 2) for i in range(n)]
    for v in arr:
        idx = min(n - 1, int((v - mn) / step))
        counts[idx] += 1
    return labels, counts

def _safe(v):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return None
    return round(float(v), 4) if isinstance(v, float) else v


class ChartBuilder:
    def __init__(self, df: pd.DataFrame, stats: dict):
        self.df    = df
        self.stats = stats
        self.nc    = [c for c, s in stats.items() if s['dtype'] in ('numeric', 'ordinal')]
        self.cc    = [c for c, s in stats.items() if s['dtype'] == 'categorical']
        self.bc    = [c for c, s in stats.items() if s['dtype'] == 'boolean']

    def build(self, ctype: str) -> list:
        if ctype == '1col':
            return self._one_col()
        if ctype == '2col':
            return self._two_col()
        if ctype == 'multi':
            return self._multi_col()
        return []

    # ─── 1-column ───────────────────────────────────────────────
    def _one_col(self) -> list:
        charts = []
        for i, col in enumerate(self.nc):
            s   = self.stats[col]
            arr = np.array(self.df[col].dropna().tolist(), dtype=float)
            lbls, cts = _bins(arr, 12)
            mean, med = s.get('mean', 0), s.get('median', 0)
            std_v     = s.get('std', 1) or 1
            skew      = 'right-skewed' if mean > med + std_v * 0.2 else \
                        'left-skewed'  if mean < med - std_v * 0.2 else 'symmetric'
            cv        = round(std_v / abs(mean) * 100, 1) if mean else 0
            c         = PAL(i)
            charts.append({
                'id':    f'c1n_{_safe_id(col)}',
                'title': col,
                'sub':   f'{s["dtype"]} · {s["unique"]} unique · [{_sf(s["min"])}, {_sf(s["max"])}]',
                'type':  'histogram',
                'data': {
                    'type': 'bar',
                    'data': {
                        'labels': lbls,
                        'datasets': [{
                            'data': cts,
                            'backgroundColor': _rgba(c, 0.72),
                            'borderColor': c,
                            'borderWidth': 1,
                            'borderRadius': 4,
                        }],
                    },
                    'options': _chart_opts(legend=False),
                },
                'insight': (
                    f"<b>{col}</b> spans <b>{_sf(s['min'])} – {_sf(s['max'])}</b> with "
                    f"mean <b>{_sf(s['mean'])}</b> and median <b>{_sf(s['median'])}</b>. "
                    f"Distribution is <b>{skew}</b> (CV={cv}%). "
                    + (f"⚠ <b>{s['outlier_count']} outliers</b> beyond IQR bounds."
                       if s.get('outlier_count', 0) else "No significant outliers.")
                ),
                'insight_type': 'warn' if s.get('outlier_count', 0) > len(self.df) * 0.05 else 'good',
            })

        for i, col in enumerate(self.cc + self.bc):
            s    = self.stats[col]
            freq = s.get('freq', [])[:8]
            lbls = [r[0] for r in freq]
            cts  = [r[1] for r in freq]
            top  = freq[0] if freq else ['N/A', 0]
            top_pct = round(top[1] / len(self.df) * 100, 1) if freq else 0
            is_small = len(freq) <= 4
            colors   = [_rgba(PAL(j), 0.8) for j in range(len(freq))]
            charts.append({
                'id':    f'c1c_{_safe_id(col)}',
                'title': col,
                'sub':   f'{s["dtype"]} · {s["unique"]} categories',
                'type':  'doughnut' if is_small else 'bar_cat',
                'data': {
                    'type': 'doughnut' if is_small else 'bar',
                    'data': {
                        'labels': lbls,
                        'datasets': [{
                            'data': cts,
                            'backgroundColor': colors,
                            'borderColor':     [PAL(j) for j in range(len(freq))],
                            'borderWidth': 1,
                            'borderRadius': 0 if is_small else 4,
                        }],
                    },
                    'options': _chart_opts(legend=is_small, legend_pos='right'),
                },
                'insight': (
                    f"<b>{col}</b> has <b>{s['unique']} categories</b>. "
                    f"Top: <b>\"{top[0]}\"</b> ({top_pct}% of rows). "
                    + ("⚠ High dominance — class imbalance may skew grouped analyses."
                       if top_pct > 60 else "Category spread is reasonable for analysis.")
                ),
                'insight_type': 'warn' if top_pct > 60 else 'good',
            })
        return charts

    # ─── 2-column ───────────────────────────────────────────────
    def _two_col(self) -> list:
        charts = []
        # num × num scatter
        for i, (c1, c2) in enumerate(list(combinations(self.nc, 2))[:6]):
            a1 = np.array(self.df[c1].dropna().tolist(), float)
            a2 = np.array(self.df[c2].dropna().tolist(), float)
            n  = min(len(a1), len(a2), 150)
            r  = _pearson(a1[:n], a2[:n])
            pts = [{'x': _safe(float(a1[k])), 'y': _safe(float(a2[k]))} for k in range(n)]
            str_r = 'strong' if abs(r) > 0.7 else 'moderate' if abs(r) > 0.4 else 'weak'
            dir_r = 'positive' if r > 0 else 'negative'
            c     = PAL(i)
            charts.append({
                'id':    f'c2nn_{_safe_id(c1)}_{_safe_id(c2)}',
                'title': f'{c1} vs {c2}',
                'sub':   'numeric × numeric · scatter',
                'badge': f'r={r:.2f}',
                'badge_color': '#10b981' if abs(r) > 0.6 else '#f59e0b' if abs(r) > 0.3 else '#64748b',
                'type':  'scatter',
                'data': {
                    'type': 'scatter',
                    'data': {'datasets': [{'data': pts, 'backgroundColor': _rgba(c, 0.45), 'borderColor': c, 'pointRadius': 3}]},
                    'options': _chart_opts(legend=False, x_label=c1, y_label=c2),
                },
                'insight': (
                    f"Pearson r = <b>{r:.3f}</b> — <b>{str_r} {dir_r}</b> relationship. "
                    + (f"As <b>{c1}</b> increases, <b>{c2}</b> tends to {'increase' if r > 0 else 'decrease'}."
                       if abs(r) > 0.5 else f"<b>{c1}</b> and <b>{c2}</b> show limited linear dependence.")
                ),
                'insight_type': 'good' if abs(r) > 0.6 else 'info',
            })

        # cat × num group bar
        pairs_cn = [(cat, num) for cat in self.cc for num in self.nc[:3]][:6]
        for cat, num in pairs_cn:
            groups   = self.df.groupby(str(cat))[num].mean().sort_values(ascending=False).head(8)
            g_labels = list(groups.index.astype(str))
            g_values = [_safe(float(v)) for v in groups.values]
            best, worst = g_labels[0], g_labels[-1]
            spread  = round(float(groups.max() - groups.min()), 2)
            colors  = [_rgba(PAL(j), 0.75) for j in range(len(g_labels))]
            charts.append({
                'id':    f'c2cn_{_safe_id(cat)}_{_safe_id(num)}',
                'title': f'{cat} → {num}',
                'sub':   'categorical × numeric · group bar',
                'type':  'bar_group',
                'data': {
                    'type': 'bar',
                    'data': {
                        'labels': g_labels,
                        'datasets': [{'label': f'Mean {num}', 'data': g_values,
                                      'backgroundColor': colors,
                                      'borderColor': [PAL(j) for j in range(len(g_labels))],
                                      'borderWidth': 1, 'borderRadius': 4}],
                    },
                    'options': _chart_opts(legend=False),
                },
                'insight': (
                    f"<b>{cat}</b> groups show distinct <b>{num}</b> averages. "
                    f"<b>{best}</b> leads ({_sf(float(groups.max()))}), "
                    f"<b>{worst}</b> is lowest ({_sf(float(groups.min()))}). "
                    f"Spread of {spread} suggests <b>meaningful segmentation</b>."
                ),
                'insight_type': 'info',
            })

        # cat × cat stacked bar
        for i, (c1, c2) in enumerate(list(combinations(self.cc, 2))[:4]):
            v1 = list(self.df[c1].astype(str).value_counts().head(6).index)
            v2 = list(self.df[c2].astype(str).value_counts().head(5).index)
            datasets = []
            for j, cv in enumerate(v2):
                row = [int(((self.df[c1].astype(str) == r1) & (self.df[c2].astype(str) == cv)).sum())
                       for r1 in v1]
                datasets.append({
                    'label': cv, 'data': row,
                    'backgroundColor': _rgba(PAL(j), 0.75),
                    'borderColor': PAL(j), 'borderWidth': 1, 'borderRadius': 2,
                })
            charts.append({
                'id':    f'c2cc_{_safe_id(c1)}_{_safe_id(c2)}',
                'title': f'{c1} by {c2}',
                'sub':   'categorical × categorical · stacked bar',
                'type':  'stacked',
                'data': {
                    'type': 'bar',
                    'data': {'labels': v1, 'datasets': datasets},
                    'options': _chart_opts(stacked=True, legend=True, legend_pos='right'),
                },
                'insight': (
                    f"Cross-analysis of <b>{c1}</b> and <b>{c2}</b>. "
                    "Unequal stacked proportions across groups indicate a "
                    "<b>dependency between these two categorical variables</b>."
                ),
                'insight_type': 'info',
            })
        return charts

    # ─── multi-column ────────────────────────────────────────────
    def _multi_col(self) -> list:
        charts = []

        # Correlation heatmap — data only (rendered as custom grid in JS)
        if len(self.nc) >= 2:
            matrix = []
            for c1 in self.nc:
                row = []
                for c2 in self.nc:
                    if c1 == c2:
                        row.append(1.0)
                    else:
                        a1 = np.array(self.df[c1].dropna().tolist(), float)
                        a2 = np.array(self.df[c2].dropna().tolist(), float)
                        row.append(round(_pearson(a1, a2), 3))
                matrix.append(row)
            high = [(self.nc[i], self.nc[j], matrix[i][j])
                    for i in range(len(self.nc)) for j in range(i+1, len(self.nc))
                    if abs(matrix[i][j]) > 0.4]
            high.sort(key=lambda x: abs(x[2]), reverse=True)
            charts.append({
                'id':    'c_corr',
                'title': 'Correlation Matrix',
                'sub':   f'{len(self.nc)} numeric columns',
                'type':  'heatmap',
                'cols':  self.nc,
                'matrix': matrix,
                'insight': (
                    '<b>Key correlations:</b> ' +
                    ' · '.join(f'<b>{a}↔{b}</b> (r={r:.2f}, {"strong" if abs(r) > 0.7 else "moderate"})'
                                for a, b, r in high[:4])
                    if high else 'No strong correlations detected — numeric columns are largely independent.'
                ) + ' — Blue=positive, Red=negative.',
                'insight_type': 'good',
            })

        # Bubble chart (3 variables)
        if len(self.nc) >= 2 and self.cc:
            c1, c2, cat = self.nc[0], self.nc[1], self.cc[0]
            c3 = self.nc[2] if len(self.nc) > 2 else None
            cat_vals = list(self.df[cat].astype(str).value_counts().head(6).index)
            datasets = []
            for j, cv in enumerate(cat_vals):
                sub_df = self.df[self.df[cat].astype(str) == cv].head(50)
                if c3:
                    mx3 = float(self.df[c3].max()) or 1
                    pts = [{'x': _safe(float(r[c1])), 'y': _safe(float(r[c2])),
                            'r': max(3, min(18, float(r[c3]) / mx3 * 14))}
                           for _, r in sub_df.iterrows()
                           if pd.notna(r[c1]) and pd.notna(r[c2])]
                else:
                    pts = [{'x': _safe(float(r[c1])), 'y': _safe(float(r[c2])), 'r': 5}
                           for _, r in sub_df.iterrows()
                           if pd.notna(r[c1]) and pd.notna(r[c2])]
                datasets.append({'label': cv, 'data': pts,
                                 'backgroundColor': _rgba(PAL(j), 0.5),
                                 'borderColor': PAL(j), 'borderWidth': 1})
            charts.append({
                'id':    'c_bubble',
                'title': f'{c1} × {c2} by {cat}',
                'sub':   f'bubble: x={c1}, y={c2}, color={cat}' + (f', size={c3}' if c3 else ''),
                'type':  'bubble',
                'data': {
                    'type': 'bubble',
                    'data': {'datasets': datasets},
                    'options': _chart_opts(legend=True, legend_pos='right', x_label=c1, y_label=c2),
                },
                'insight': (
                    f"3-variable view: <b>{c1}</b> (x) × <b>{c2}</b> (y), color = <b>{cat}</b>"
                    + (f", size = <b>{c3}</b>" if c3 else '') +
                    ". Cluster separation by color reveals group-level patterns in the numeric space."
                ),
                'insight_type': 'info',
            })

        # Normalized multi-series line
        if len(self.nc) >= 3:
            n = min(len(self.df), 80)
            labels = list(range(1, n + 1))
            datasets = []
            for i, col in enumerate(self.nc[:7]):
                vals = self.df[col].iloc[:n].values.astype(float)
                mn, mx = vals.min(), vals.max()
                norm = ((vals - mn) / (mx - mn)).tolist() if mx != mn else [0.0] * n
                datasets.append({'label': col, 'data': [round(v, 3) for v in norm],
                                 'borderColor': PAL(i), 'backgroundColor': 'transparent',
                                 'borderWidth': 2, 'pointRadius': 0, 'tension': 0.4})
            charts.append({
                'id':    'c_multiline',
                'title': f'All {len(self.nc)} Numeric Columns — Normalized Trends',
                'sub':   'shape comparison, values normalized to [0, 1]',
                'type':  'multiline',
                'data': {
                    'type': 'line',
                    'data': {'labels': labels, 'datasets': datasets},
                    'options': _chart_opts(legend=True, legend_pos='right',
                                           x_display=False, y_label='Normalized [0–1]'),
                },
                'insight': (
                    f"Normalized trends across {n} rows for all <b>{len(self.nc)} numeric columns</b>. "
                    "Columns moving in parallel share a common driver or are correlated. "
                    "<b>Diverging patterns</b> indicate independent variation."
                ),
                'insight_type': 'info',
            })

        # 3-column grouped bar
        if len(self.cc) >= 2 and self.nc:
            c1, c2, num = self.cc[0], self.cc[1], self.nc[0]
            v1 = list(self.df[c1].astype(str).value_counts().head(6).index)
            v2 = list(self.df[c2].astype(str).value_counts().head(5).index)
            datasets = []
            for j, cv in enumerate(v2):
                means = []
                for r1 in v1:
                    sub = self.df[(self.df[c1].astype(str) == r1) &
                                  (self.df[c2].astype(str) == cv)][num]
                    means.append(_safe(float(sub.mean())) if len(sub) else 0)
                datasets.append({'label': cv, 'data': means,
                                 'backgroundColor': _rgba(PAL(j), 0.75),
                                 'borderColor': PAL(j), 'borderWidth': 1, 'borderRadius': 3})
            charts.append({
                'id':    'c_grp3',
                'title': f'Mean {num} by {c1} and {c2}',
                'sub':   '3-column grouped bar',
                'type':  'grouped3',
                'data': {
                    'type': 'bar',
                    'data': {'labels': v1, 'datasets': datasets},
                    'options': _chart_opts(legend=True, legend_pos='right'),
                },
                'insight': (
                    f"Grouped analysis reveals <b>interaction effects</b> between "
                    f"<b>{c1}</b> and <b>{c2}</b> on <b>{num}</b>. "
                    "Unequal bar heights across color groups indicate the two categorical variables "
                    "<b>jointly influence</b> the numeric outcome."
                ),
                'insight_type': 'info',
            })

        return charts


# ── helpers ──────────────────────────────────────────────────────────
def PAL(i): return PALETTE[i % len(PALETTE)]

def _safe_id(s): return str(s).replace(' ', '_').replace('-', '_')[:30]

def _sf(v, dp=2):
    if v is None: return 'N/A'
    try: return str(round(float(v), dp))
    except: return str(v)

def _chart_opts(legend=True, legend_pos='top', stacked=False,
                x_label=None, y_label=None, x_display=True):
    opts = {
        'responsive': True,
        'plugins': {
            'legend': {'display': legend, 'position': legend_pos,
                       'labels': {'font': {'size': 10}, 'boxWidth': 10}},
        },
        'scales': {
            'x': {'stacked': stacked, 'display': x_display,
                  'ticks': {'font': {'size': 9}},
                  **(({'title': {'display': True, 'text': x_label, 'font': {'size': 10}}}) if x_label else {})},
            'y': {'stacked': stacked, 'ticks': {'font': {'size': 9}},
                  **(({'title': {'display': True, 'text': y_label, 'font': {'size': 10}}}) if y_label else {})},
        },
    }
    return opts
