/* ═══════════════════════════════════════════════════════
   EDA Pro — Main Application JS
   Handles: upload, demo load, API calls, tab switching,
            chart rendering (Chart.js), correlation heatmap,
            CSV download, PDF export trigger
   ═══════════════════════════════════════════════════════ */

'use strict';

// ── Globals ──────────────────────────────────────────────────────────────────
let SESSION_ID  = null;
let SUMMARY     = null;
let CHARTS_INST = [];   // active Chart.js instances

const PAL = [
  '#6366f1','#14b8a6','#f59e0b','#f43f5e','#10b981',
  '#8b5cf6','#06b6d4','#ec4899','#84cc16','#f97316',
];

function rgba(hex, a) {
  const r = parseInt(hex.slice(1,3),16),
        g = parseInt(hex.slice(3,5),16),
        b = parseInt(hex.slice(5,7),16);
  return `rgba(${r},${g},${b},${a})`;
}
function pal(i) { return PAL[i % PAL.length]; }

Chart.defaults.color          = '#8899b4';
Chart.defaults.borderColor    = '#1a2540';
Chart.defaults.font.family    = "'DM Sans', sans-serif";

// ── Upload & file handling ────────────────────────────────────────────────────
const fileInput = document.getElementById('fileInput');
const dropZone  = document.getElementById('dropZone');

fileInput.addEventListener('change', e => {
  if (e.target.files[0]) uploadFile(e.target.files[0]);
});
dropZone.addEventListener('dragover',  e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', ()  => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  if (e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]);
});

async function uploadFile(file) {
  showLoading('Uploading & analysing dataset…');
  const fd = new FormData();
  fd.append('file', file);
  try {
    const res  = await fetch('/api/upload', { method: 'POST', body: fd });
    const json = await res.json();
    if (json.error) { alert('Error: ' + json.error); hideLoading(); return; }
    onDataReady(json);
  } catch(e) {
    alert('Upload failed: ' + e.message);
    hideLoading();
  }
}

async function loadDemo(name) {
  showLoading(`Loading ${name} demo dataset…`);
  try {
    const res  = await fetch(`/api/demo/${name}`);
    const json = await res.json();
    if (json.error) { alert('Error: ' + json.error); hideLoading(); return; }
    onDataReady(json);
  } catch(e) {
    alert('Failed: ' + e.message);
    hideLoading();
  }
}

// ── After data is ready ───────────────────────────────────────────────────────
function onDataReady(json) {
  SESSION_ID = json.session_id;
  SUMMARY    = json.summary;
  buildDashboard();
  hideLoading();
  document.getElementById('uploadScreen').style.display = 'none';
  document.getElementById('dash').style.display          = 'flex';
  document.getElementById('newBtn').style.display         = 'block';
}

function resetApp() { location.reload(); }

// ── Dashboard builder ─────────────────────────────────────────────────────────
function buildDashboard() {
  buildStatsBar();
  buildCleaningTab();
  buildProfilesTab();
  setupTabs();
}

// ── Stats bar ─────────────────────────────────────────────────────────────────
function buildStatsBar() {
  const s = SUMMARY;
  const items = [
    { lbl: 'Rows (cleaned)', val: s.clean_rows.toLocaleString(), cls: 'sv-g' },
    { lbl: 'Columns',        val: s.col_count,                   cls: 'sv-a' },
    { lbl: 'Dups removed',   val: s.duplicates_removed,          cls: s.duplicates_removed ? 'sv-w' : 'sv-g' },
    { lbl: 'Nulls imputed',  val: s.nulls_imputed,               cls: s.nulls_imputed ? 'sv-w' : 'sv-g' },
    { lbl: 'Numeric cols',   val: s.numeric_cols.length,         cls: 'sv-a' },
    { lbl: 'Categorical cols',val: s.cat_cols.length,            cls: 'sv-a' },
  ];
  document.getElementById('statsBar').innerHTML = items.map(i =>
    `<div class="stat-item">
       <div class="stat-lbl">${i.lbl}</div>
       <div class="stat-val ${i.cls}">${i.val}</div>
     </div>`
  ).join('');
}

// ── Tab switching ─────────────────────────────────────────────────────────────
function setupTabs() {
  document.querySelectorAll('.tab').forEach(btn => {
    btn.addEventListener('click', () => {
      const name = btn.dataset.tab;
      document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-' + name).classList.add('active');

      // Lazy-load charts when tab first opened
      if (name === 'viz1' && !document.getElementById('viz1Container').hasChildNodes()) loadCharts('1col', 'viz1');
      if (name === 'viz2' && !document.getElementById('viz2Container').hasChildNodes()) loadCharts('2col', 'viz2');
      if (name === 'multi' && !document.getElementById('multiContainer').hasChildNodes()) loadCharts('multi', 'multi');
      if (name === 'report' && !document.getElementById('reportContent').hasChildNodes()) buildReportTab();
    });
  });
}

// ── Cleaning tab ──────────────────────────────────────────────────────────────
function buildCleaningTab() {
  const s   = SUMMARY;
  const log = s.log || [];

  document.getElementById('cleanSub').textContent =
    `${log.length} automated operations performed on ${s.raw_rows.toLocaleString()} rows`;

  // summary cards
  const dups  = s.duplicates_removed;
  const nulls = s.nulls_imputed;
  const drops = log.filter(l => l.type === 'drop').length;
  const outs  = log.filter(l => l.type === 'outlier').reduce((a,b) => a + b.count, 0);

  document.getElementById('cleanStats').innerHTML = [
    { lbl:'Original rows',   val: s.raw_rows.toLocaleString(),   cls:'', vcls:'' },
    { lbl:'Cleaned rows',    val: s.clean_rows.toLocaleString(), cls:'g', vcls:'g' },
    { lbl:'Dups removed',    val: dups,  cls: dups  ? 'w':'g', vcls: dups  ? 'w':'g' },
    { lbl:'Nulls imputed',   val: nulls, cls: nulls ? 'w':'g', vcls: nulls ? 'w':'g' },
    { lbl:'Columns dropped', val: drops, cls: drops ? 'r':'g', vcls: drops ? 'r':'g' },
    { lbl:'Outliers flagged',val: outs,  cls: outs  ? 'w':'g', vcls: outs  ? 'w':'g' },
  ].map(i =>
    `<div class="sc ${i.cls}">
       <div class="sc-lbl">${i.lbl}</div>
       <div class="sc-val ${i.vcls}">${i.val}</div>
     </div>`
  ).join('');

  // log table
  const tbody = document.querySelector('#cleanTable tbody');
  if (!log.length) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--tx3);padding:20px">
      Dataset passed all checks — no cleaning required.</td></tr>`;
  } else {
    tbody.innerHTML = log.map(l => {
      const icon   = l.type==='dup'?'🧹 Duplicate':l.type==='impute'?'💉 Imputation':l.type==='outlier'?'⚠ Outlier':'🗑 Drop';
      const status = l.ok===true  ? `<span style="color:var(--grn)">✓ Done</span>`
                   : l.ok===false ? `<span style="color:var(--rose)">✗ Removed</span>`
                   :                `<span style="color:var(--amb)">⚠ Flagged</span>`;
      return `<tr>
        <td>${icon}</td>
        <td style="font-family:var(--mono);font-size:11px">${esc(l.label)}</td>
        <td style="font-family:var(--mono);color:var(--amb)">${l.count}</td>
        <td style="color:var(--tx2);font-size:11px">${esc(l.action)}</td>
        <td>${status}</td>
      </tr>`;
    }).join('');
  }
}

// ── Profiles tab ──────────────────────────────────────────────────────────────
function buildProfilesTab() {
  const stats = SUMMARY.stats;
  const cols  = SUMMARY.columns;

  document.getElementById('profileSub').textContent =
    `${cols.length} columns profiled — type detection, completeness, and distribution stats`;

  // main table
  const tbody = document.querySelector('#profileTable tbody');
  tbody.innerHTML = cols.map(col => {
    const s   = stats[col];
    const dt  = s.dtype;
    const mp  = s.missing_pct;
    const mc  = mp > 20 ? 'miss-h' : mp > 5 ? 'miss-m' : '';
    const tagCls = dt==='numeric'||dt==='ordinal' ? 't-num'
                 : dt==='categorical' ? 't-cat'
                 : dt==='boolean' ? 't-bool' : 't-text';

    const minV  = sf(s.min),  maxV  = sf(s.max);
    const meanV = sf(s.mean), stdV  = sf(s.std);
    const outV  = s.outlier_count ? `<span style="color:var(--amb)">${s.outlier_count}</span>` : '–';
    const topV  = s.top ? esc(String(s.top).slice(0,20)) : '–';

    return `<tr>
      <td style="font-family:var(--mono);font-weight:600;font-size:12px">${esc(col)}</td>
      <td><span class="tag ${tagCls}">${dt}</span></td>
      <td>${s.total}</td>
      <td class="${mc}">${mp}%</td>
      <td style="font-family:var(--mono)">${s.unique}</td>
      <td style="font-family:var(--mono);color:var(--tx3)">${minV}</td>
      <td style="font-family:var(--mono);color:var(--tx3)">${maxV}</td>
      <td style="font-family:var(--mono)">${meanV}</td>
      <td style="font-family:var(--mono);color:var(--tx3)">${stdV}</td>
      <td>${outV}</td>
      <td style="color:var(--tx2)">${topV}</td>
    </tr>`;
  }).join('');

  // numeric detail cards
  const container = document.getElementById('numericCards');
  const numCols   = SUMMARY.numeric_cols;

  container.innerHTML = numCols.map(col => {
    const s    = stats[col];
    const mean = s.mean || 0, med = s.median || 0, stdv = s.std || 1;
    const skew = mean > med + stdv*.2 ? 'Right-skewed ▶'
               : mean < med - stdv*.2 ? 'Left-skewed ◀' : 'Symmetric ≈';
    const cv   = stdv && mean ? (stdv / Math.abs(mean) * 100).toFixed(1) : 0;
    const rng  = (s.max - s.min) || 1;
    const fp   = Math.min(100, ((mean - s.min) / rng * 100)).toFixed(0);
    const msItems = [
      ['Min', sf(s.min)], ['Max', sf(s.max)], ['Mean', sf(mean)],
      ['Median', sf(med)], ['Std Dev', sf(stdv)], ['CV', cv+'%'],
    ];
    return `<div class="num-card">
      <div class="num-card-title">
        <span class="tag t-num">${s.dtype}</span> ${esc(col)}
        ${s.outlier_count ? `<span style="font-size:11px;color:var(--amb)">⚠ ${s.outlier_count} outliers</span>` : ''}
      </div>
      <div class="mini-stats">
        ${msItems.map(([l,v]) => `<div class="ms"><div class="ms-l">${l}</div><div class="ms-v">${v}</div></div>`).join('')}
      </div>
      <div class="shape-tag">Shape: <b style="color:var(--tx2)">${skew}</b></div>
      <div class="prog-bar" style="margin-top:6px">
        <div class="prog-fill" style="width:${fp}%"></div>
      </div>
    </div>`;
  }).join('');
}

// ── Chart loading (1col / 2col / multi) ──────────────────────────────────────
async function loadCharts(type, prefix) {
  const loadingEl   = document.getElementById(prefix + 'Loading');
  const containerEl = document.getElementById(prefix + 'Container');

  if (loadingEl) loadingEl.style.display = 'block';

  try {
    const res  = await fetch(`/api/chart/${SESSION_ID}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type }),
    });
    const json = await res.json();
    if (json.error) { containerEl.innerHTML = `<p style="color:var(--rose)">Error: ${json.error}</p>`; return; }

    if (loadingEl) loadingEl.style.display = 'none';
    renderCharts(json.charts, containerEl, type);
  } catch(e) {
    if (loadingEl) loadingEl.style.display = 'none';
    containerEl.innerHTML = `<p style="color:var(--rose)">Failed to load charts: ${e.message}</p>`;
  }
}

// ── Chart rendering ───────────────────────────────────────────────────────────
function renderCharts(charts, container, type) {
  container.innerHTML = '';

  if (type === '1col') {
    renderOneColCharts(charts, container);
  } else if (type === '2col') {
    renderTwoColCharts(charts, container);
  } else if (type === 'multi') {
    renderMultiCharts(charts, container);
  }
}

function renderOneColCharts(charts, container) {
  const numCharts = charts.filter(c => c.type === 'histogram');
  const catCharts = charts.filter(c => c.type !== 'histogram');

  if (numCharts.length) {
    container.insertAdjacentHTML('beforeend', `<div class="chart-section-lbl">📈 Numeric columns — histograms</div>`);
    const grid = createGrid('g2', container);
    numCharts.forEach((ch, i) => {
      const card = createChartCard(ch);
      grid.appendChild(card);
      mountChart(ch, card.querySelector('canvas'));
    });
  }

  if (catCharts.length) {
    container.insertAdjacentHTML('beforeend', `<div class="chart-section-lbl" style="margin-top:8px">🏷 Categorical & Boolean columns</div>`);
    const grid = createGrid('g2', container);
    catCharts.forEach(ch => {
      const card = createChartCard(ch);
      grid.appendChild(card);
      mountChart(ch, card.querySelector('canvas'));
    });
  }
}

function renderTwoColCharts(charts, container) {
  const sections = [
    { label: '🔵 Numeric × Numeric — scatter plots', types: ['scatter'] },
    { label: '📦 Categorical × Numeric — group bar', types: ['bar_group'] },
    { label: '🗂 Categorical × Categorical — stacked bar', types: ['stacked'] },
  ];

  sections.forEach(sec => {
    const subset = charts.filter(c => sec.types.includes(c.type));
    if (!subset.length) return;
    container.insertAdjacentHTML('beforeend', `<div class="chart-section-lbl">${sec.label}</div>`);
    const grid = createGrid('g2', container);
    subset.forEach(ch => {
      const card = createChartCard(ch);
      grid.appendChild(card);
      mountChart(ch, card.querySelector('canvas'));
    });
  });
}

function renderMultiCharts(charts, container) {
  charts.forEach(ch => {
    if (ch.type === 'heatmap') {
      renderHeatmap(ch, container);
    } else {
      container.insertAdjacentHTML('beforeend',
        `<div class="chart-section-lbl">${ch.type === 'bubble' ? '🫧 3-Variable Bubble Chart' :
          ch.type === 'multiline' ? '📉 Normalized Multi-Series Trends' : '📊 3-Column Grouped Analysis'}</div>`);
      const grid = createGrid('g1', container);
      const card = createChartCard(ch);
      grid.appendChild(card);
      mountChart(ch, card.querySelector('canvas'));
    }
  });
}

// ── Correlation heatmap (pure HTML/CSS) ──────────────────────────────────────
function renderHeatmap(ch, container) {
  container.insertAdjacentHTML('beforeend', `<div class="chart-section-lbl">🔥 Correlation Matrix</div>`);

  const cols   = ch.cols;
  const matrix = ch.matrix;
  const n      = cols.length;

  let html = `<div class="chart-card">
    <div class="chart-hd">
      <div>
        <div class="chart-title">${ch.title}</div>
        <div class="chart-sub">${ch.sub}</div>
      </div>
    </div>
    <div class="corr-wrap">
      <div style="display:flex;gap:3px;align-items:flex-start">
        <div style="display:flex;flex-direction:column;gap:2px;margin-top:38px">`;

  cols.forEach(c => {
    html += `<div class="corr-lbl" style="width:80px">${esc(c.length > 10 ? c.slice(0,9)+'…' : c)}</div>`;
  });
  html += `</div><div><div style="display:flex;gap:2px;margin-bottom:2px">`;
  cols.forEach(c => {
    html += `<div style="width:36px;text-align:center;font-size:8px;font-family:var(--mono);color:var(--tx3);overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(c.length>5?c.slice(0,4)+'…':c)}</div>`;
  });
  html += '</div>';

  for (let i = 0; i < n; i++) {
    html += `<div class="corr-row">`;
    for (let j = 0; j < n; j++) {
      const r    = matrix[i][j];
      const abs  = Math.abs(r);
      const bg   = r > 0 ? `rgba(99,102,241,${abs.toFixed(2)})` : `rgba(225,29,72,${abs.toFixed(2)})`;
      const tc   = abs > 0.4 ? '#fff' : '#64748b';
      html += `<div class="corr-cell" style="background:${bg};color:${tc}" title="${cols[i]} ↔ ${cols[j]}: ${r.toFixed(3)}">${r.toFixed(2)}</div>`;
    }
    html += `</div>`;
  }

  html += `</div></div></div>
    <div class="insight-box good" style="margin-top:12px">${ch.insight}</div>
  </div>`;

  const wrap = document.createElement('div');
  wrap.innerHTML = html;
  container.appendChild(wrap.firstElementChild);
}

// ── Chart card template ───────────────────────────────────────────────────────
function createChartCard(ch) {
  const div  = document.createElement('div');
  div.className = 'chart-card';
  const badgeHtml = ch.badge
    ? `<span class="chart-badge" style="color:${ch.badge_color || '#a5b4fc'}">${esc(ch.badge)}</span>` : '';
  const insClass = ch.insight_type || 'info';

  div.innerHTML = `
    <div class="chart-hd">
      <div>
        <div class="chart-title">${esc(ch.title)}</div>
        <div class="chart-sub">${esc(ch.sub)}</div>
      </div>
      ${badgeHtml}
    </div>
    <canvas height="160"></canvas>
    <div class="insight-box ${insClass}">${ch.insight || ''}</div>
  `;
  return div;
}

function createGrid(cls, parent) {
  const div = document.createElement('div');
  div.className = `chart-grid ${cls}`;
  parent.appendChild(div);
  return div;
}

// ── Mount Chart.js instance ───────────────────────────────────────────────────
function mountChart(ch, canvas) {
  if (!canvas || !ch.data) return;
  // destroy any existing instance on this canvas
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();

  const data = JSON.parse(JSON.stringify(ch.data)); // deep clone

  const inst = new Chart(canvas, data);
  CHARTS_INST.push(inst);
}

function destroyAllCharts() {
  CHARTS_INST.forEach(c => { try { c.destroy(); } catch(e) {} });
  CHARTS_INST = [];
}

// ── Report tab ────────────────────────────────────────────────────────────────
function buildReportTab() {
  const stats = SUMMARY.stats;
  const nc    = SUMMARY.numeric_cols;
  const cc    = SUMMARY.cat_cols;
  const s     = SUMMARY;
  const log   = s.log || [];

  const dups  = s.duplicates_removed;
  const nulls = s.nulls_imputed;

  // Overview
  const overviewCards = [
    { lbl:'Rows analysed',    val: s.clean_rows.toLocaleString(), cls:'g' },
    { lbl:'Columns',          val: s.col_count,                   cls:'' },
    { lbl:'Numeric cols',     val: nc.length,                     cls:'' },
    { lbl:'Categorical cols', val: cc.length,                     cls:'' },
    { lbl:'Dups removed',     val: dups,  cls: dups  ? 'w' : 'g' },
    { lbl:'Nulls imputed',    val: nulls, cls: nulls ? 'w' : 'g' },
  ].map(i => `<div class="sc ${i.cls}"><div class="sc-lbl">${i.lbl}</div><div class="sc-val ${i.cls}">${i.val}</div></div>`).join('');

  // Cleaning summary
  const cleanRows = log.map(l => {
    const ico   = l.ok===true ? 'ico-g' : l.ok===false ? 'ico-r' : 'ico-a';
    const sym   = l.ok===true ? '✓' : l.ok===false ? '✗' : '!';
    return `<div class="rpt-row">
      <div class="rpt-ico ${ico}">${sym}</div>
      <div class="rpt-txt">${esc(l.action)}</div>
    </div>`;
  }).join('') || `<div class="rpt-row"><div class="rpt-ico ico-g">✓</div><div class="rpt-txt">Dataset passed all automated quality checks — no cleaning needed.</div></div>`;

  // Column findings
  const findings = [];
  nc.forEach(col => {
    const st   = stats[col];
    const mean = st.mean || 0, med = st.median || 0, stdv = st.std || 1;
    const skew = mean > med + stdv*.2 ? 'right-skewed' : mean < med - stdv*.2 ? 'left-skewed' : 'symmetric';
    const cv   = stdv && mean ? (stdv / Math.abs(mean) * 100).toFixed(0) : 0;
    const outs = st.outlier_count || 0;
    const issue = outs > s.clean_rows * 0.05 || cv > 80;
    findings.push({ itype: issue ? 'warn' : 'good', text:
      `<b>${esc(col)}</b> [${st.dtype}]: range=[${sf(st.min)}, ${sf(st.max)}], mean=${sf(mean)}, median=${sf(med)}, std=${sf(stdv)}, CV=${cv}%. Shape: <b>${skew}</b>.` +
      (outs ? ` ⚠ <b>${outs} outliers</b> flagged.` : '') +
      (cv > 80 ? ' High variability — consider normalisation.' : ''),
    });
  });
  cc.forEach(col => {
    const st     = stats[col];
    const topPct = st.top_n ? (st.top_n / s.clean_rows * 100).toFixed(1) : 0;
    const issue  = parseFloat(topPct) > 65;
    findings.push({ itype: issue ? 'warn' : 'good', text:
      `<b>${esc(col)}</b> [categorical]: ${st.unique} categories, top="<b>${esc(st.top||'')}</b>" (${topPct}% of rows). ` +
      (issue ? '⚠ Class imbalance detected — dominant category may bias analysis.' : 'Distribution is acceptable for analysis.'),
    });
  });

  const findingsHtml = findings.map(f =>
    `<div class="rpt-row">
      <div class="rpt-ico ${f.itype==='good'?'ico-g':'ico-a'}">${f.itype==='good'?'✓':'!'}</div>
      <div class="rpt-txt">${f.text}</div>
    </div>`
  ).join('');

  // Recommendations
  const recs = [
    ['Outlier treatment',     'ico-g', 'Cap or log-transform skewed numeric columns before fitting linear or distance-based models.'],
    ['Correlation screening', 'ico-g', 'Remove one column from each highly correlated pair (r > 0.9) to reduce multicollinearity.'],
    ['Encoding strategy',     'ico-g', 'Use one-hot encoding for low-cardinality categoricals (≤10 values); target/frequency encoding for high-cardinality.'],
    ['Imputation quality',    'ico-a', 'Replace median/mode imputation with KNN or model-based imputation for production pipelines.'],
    ['Feature scaling',       'ico-g', 'Apply Min-Max or Standard scaling to numeric features before distance-based algorithms (KNN, SVM, clustering).'],
    ['Validation strategy',   'ico-g', 'Stratify train/test splits when categorical target variables show class imbalance.'],
  ];
  const recsHtml = recs.map(([title, ico, desc]) =>
    `<div class="rpt-row">
      <div class="rpt-ico ${ico}">${ico==='ico-g'?'✓':'!'}</div>
      <div class="rpt-txt"><b>${title}:</b> ${desc}</div>
    </div>`
  ).join('');

  document.getElementById('reportContent').innerHTML = `
    <div class="report-section">
      <div class="rpt-h">📊 Dataset Overview</div>
      <div class="stat-cards">${overviewCards}</div>
    </div>
    <div class="report-section">
      <div class="rpt-h">🧹 Data Quality Actions</div>
      ${cleanRows}
    </div>
    <div class="report-section">
      <div class="rpt-h">🔍 Column-Level Findings</div>
      ${findingsHtml}
    </div>
    <div class="report-section">
      <div class="rpt-h">💡 Modelling Recommendations</div>
      ${recsHtml}
    </div>
  `;
}

// ── Downloads ─────────────────────────────────────────────────────────────────
function downloadCSV() {
  if (!SESSION_ID) return;
  window.location.href = `/api/download-csv/${SESSION_ID}`;
}

async function downloadPDF() {
  if (!SESSION_ID) return;
  showLoading('Generating PDF report… this may take a moment.');
  try {
    const res = await fetch(`/api/pdf/${SESSION_ID}`);
    if (!res.ok) {
      const err = await res.json();
      alert('PDF error: ' + (err.error || 'Unknown'));
      hideLoading();
      return;
    }
    const blob = await res.blob();
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = 'EDA_Pro_Report.pdf';
    a.click();
    URL.revokeObjectURL(url);
  } catch(e) {
    alert('PDF failed: ' + e.message);
  }
  hideLoading();
}

// ── Utility ───────────────────────────────────────────────────────────────────
function showLoading(msg = 'Loading…') {
  document.getElementById('loadingMsg').textContent = msg;
  document.getElementById('loadingOverlay').classList.add('show');
}
function hideLoading() {
  document.getElementById('loadingOverlay').classList.remove('show');
}

function esc(str) {
  return String(str)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function sf(v, dp = 2) {
  if (v === null || v === undefined || v !== v) return '—';
  const n = parseFloat(v);
  return isNaN(n) ? String(v) : n.toFixed(dp);
}
