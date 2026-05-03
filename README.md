# EDA Pro — Flask Exploratory Data Analysis Suite

A full-stack Flask web application for automated exploratory data analysis.
Upload any CSV, JSON, TSV, or Excel file and instantly get:

- ✅ Automated data cleaning (dedup, imputation, outlier flagging)
- 📊 Single-column charts with insights
- 🔗 Two-column relationship analysis
- 🌐 Multi-column correlation heatmaps & bubble charts
- 📄 Full exportable PDF report (multi-page, styled)
- ⬇ Cleaned dataset CSV download

---

## Project Structure

```
eda_pro/
├── app.py                  # Flask entry point
├── requirements.txt        # Python dependencies
├── README.md
│
├── routes/
│   ├── __init__.py
│   ├── main.py             # Page routes (index)
│   └── api.py              # REST API endpoints
│
├── core/
│   ├── __init__.py
│   ├── analyzer.py         # Data loading + stats computation
│   ├── cleaner.py          # Automated cleaning pipeline
│   ├── chart_builder.py    # Chart.js JSON data builder
│   ├── demo_data.py        # Demo dataset generators
│   └── pdf_gen.py          # ReportLab PDF report generator
│
├── templates/
│   └── index.html          # Main single-page template
│
├── static/
│   ├── css/
│   │   └── style.css       # Full dark-theme stylesheet
│   └── js/
│       └── app.js          # Frontend logic + Chart.js rendering
│
└── uploads/                # Temporary uploaded files (auto-created)
```

---

## Setup & Run

### 1. Create virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the app

```bash
python app.py
```

Then open **http://localhost:5000** in your browser.

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload` | Upload CSV/JSON/TSV/XLSX file |
| `GET`  | `/api/demo/<n>` | Load demo dataset (`sales`, `hr`, `ecom`) |
| `GET`  | `/api/analysis/<session_id>` | Get full analysis summary |
| `POST` | `/api/chart/<session_id>` | Get Chart.js data (`type`: `1col`, `2col`, `multi`) |
| `GET`  | `/api/pdf/<session_id>` | Download PDF report |
| `GET`  | `/api/download-csv/<session_id>` | Download cleaned CSV |

---

## Cleaning Pipeline

| Step | Rule | Strategy |
|------|------|----------|
| Duplicates | Exact row matches | Removed |
| Numeric nulls | Any column with `dtype = numeric/ordinal` | Median fill |
| Categorical nulls | Any column with `dtype = categorical` | Mode fill |
| High-missing columns | >70% null rate | Column dropped |
| Outliers | IQR 1.5× method | Flagged, not removed |

---

## Supported File Types

- `.csv` — comma-separated (auto-detects separator)
- `.tsv` — tab-separated
- `.json` — JSON array or object
- `.xlsx` / `.xls` — Excel workbooks

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Flask 3.x, Python 3.10+ |
| Data | Pandas, NumPy, SciPy |
| PDF | ReportLab, Matplotlib |
| Charts | Chart.js 4.x (frontend) |
| Fonts | DM Sans, JetBrains Mono |
