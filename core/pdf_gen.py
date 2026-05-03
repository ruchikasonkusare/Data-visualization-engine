"""
PDF Generator for EDA Pro
Uses ReportLab Platypus for a multi-page structured report.
"""
import os
import io
import tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import cm

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, Image, KeepTogether
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics import renderPDF

# ── Theme colours ─────────────────────────────────────────────────────────────
BG     = colors.HexColor('#07090f')
SURF   = colors.HexColor('#0f1420')
SURF2  = colors.HexColor('#161d2e')
ACC    = colors.HexColor('#6366f1')
TEAL   = colors.HexColor('#0d9488')
GRN    = colors.HexColor('#059669')
AMB    = colors.HexColor('#d97706')
ROSE   = colors.HexColor('#e11d48')
SKY    = colors.HexColor('#0284c7')
WHITE  = colors.white
TX     = colors.HexColor('#f0f4ff')
TX2    = colors.HexColor('#8899b4')
TX3    = colors.HexColor('#4d607a')
BORDER = colors.HexColor('#1a2540')

PALETTE_HEX = [
    '#6366f1','#14b8a6','#f59e0b','#f43f5e','#10b981',
    '#8b5cf6','#06b6d4','#ec4899','#84cc16','#f97316',
]

def _hex(h): return colors.HexColor(h)
def _mpl_col(i): return PALETTE_HEX[i % len(PALETTE_HEX)]


class PDFGenerator:
    def __init__(self, session: dict):
        self.sess     = session
        self.df       = session['df_clean']
        self.df_raw   = session['df_raw']
        self.stats    = session['stats']
        self.log      = session['log']
        self.nc       = [c for c,s in self.stats.items() if s['dtype'] in ('numeric','ordinal')]
        self.cc       = [c for c,s in self.stats.items() if s['dtype'] == 'categorical']
        self.tmpfiles = []

    # ── Public entry ──────────────────────────────────────────────────────────
    def generate(self) -> str:
        tmp = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
        tmp.close()
        path = tmp.name

        doc = SimpleDocTemplate(
            path,
            pagesize=A4,
            leftMargin=15*mm, rightMargin=15*mm,
            topMargin=15*mm,  bottomMargin=15*mm,
        )
        story = []
        story += self._cover()
        story += self._cleaning_section()
        story += self._profile_section()
        story += self._charts_1col()
        story += self._charts_2col()
        story += self._charts_multi()
        story += self._report_section()

        doc.build(story, onFirstPage=self._page_header_footer,
                  onLaterPages=self._page_header_footer)

        # clean up matplotlib temp files
        for f in self.tmpfiles:
            try: os.unlink(f)
            except: pass
        return path

    # ── Page template ─────────────────────────────────────────────────────────
    def _page_header_footer(self, canvas, doc):
        W, H = A4
        canvas.saveState()
        # dark background
        canvas.setFillColor(BG)
        canvas.rect(0, 0, W, H, fill=1, stroke=0)
        # top bar
        canvas.setFillColor(SURF)
        canvas.rect(0, H-12*mm, W, 12*mm, fill=1, stroke=0)
        canvas.setFillColor(ACC)
        canvas.rect(0, H-12.5*mm, W, 0.8*mm, fill=1, stroke=0)
        # logo text
        canvas.setFillColor(TX)
        canvas.setFont('Helvetica-Bold', 9)
        canvas.drawString(15*mm, H-8*mm, 'EDA Pro')
        canvas.setFillColor(TX2)
        canvas.setFont('Helvetica', 8)
        canvas.drawString(30*mm, H-8*mm, '· Exploratory Data Analysis Report')
        # page number
        canvas.setFillColor(TX3)
        canvas.setFont('Helvetica', 7)
        canvas.drawRightString(W-15*mm, H-8*mm, f'Page {doc.page}')
        # bottom bar
        canvas.setFillColor(SURF)
        canvas.rect(0, 0, W, 8*mm, fill=1, stroke=0)
        canvas.setFillColor(TX3)
        canvas.setFont('Helvetica', 6.5)
        from datetime import date
        canvas.drawString(15*mm, 3*mm, f'Generated {date.today().strftime("%B %d, %Y")}  ·  {len(self.df):,} rows · {len(self.df.columns)} columns')
        canvas.restoreState()

    # ── Styles ────────────────────────────────────────────────────────────────
    def _s(self):
        base = getSampleStyleSheet()
        def ps(name, **kw):
            return ParagraphStyle(name, **kw)
        return {
            'h1':  ps('h1', fontName='Helvetica-Bold', fontSize=20, textColor=TX, spaceAfter=4),
            'h2':  ps('h2', fontName='Helvetica-Bold', fontSize=14, textColor=TX, spaceAfter=3),
            'h3':  ps('h3', fontName='Helvetica-Bold', fontSize=11, textColor=TX, spaceAfter=2),
            'h4':  ps('h4', fontName='Helvetica-Bold', fontSize=9,  textColor=TX2, spaceAfter=1),
            'body':ps('body', fontName='Helvetica',     fontSize=8.5, textColor=TX2, leading=13, spaceAfter=2),
            'mono':ps('mono', fontName='Courier',       fontSize=8,   textColor=colors.HexColor('#a5b4fc'), spaceAfter=1),
            'ins': ps('ins',  fontName='Helvetica',     fontSize=8,   textColor=TX2, leading=12,
                      leftIndent=8, spaceAfter=2),
            'cap': ps('cap',  fontName='Helvetica',     fontSize=7,   textColor=TX3, spaceAfter=1),
            'sec': ps('sec',  fontName='Helvetica-Bold',fontSize=10,  textColor=ACC, spaceAfter=2),
            'cov_big': ps('cov_big', fontName='Helvetica-Bold', fontSize=28, textColor=TX, spaceAfter=6),
            'cov_sub': ps('cov_sub', fontName='Helvetica',      fontSize=11, textColor=TX2, spaceAfter=3),
        }

    def _hr(self, color=BORDER):
        return HRFlowable(width='100%', thickness=0.5, color=color, spaceAfter=6, spaceBefore=4)

    def _space(self, h=4):
        return Spacer(1, h*mm)

    def _section_title(self, text, sub='', dot_color=ACC):
        S = self._s()
        items = [Paragraph(text, S['h2'])]
        if sub:
            items.append(Paragraph(sub, S['cap']))
        items.append(self._hr())
        return items

    def _insight_box(self, text, itype='info'):
        col = {'good': GRN, 'warn': AMB, 'bad': ROSE, 'info': ACC}.get(itype, ACC)
        S   = self._s()
        tbl = Table([[Paragraph(text, S['ins'])]], colWidths=['100%'])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0),(-1,-1), SURF2),
            ('LEFTPADDING', (0,0),(-1,-1), 8),
            ('RIGHTPADDING', (0,0),(-1,-1), 6),
            ('TOPPADDING', (0,0),(-1,-1), 6),
            ('BOTTOMPADDING', (0,0),(-1,-1), 6),
            ('LINEBEFORE', (0,0),(0,-1), 2.5, col),
            ('ROUNDEDCORNERS', [3]),
        ]))
        return tbl

    def _stat_cards(self, items):
        """items = list of (label, value, color)"""
        S    = self._s()
        cols = []
        for lbl, val, col in items:
            inner = Table([[Paragraph(lbl.upper(), S['cap'])],
                           [Paragraph(str(val), ParagraphStyle('sv', fontName='Helvetica-Bold',
                                                                fontSize=16, textColor=col))]],
                          colWidths=['100%'])
            inner.setStyle(TableStyle([
                ('BACKGROUND', (0,0),(-1,-1), SURF2),
                ('LEFTPADDING', (0,0),(-1,-1), 8),
                ('TOPPADDING', (0,0),(-1,-1), 6),
                ('BOTTOMPADDING', (0,0),(-1,-1), 6),
                ('ROUNDEDCORNERS', [3]),
            ]))
            cols.append(inner)
        n     = len(cols)
        W     = (180 - (n-1)*3) / n
        outer = Table([cols], colWidths=[W*mm]*n, rowHeights=None)
        outer.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),2),
                                   ('RIGHTPADDING',(0,0),(-1,-1),2)]))
        return outer

    # ── Cover ─────────────────────────────────────────────────────────────────
    def _cover(self):
        S = self._s()
        from datetime import date
        dups  = next((l['count'] for l in self.log if l['type']=='dup'), 0)
        nulls = sum(l['count'] for l in self.log if l['type']=='impute')

        story = [
            self._space(8),
            Paragraph('EDA Pro', S['cov_big']),
            Paragraph('Exploratory Data Analysis Report', S['cov_sub']),
            Paragraph(f'Generated on {date.today().strftime("%B %d, %Y")}', S['cap']),
            self._space(6),
            self._hr(ACC),
            self._space(3),
            self._stat_cards([
                ('Total rows', f'{len(self.df):,}', GRN),
                ('Columns',    len(self.df.columns),  ACC),
                ('Dups removed', dups,  AMB if dups else GRN),
                ('Nulls imputed', nulls, AMB if nulls else GRN),
                ('Numeric cols', len(self.nc), TEAL),
                ('Categorical cols', len(self.cc), SKY),
            ]),
            self._space(6),
        ]

        # column list
        story.append(Paragraph('Columns Profiled', S['h3']))
        story.append(self._space(2))
        for i, col in enumerate(self.df.columns):
            s   = self.stats.get(col, {})
            dt  = s.get('dtype', 'unknown')
            col_c = {'numeric': '#14b8a6', 'ordinal': '#14b8a6',
                     'categorical': '#f59e0b', 'boolean': '#f43f5e'}.get(dt, '#64748b')
            story.append(Paragraph(
                f'<font color="{col_c}">■</font> <font color="#f0f4ff">{col}</font>'
                f'<font color="#4d607a">  [{dt}  ·  {s.get("unique","?")} unique]</font>',
                ParagraphStyle('cl', fontName='Courier', fontSize=8, leading=12, spaceAfter=1)
            ))
        story += [self._space(4), PageBreak()]
        return story

    # ── Cleaning ──────────────────────────────────────────────────────────────
    def _cleaning_section(self):
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Data Cleaning Report',
                                     f'{len(self.log)} automated operations performed', TEAL)

        # summary cards
        dups  = next((l['count'] for l in self.log if l['type']=='dup'), 0)
        nulls = sum(l['count'] for l in self.log if l['type']=='impute')
        drops = sum(1 for l in self.log if l['type']=='drop')
        outs  = sum(l['count'] for l in self.log if l['type']=='outlier')
        story += [
            self._stat_cards([
                ('Original rows', f'{len(self.df_raw):,}', TX2),
                ('Cleaned rows',  f'{len(self.df):,}',     GRN),
                ('Dups removed',  dups,                     AMB if dups else GRN),
                ('Nulls imputed', nulls,                    AMB if nulls else GRN),
                ('Cols dropped',  drops,                    ROSE if drops else GRN),
                ('Outliers flagged', outs,                  AMB if outs else GRN),
            ]),
            self._space(4),
        ]

        # log table
        tbl_data = [['Type', 'Target', 'Count', 'Action', 'Status']]
        for l in self.log:
            status_str = '✓ Done' if l['ok'] is True else '✗ Removed' if l['ok'] is False else '⚠ Flagged'
            status_col = GRN if l['ok'] is True else ROSE if l['ok'] is False else AMB
            tbl_data.append([
                Paragraph(l['type'].capitalize(), S['body']),
                Paragraph(l['label'][:40], S['mono']),
                Paragraph(str(l['count']), S['mono']),
                Paragraph(l['action'][:80], S['cap']),
                Paragraph(status_str, ParagraphStyle('st', fontName='Helvetica-Bold',
                                                      fontSize=8, textColor=status_col)),
            ])
        if len(tbl_data) == 1:
            tbl_data.append([Paragraph('Dataset passed all quality checks — no cleaning needed.', S['body'])] + ['','','',''])

        tbl = Table(tbl_data, colWidths=[22*mm, 38*mm, 14*mm, 72*mm, 18*mm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0),(-1,0), SURF2),
            ('TEXTCOLOR',  (0,0),(-1,0), TX3),
            ('FONTNAME',   (0,0),(-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0),(-1,0), 7),
            ('BACKGROUND', (0,1),(-1,-1), SURF),
            ('ROWBACKGROUNDS', (0,1),(-1,-1), [SURF, SURF2]),
            ('GRID', (0,0),(-1,-1), 0.3, BORDER),
            ('LEFTPADDING', (0,0),(-1,-1), 5),
            ('RIGHTPADDING',(0,0),(-1,-1), 4),
            ('TOPPADDING',  (0,0),(-1,-1), 4),
            ('BOTTOMPADDING',(0,0),(-1,-1), 4),
            ('ROUNDEDCORNERS', [2]),
        ]))
        story += [tbl, self._space(4)]

        # strategy boxes
        story.append(Paragraph('Imputation Strategies Applied', S['h3']))
        strats = [
            ('Numeric / Ordinal nulls', 'Median fill — robust to outliers and skewed distributions.', GRN),
            ('Categorical nulls', 'Mode fill — most frequent category used as replacement.', TEAL),
            ('High-missing columns (>70%)', 'Column dropped — too sparse to salvage safely.', ROSE),
            ('Outlier detection', 'IQR 1.5× method — outliers flagged but not removed.', AMB),
        ]
        rows = []
        for title, desc, col in strats:
            cell = Table([[Paragraph(title, ParagraphStyle('st', fontName='Helvetica-Bold',
                                                            fontSize=8, textColor=col)),
                           Paragraph(desc, S['cap'])]], colWidths=[40*mm, 56*mm])
            cell.setStyle(TableStyle([
                ('BACKGROUND', (0,0),(-1,-1), SURF2),
                ('LINEBEFORE', (0,0),(0,-1), 2, col),
                ('LEFTPADDING', (0,0),(-1,-1), 6),
                ('TOPPADDING', (0,0),(-1,-1), 5),
                ('BOTTOMPADDING', (0,0),(-1,-1), 5),
                ('ROUNDEDCORNERS', [2]),
            ]))
            rows.append(cell)
        outer = Table([rows[:2], rows[2:]], colWidths=[99*mm, 99*mm])
        outer.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),2),
                                   ('RIGHTPADDING',(0,0),(-1,-1),2),
                                   ('TOPPADDING',(0,0),(-1,-1),2),
                                   ('BOTTOMPADDING',(0,0),(-1,-1),2)]))
        story += [self._space(2), outer, self._space(3), PageBreak()]
        return story

    # ── Column Profiles ───────────────────────────────────────────────────────
    def _profile_section(self):
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Column Profiles',
                                     f'Type detection, completeness, and stats for all {len(self.df.columns)} columns')

        hdr = ['Column', 'Type', 'Unique', 'Missing', 'Min / Max / Mean', 'Std / Top Value', 'Outliers']
        cw  = [32,18,14,16,36,34,16]
        rows = [hdr]
        for col in self.df.columns:
            s    = self.stats.get(col, {})
            dt   = s.get('dtype', '?')
            mp   = s.get('missing_pct', 0)
            mc   = ROSE if mp > 20 else AMB if mp > 5 else TX2
            if s.get('nums') is not None or s.get('min') is not None:
                stat_a = f"{_sf(s.get('min'))} / {_sf(s.get('max'))} / {_sf(s.get('mean'))}"
                stat_b = str(_sf(s.get('std')))
                out_c  = str(s.get('outlier_count', '–'))
            else:
                stat_a = s.get('top', '')[:22]
                stat_b = f"freq: {s.get('top_n','')}"
                out_c  = '–'
            rows.append([
                Paragraph(col[:26], S['mono']),
                Paragraph(dt, ParagraphStyle('tp', fontName='Helvetica-Bold', fontSize=7,
                                              textColor={'numeric':TEAL,'ordinal':TEAL,
                                                         'categorical':AMB,'boolean':ROSE}.get(dt, TX3))),
                str(s.get('unique','?')),
                Paragraph(f'{mp}%', ParagraphStyle('mp', fontName='Helvetica-Bold', fontSize=8,
                                                    textColor=mc)),
                Paragraph(stat_a, S['cap']),
                Paragraph(stat_b, S['cap']),
                Paragraph(out_c, ParagraphStyle('oc', fontName='Helvetica-Bold', fontSize=8,
                                                 textColor=AMB if out_c not in ('–','0') else TX3)),
            ])

        tbl = Table(rows, colWidths=[c*mm for c in cw])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0),(-1,0), SURF2),
            ('TEXTCOLOR',  (0,0),(-1,0), TX3),
            ('FONTNAME',   (0,0),(-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0),(-1,0), 7),
            ('ROWBACKGROUNDS', (0,1),(-1,-1), [SURF, SURF2]),
            ('GRID', (0,0),(-1,-1), 0.3, BORDER),
            ('LEFTPADDING', (0,0),(-1,-1), 4),
            ('RIGHTPADDING',(0,0),(-1,-1), 3),
            ('TOPPADDING',  (0,0),(-1,-1), 4),
            ('BOTTOMPADDING',(0,0),(-1,-1), 4),
        ]))
        story += [tbl, self._space(4)]

        # detailed numeric cards
        for col in self.nc:
            s = self.stats.get(col, {})
            mean, med, std_v = s.get('mean',0), s.get('median',0), s.get('std',1) or 1
            skew_lbl = 'Right-skewed ▶' if mean > med + std_v*0.2 else \
                       'Left-skewed ◀'  if mean < med - std_v*0.2 else 'Symmetric ≈'
            cv = round(std_v / abs(mean) * 100, 1) if mean else 0
            stats_row = [
                ('Min', _sf(s.get('min'))),
                ('Max', _sf(s.get('max'))),
                ('Mean', _sf(mean)),
                ('Median', _sf(med)),
                ('Std Dev', _sf(std_v)),
                ('CV', f'{cv}%'),
            ]
            cells = []
            for lbl, val in stats_row:
                c = Table([[Paragraph(lbl, S['cap'])],
                            [Paragraph(str(val), ParagraphStyle('mv', fontName='Helvetica-Bold',
                                                                  fontSize=10, textColor=ACC))]],
                           colWidths=['100%'])
                c.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1), SURF2),
                                        ('LEFTPADDING',(0,0),(-1,-1),5),
                                        ('TOPPADDING',(0,0),(-1,-1),4),
                                        ('BOTTOMPADDING',(0,0),(-1,-1),4),
                                        ('ROUNDEDCORNERS',[2])]))
                cells.append(c)
            card = KeepTogether([
                Paragraph(f'<font color="#a5b4fc">◆</font> {col}', S['h4']),
                Table([cells], colWidths=[30*mm]*6,
                      style=[('LEFTPADDING',(0,0),(-1,-1),2),('RIGHTPADDING',(0,0),(-1,-1),2)]),
                Paragraph(f'Shape: {skew_lbl}  ·  CV: {cv}%'
                          + (f'  ·  ⚠ {s["outlier_count"]} outliers' if s.get('outlier_count') else ''),
                           S['cap']),
                self._space(3),
            ])
            story.append(card)

        story += [PageBreak()]
        return story

    # ── Charts 1-col ──────────────────────────────────────────────────────────
    def _charts_1col(self):
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Single-Column Analysis',
                                     'Distribution and frequency charts with insights for each column independently', AMB)

        pairs = []  # (img_path, title, sub, insight, itype)

        # histograms for numeric
        for i, col in enumerate(self.nc):
            s   = self.stats[col]
            arr = np.array(self.df[col].dropna().tolist(), float)
            fig, ax = _mpl_fig()
            ax.hist(arr, bins=12, color=_mpl_col(i), alpha=0.8, edgecolor='#1a2540', linewidth=0.5)
            _style_ax(ax, col, 'Count')
            path = _save_fig(fig); self.tmpfiles.append(path)
            mean, med = s.get('mean',0), s.get('median',0)
            std_v     = s.get('std',1) or 1
            skew = 'right-skewed' if mean > med+std_v*.2 else 'left-skewed' if mean < med-std_v*.2 else 'symmetric'
            cv   = round(std_v / abs(mean) * 100, 1) if mean else 0
            ins  = (f"<b>{col}</b> spans <b>{_sf(s.get('min'))} – {_sf(s.get('max'))}</b> "
                    f"with mean <b>{_sf(mean)}</b> and median <b>{_sf(med)}</b>. "
                    f"Distribution is <b>{skew}</b> (CV={cv}%). "
                    + (f"⚠ <b>{s['outlier_count']} outliers</b> detected beyond IQR bounds."
                       if s.get('outlier_count') else "No significant outliers detected."))
            pairs.append((path, col, f'{s["dtype"]} · {s["unique"]} unique', ins,
                          'warn' if s.get('outlier_count',0) > len(self.df)*.05 else 'good'))

        # bar/pie for categorical
        for i, col in enumerate(self.cc):
            s    = self.stats[col]
            freq = s.get('freq', [])[:8]
            lbls = [r[0][:14] for r in freq]
            cts  = [r[1] for r in freq]
            fig, ax = _mpl_fig()
            bar_colors = [_mpl_col(j) for j in range(len(lbls))]
            ax.bar(range(len(lbls)), cts, color=bar_colors, alpha=0.85, edgecolor='#1a2540', linewidth=0.5)
            ax.set_xticks(range(len(lbls))); ax.set_xticklabels(lbls, rotation=25, ha='right', fontsize=7)
            _style_ax(ax, col, 'Count')
            path = _save_fig(fig); self.tmpfiles.append(path)
            top      = freq[0] if freq else ['N/A', 0]
            top_pct  = round(top[1] / len(self.df) * 100, 1) if freq else 0
            ins      = (f"<b>{col}</b> has <b>{s['unique']} categories</b>. "
                        f"Top: <b>\"{top[0]}\"</b> ({top_pct}% of rows). "
                        + ("⚠ High class dominance detected." if top_pct > 60
                           else "Category balance is reasonable."))
            pairs.append((path, col, f'{s["dtype"]} · {s["unique"]} categories', ins,
                          'warn' if top_pct > 60 else 'good'))

        story += _two_column_charts(pairs, S, self._insight_box, self._space)
        story += [PageBreak()]
        return story

    # ── Charts 2-col ──────────────────────────────────────────────────────────
    def _charts_2col(self):
        from itertools import combinations
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Two-Column Relationships',
                                     'Scatter plots, group comparisons, and cross-analyses', TEAL)
        pairs = []

        # num × num scatter
        for i, (c1, c2) in enumerate(list(combinations(self.nc, 2))[:6]):
            a1 = np.array(self.df[c1].dropna().tolist(), float)
            a2 = np.array(self.df[c2].dropna().tolist(), float)
            n  = min(len(a1), len(a2), 150)
            r  = _pearson_np(a1[:n], a2[:n])
            fig, ax = _mpl_fig()
            ax.scatter(a1[:n], a2[:n], color=_mpl_col(i), alpha=0.5, s=12, edgecolors='none')
            _style_ax(ax, c1, c2)
            path = _save_fig(fig); self.tmpfiles.append(path)
            sr   = 'strong' if abs(r)>.7 else 'moderate' if abs(r)>.4 else 'weak'
            dr   = 'positive' if r>0 else 'negative'
            ins  = (f"Pearson r = <b>{r:.3f}</b> — <b>{sr} {dr}</b> linear relationship. "
                    + (f"As <b>{c1}</b> increases, <b>{c2}</b> tends to {'increase' if r>0 else 'decrease'}."
                       if abs(r)>.5 else f"Limited linear dependence between <b>{c1}</b> and <b>{c2}</b>."))
            pairs.append((path, f'{c1} vs {c2}', 'numeric × numeric · scatter', ins,
                          'good' if abs(r)>.5 else 'info'))

        # cat × num group bar
        for cat in self.cc:
            for num in self.nc[:2]:
                if len(pairs) >= 12: break
                g   = self.df.groupby(cat)[num].mean().sort_values(ascending=False).head(8)
                fig, ax = _mpl_fig()
                bar_colors = [_mpl_col(j) for j in range(len(g))]
                ax.bar(range(len(g)), g.values, color=bar_colors, alpha=0.85,
                       edgecolor='#1a2540', linewidth=0.5)
                ax.set_xticks(range(len(g)))
                ax.set_xticklabels([str(l)[:12] for l in g.index], rotation=25, ha='right', fontsize=7)
                _style_ax(ax, cat, f'Mean {num}')
                path = _save_fig(fig); self.tmpfiles.append(path)
                best  = str(g.index[0])
                worst = str(g.index[-1])
                ins   = (f"<b>{cat}</b> groups show distinct <b>{num}</b> averages. "
                         f"<b>{best}</b> leads ({_sf(float(g.max()))}), "
                         f"<b>{worst}</b> lowest ({_sf(float(g.min()))}). "
                         f"Spread of {round(float(g.max()-g.min()),2)} indicates <b>meaningful segmentation</b>.")
                pairs.append((path, f'{cat} → {num}', 'categorical × numeric · group bar', ins, 'info'))

        # cat × cat stacked bar
        from itertools import combinations as comb
        for c1, c2 in list(comb(self.cc, 2))[:3]:
            v1 = list(self.df[c1].astype(str).value_counts().head(5).index)
            v2 = list(self.df[c2].astype(str).value_counts().head(5).index)
            fig, ax = _mpl_fig()
            bottom = np.zeros(len(v1))
            for j, cv in enumerate(v2):
                cts = np.array([int(((self.df[c1].astype(str)==r1)&(self.df[c2].astype(str)==cv)).sum()) for r1 in v1])
                ax.bar(range(len(v1)), cts, bottom=bottom, color=_mpl_col(j), alpha=0.8,
                       label=cv[:12], edgecolor='#1a2540', linewidth=0.3)
                bottom += cts
            ax.set_xticks(range(len(v1))); ax.set_xticklabels([s[:12] for s in v1], rotation=20, ha='right', fontsize=7)
            ax.legend(fontsize=6, loc='upper right')
            _style_ax(ax, c1, 'Count')
            path = _save_fig(fig); self.tmpfiles.append(path)
            ins  = (f"Cross-distribution of <b>{c1}</b> and <b>{c2}</b>. "
                    "Unequal stacked proportions across groups indicate a "
                    "<b>dependency between these two categorical variables</b>.")
            pairs.append((path, f'{c1} by {c2}', 'categorical × categorical · stacked', ins, 'info'))

        story += _two_column_charts(pairs, S, self._insight_box, self._space)
        story += [PageBreak()]
        return story

    # ── Multi-column charts ───────────────────────────────────────────────────
    def _charts_multi(self):
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Multi-Column Analysis',
                                     'Correlation heatmap, bubble charts, and multi-variable comparisons', ROSE)

        # Correlation heatmap
        if len(self.nc) >= 2:
            n  = len(self.nc)
            mat = np.zeros((n, n))
            for i, c1 in enumerate(self.nc):
                for j, c2 in enumerate(self.nc):
                    if i == j: mat[i,j] = 1.0
                    else:
                        a1 = np.array(self.df[c1].dropna().tolist(), float)
                        a2 = np.array(self.df[c2].dropna().tolist(), float)
                        mat[i,j] = _pearson_np(a1, a2)

            fig, ax = plt.subplots(figsize=(max(3, n*0.7), max(3, n*0.7)))
            fig.patch.set_facecolor('#07090f')
            ax.set_facecolor('#07090f')
            im = ax.imshow(mat, cmap=_corr_cmap(), vmin=-1, vmax=1)
            ax.set_xticks(range(n)); ax.set_xticklabels(self.nc, rotation=40, ha='right', fontsize=7, color='#8899b4')
            ax.set_yticks(range(n)); ax.set_yticklabels(self.nc, fontsize=7, color='#8899b4')
            for i in range(n):
                for j in range(n):
                    ax.text(j, i, f'{mat[i,j]:.2f}', ha='center', va='center',
                            fontsize=6, color='white' if abs(mat[i,j]) > 0.4 else '#64748b')
            cb = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            cb.ax.tick_params(labelsize=6, colors='#8899b4')
            ax.spines[:].set_visible(False)
            ax.tick_params(colors='#8899b4')
            plt.tight_layout(pad=0.3)
            path = _save_fig(fig); self.tmpfiles.append(path)

            high = [(self.nc[i], self.nc[j], mat[i,j])
                    for i in range(n) for j in range(i+1,n) if abs(mat[i,j]) > 0.4]
            high.sort(key=lambda x: abs(x[2]), reverse=True)
            ins = ('<b>Key correlations:</b> ' +
                   ' · '.join(f'<b>{a}↔{b}</b> (r={r:.2f}, {"strong" if abs(r)>.7 else "moderate"})'
                               for a, b, r in high[:4])
                   if high else 'No strong correlations detected.') + \
                  ' Blue=positive, Red=negative. r>0.9 may indicate multicollinearity.'
            story += [
                Paragraph('Correlation Matrix', S['h3']),
                self._space(1),
                Image(path, width=160*mm, height=max(60,min(120,n*14))*mm),
                self._space(2),
                self._insight_box(ins, 'good'),
                self._space(4),
            ]

        # Bubble chart
        if len(self.nc) >= 2 and self.cc:
            c1, c2, cat = self.nc[0], self.nc[1], self.cc[0]
            cat_vals = list(self.df[cat].astype(str).value_counts().head(6).index)
            fig, ax = _mpl_fig(w=8, h=4)
            for j, cv in enumerate(cat_vals):
                sub = self.df[self.df[cat].astype(str) == cv].head(50)
                xs  = sub[c1].values.astype(float)
                ys  = sub[c2].values.astype(float)
                ax.scatter(xs, ys, label=cv[:12], color=_mpl_col(j), alpha=0.55, s=30, edgecolors='none')
            ax.legend(fontsize=6, loc='upper right', facecolor='#161d2e', edgecolor='#1a2540', labelcolor='#8899b4')
            _style_ax(ax, c1, c2)
            path = _save_fig(fig); self.tmpfiles.append(path)
            story += [
                Paragraph(f'{c1} × {c2} colored by {cat}', S['h3']),
                Image(path, width=170*mm, height=70*mm),
                self._space(2),
                self._insight_box(f"3-variable view: <b>{c1}</b> (x) × <b>{c2}</b> (y), color = <b>{cat}</b>. "
                                   "Cluster separation by color reveals group-level patterns.", 'info'),
                self._space(4),
            ]

        # Normalized multi-series line
        if len(self.nc) >= 3:
            n  = min(len(self.df), 80)
            fig, ax = _mpl_fig(w=10, h=3.5)
            for i, col in enumerate(self.nc[:7]):
                vals = self.df[col].iloc[:n].values.astype(float)
                mn, mx = vals.min(), vals.max()
                norm = (vals - mn) / (mx - mn) if mx != mn else vals * 0
                ax.plot(range(n), norm, color=_mpl_col(i), linewidth=1.2, label=col[:14], alpha=0.85)
            ax.legend(fontsize=6, loc='upper right', facecolor='#161d2e', edgecolor='#1a2540', labelcolor='#8899b4')
            ax.set_xlabel('Row index', color='#8899b4', fontsize=7)
            ax.set_ylabel('Normalized [0–1]', color='#8899b4', fontsize=7)
            _style_ax(ax, '', '')
            path = _save_fig(fig); self.tmpfiles.append(path)
            story += [
                Paragraph(f'Normalized Trends — {len(self.nc)} Numeric Columns', S['h3']),
                Image(path, width=170*mm, height=55*mm),
                self._space(2),
                self._insight_box(f"Normalized trends for <b>{len(self.nc)} numeric columns</b> across {n} rows. "
                                   "Parallel movement indicates shared drivers or correlations. "
                                   "<b>Diverging lines</b> signal independent variation.", 'info'),
                self._space(4),
            ]

        # 3-col grouped bar
        if len(self.cc) >= 2 and self.nc:
            c1, c2, num = self.cc[0], self.cc[1], self.nc[0]
            v1 = list(self.df[c1].astype(str).value_counts().head(6).index)
            v2 = list(self.df[c2].astype(str).value_counts().head(5).index)
            x  = np.arange(len(v1))
            w  = 0.8 / max(len(v2), 1)
            fig, ax = _mpl_fig(w=9, h=4)
            for j, cv in enumerate(v2):
                means = []
                for r1 in v1:
                    sub = self.df[(self.df[c1].astype(str)==r1)&(self.df[c2].astype(str)==cv)][num]
                    means.append(float(sub.mean()) if len(sub) else 0)
                ax.bar(x + j*w, means, width=w, color=_mpl_col(j), alpha=0.85, label=cv[:12],
                       edgecolor='#1a2540', linewidth=0.3)
            ax.set_xticks(x + w*(len(v2)-1)/2)
            ax.set_xticklabels([s[:12] for s in v1], rotation=20, ha='right', fontsize=7)
            ax.legend(fontsize=6, facecolor='#161d2e', edgecolor='#1a2540', labelcolor='#8899b4')
            _style_ax(ax, c1, f'Mean {num}')
            path = _save_fig(fig); self.tmpfiles.append(path)
            story += [
                Paragraph(f'Mean {num} by {c1} and {c2}', S['h3']),
                Image(path, width=170*mm, height=65*mm),
                self._space(2),
                self._insight_box(f"Grouped analysis of <b>{num}</b> across <b>{c1}</b> and <b>{c2}</b> combinations. "
                                   "Color = <b>{c2}</b>, groups = <b>{c1}</b>. "
                                   "Unequal bars indicate <b>interaction effects</b> between these variables.", 'info'),
            ]

        story += [PageBreak()]
        return story

    # ── Full Report ───────────────────────────────────────────────────────────
    def _report_section(self):
        S     = self._s()
        story = [self._space(3)]
        story += self._section_title('Complete EDA Insights Report',
                                     'Full findings, column-level analysis, and modeling recommendations', GRN)

        # Dataset overview
        dups  = next((l['count'] for l in self.log if l['type']=='dup'), 0)
        nulls = sum(l['count'] for l in self.log if l['type']=='impute')
        story += [
            self._stat_cards([
                ('Rows analyzed',    f'{len(self.df):,}', GRN),
                ('Columns profiled', len(self.df.columns), ACC),
                ('Numeric cols',     len(self.nc), TEAL),
                ('Categorical cols', len(self.cc), AMB),
                ('Dups removed',     dups, AMB if dups else GRN),
                ('Nulls imputed',    nulls, AMB if nulls else GRN),
            ]),
            self._space(4),
        ]

        # Per-column findings
        story.append(Paragraph('Column-Level Findings', S['h3']))
        story.append(self._space(2))
        for col in self.nc:
            s     = self.stats[col]
            mean, med, std_v = s.get('mean',0), s.get('median',0), s.get('std',1) or 1
            skew  = 'right-skewed' if mean > med+std_v*.2 else 'left-skewed' if mean < med-std_v*.2 else 'symmetric'
            cv    = round(std_v / abs(mean) * 100, 1) if mean else 0
            outs  = s.get('outlier_count', 0)
            has_issue = outs > len(self.df)*.05 or cv > 80
            itype = 'warn' if has_issue else 'good'
            txt   = (f"<b>{col}</b> [{s['dtype']}]: range=[{_sf(s.get('min'))}, {_sf(s.get('max'))}], "
                     f"mean={_sf(mean)}, median={_sf(med)}, std={_sf(std_v)}, CV={cv}%. "
                     f"Shape: <b>{skew}</b>."
                     + (f" ⚠ {outs} outliers flagged." if outs else '')
                     + (' High variability — consider normalization.' if cv > 80 else ''))
            story.append(self._insight_box(txt, itype))
            story.append(self._space(1))

        for col in self.cc:
            s       = self.stats[col]
            top_pct = round((s.get('top_n',0) / len(self.df)) * 100, 1)
            itype   = 'warn' if top_pct > 65 else 'good'
            txt     = (f"<b>{col}</b> [categorical]: {s['unique']} categories, "
                       f"top=\"{s.get('top','')}\" ({top_pct}% of rows). "
                       + ('⚠ Class imbalance detected.' if top_pct > 65
                          else 'Distribution is acceptable for analysis.'))
            story.append(self._insight_box(txt, itype))
            story.append(self._space(1))

        story.append(self._space(3))
        story.append(Paragraph('Modeling Recommendations', S['h3']))
        story.append(self._space(2))
        recs = [
            ('Outlier treatment',      'GRN', 'Cap or log-transform skewed numeric columns before fitting linear or distance-based models.'),
            ('Correlation screening',  'GRN', 'Remove one column from each highly correlated pair (r > 0.9) to reduce multicollinearity.'),
            ('Encoding',               'GRN', 'Use one-hot encoding for low-cardinality categoricals (≤10 values); target/frequency encoding for high-cardinality.'),
            ('Imputation quality',     'AMB', 'Replace median/mode imputation with KNN or model-based imputation for production pipelines.'),
            ('Scaling',                'GRN', 'Apply Min-Max or Standard scaling to numeric features before distance-based algorithms (KNN, SVM, clustering).'),
            ('Validation strategy',    'GRN', 'Stratify train/test splits when categorical target variables show class imbalance.'),
        ]
        for title, col_name, desc in recs:
            col_map = {'GRN': GRN, 'AMB': AMB, 'ROSE': ROSE}
            col_v   = col_map.get(col_name, GRN)
            tbl     = Table([[
                Paragraph(f"<font color={'#059669' if col_name=='GRN' else '#d97706'}>▶</font> <b>{title}</b>",
                    ParagraphStyle('rt', fontName='Helvetica-Bold', fontSize=8.5, textColor=TX)),

                Paragraph(desc, S['body']),
            ]], colWidths=[38*mm, 142*mm])
            tbl.setStyle(TableStyle([
                ('BACKGROUND', (0,0),(-1,-1), SURF2),
                ('LINEBEFORE', (0,0),(0,-1), 2, col_v),
                ('LEFTPADDING',(0,0),(-1,-1), 6),
                ('RIGHTPADDING',(0,0),(-1,-1), 6),
                ('TOPPADDING', (0,0),(-1,-1), 5),
                ('BOTTOMPADDING',(0,0),(-1,-1), 5),
                ('ROUNDEDCORNERS',[2]),
            ]))
            story += [tbl, self._space(2)]

        return story


# ── Shared matplotlib helpers ─────────────────────────────────────────────────
def _mpl_fig(w=6, h=3):
    fig, ax = plt.subplots(figsize=(w, h))
    fig.patch.set_facecolor('#07090f')
    ax.set_facecolor('#07090f')
    return fig, ax

def _style_ax(ax, xlabel='', ylabel=''):
    ax.tick_params(colors='#8899b4', labelsize=7)
    ax.spines['bottom'].set_color('#1a2540')
    ax.spines['left'].set_color('#1a2540')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.set_xlabel(xlabel, color='#8899b4', fontsize=7)
    ax.set_ylabel(ylabel, color='#8899b4', fontsize=7)
    ax.grid(color='#1a2540', linewidth=0.4, linestyle='--', alpha=0.5)

def _save_fig(fig) -> str:
    tmp = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
    tmp.close()
    fig.savefig(tmp.name, dpi=120, bbox_inches='tight', facecolor='#07090f')
    plt.close(fig)
    return tmp.name

def _pearson_np(a, b):
    n = min(len(a), len(b))
    if n < 2: return 0.0
    a, b = a[:n], b[:n]
    am, bm = a.mean(), b.mean()
    num = ((a-am)*(b-bm)).sum()
    den = np.sqrt(((a-am)**2).sum() * ((b-bm)**2).sum())
    return float(num/den) if den else 0.0

def _corr_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list(
        'corr', ['#e11d48', '#07090f', '#6366f1'], N=256
    )

def _two_column_charts(pairs, S, insight_fn, space_fn):
    """Lay out chart pairs in a 2-column grid."""
    story = []
    for path, title, sub, ins, itype in pairs:
        story.append(Paragraph(title, S['h4']))
        story.append(Paragraph(sub, S['cap']))
        story.append(Image(path, width=160*mm, height=80*mm))
        story.append(insight_fn(ins, itype))
        story.append(space_fn(4))
    return story

def _sf(v, dp=2):
    if v is None: return 'N/A'
    try: return str(round(float(v), dp))
    except: return str(v)
