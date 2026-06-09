# Ride Fare Surge Analysis Dashboard

An interactive analytics dashboard for Uber & Lyft surge pricing in Boston (Nov–Dec 2018).

**Live Demo:** [https://kd-surge-analysis.vercel.app/]

## Features
- 637,976 rides analyzed from real dataset
- 5 interactive Chart.js visualizations
- Surge multiplier, fare, and location analytics
- Filterable & paginated ride data explorer
- Dark glassmorphic UI

## Tech Stack
- Python (data processing, SQLite)
- Vanilla HTML/CSS/JS (frontend)
- Chart.js (charts)
- Vercel (static hosting)

## Local Development

### 1. Install dependencies
```bash
pip install pandas
```

### 2. Build the clean database (first time only)
```bash
python build_clean_db.py
```

### 3. Run local server (with live filtering)
```bash
python server.py
```
Open: http://127.0.0.1:8000

### 4. Generate static version (for Vercel)
```bash
python generate_static.py
```
Then deploy `index_static.html` to Vercel.

## Project Structure
```
├── data/
│   ├── rides.csv          # Raw ride data
│   └── weather.csv        # Weather data
├── Outputs/
│   ├── cleaned_rides.csv  # Cleaned dataset
│   └── *.png              # Analysis charts
├── Sql/
│   ├── queries.sql        # SQL analysis queries
│   └── rides_clean.db     # Clean SQLite database
├── Notebooks/
│   └── surge_analysis.py  # Data processing script
├── Dashboard/
│   └── *.pbix             # Power BI dashboard
├── build_clean_db.py      # Database builder
├── generate_static.py     # Static site generator
├── server.py              # Local dev server
├── index.html             # Local dashboard
├── index_static.html      # Static build (deploy to Vercel)
└── vercel.json            # Vercel config
```