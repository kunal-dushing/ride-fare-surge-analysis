"""
generate_static.py

Reads Sql/rides_clean.db, pre-computes all analytics, and generates a
fully self-contained index_static.html with all data embedded as JSON.
Deploy the output file to Vercel as a static site.
"""
import sqlite3
import json
import os
import sys

DB_PATH = "Sql/rides_clean.db"
OUTPUT_HTML = "index_static.html"
SAMPLE_LIMIT = 5000  # rides embedded in the table section

def get_conn():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)

def compute_all():
    print("Connecting to database...")
    conn = get_conn()
    c = conn.cursor()

    # ---- KPI Stats ----
    print("Computing KPIs...")
    c.execute("SELECT COUNT(*) FROM rides;")
    total_rides = c.fetchone()[0]
    c.execute("SELECT AVG(price) FROM rides;")
    avg_price = c.fetchone()[0]
    c.execute("SELECT AVG(surge_multiplier) FROM rides;")
    avg_surge = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 1 OR is_surge = 'True';")
    surge_rides = c.fetchone()[0]
    surge_pct = (surge_rides / total_rides * 100) if total_rides > 0 else 0

    stats = {
        "total_rides": total_rides,
        "avg_price": round(avg_price, 2) if avg_price else 0,
        "avg_surge": round(avg_surge, 3) if avg_surge else 1,
        "surge_rides": surge_rides,
        "surge_percentage": round(surge_pct, 2)
    }

    # ---- Charts ----
    print("Computing chart data...")
    c.execute("SELECT hour, AVG(surge_multiplier) FROM rides GROUP BY hour ORDER BY hour;")
    hourly_surge = [{"hour": r[0], "avg_surge": round(r[1], 4)} for r in c.fetchall()]

    c.execute("SELECT day, AVG(surge_multiplier) FROM rides GROUP BY day;")
    day_map = {r[0]: round(r[1], 4) for r in c.fetchall()}
    day_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    daily_surge = [{"day": d, "avg_surge": day_map.get(d, 1.0)} for d in day_order]

    c.execute("SELECT source, AVG(surge_multiplier) FROM rides GROUP BY source ORDER BY AVG(surge_multiplier) DESC LIMIT 10;")
    top_source_surge = [{"source": r[0], "avg_surge": round(r[1], 4)} for r in c.fetchall()]

    c.execute("SELECT hour, AVG(price) FROM rides GROUP BY hour ORDER BY hour;")
    hourly_fare = [{"hour": r[0], "avg_price": round(r[1], 2)} for r in c.fetchall()]

    c.execute("SELECT cab_type, AVG(price), AVG(surge_multiplier) FROM rides GROUP BY cab_type;")
    cab_stats = [{"cab_type": r[0], "avg_price": round(r[1], 2), "avg_surge": round(r[2], 4)} for r in c.fetchall()]

    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 1 OR is_surge = 'True';")
    surge_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 0 OR is_surge = 'False';")
    non_surge_count = c.fetchone()[0]

    charts = {
        "hourly_surge": hourly_surge,
        "daily_surge": daily_surge,
        "top_source_surge": top_source_surge,
        "hourly_fare": hourly_fare,
        "cab_stats": cab_stats,
        "surge_vs_non": {"surge": surge_count, "non_surge": non_surge_count}
    }

    # ---- Filter options ----
    print("Computing filter options...")
    c.execute("SELECT DISTINCT source FROM rides WHERE source IS NOT NULL ORDER BY source;")
    sources = [r[0] for r in c.fetchall()]
    c.execute("SELECT DISTINCT destination FROM rides WHERE destination IS NOT NULL ORDER BY destination;")
    destinations = [r[0] for r in c.fetchall()]

    filter_opts = {"sources": sources, "destinations": destinations, "cab_types": ["Lyft", "Uber"]}

    # ---- Sample rides (for data table) ----
    print(f"Sampling {SAMPLE_LIMIT} rides for the data table...")
    c.execute(f"""
        SELECT distance, cab_type, destination, source, price, surge_multiplier, name, datetime
        FROM rides
        ORDER BY RANDOM()
        LIMIT {SAMPLE_LIMIT};
    """)
    rows = c.fetchall()
    sample_rides = []
    for row in rows:
        sample_rides.append({
            "distance": row[0],
            "cab_type": row[1],
            "destination": row[2],
            "source": row[3],
            "price": row[4],
            "surge_multiplier": row[5],
            "name": row[6],
            "datetime": row[7],
            "is_surge": (row[5] if row[5] else 1.0) > 1.0
        })

    conn.close()
    return stats, charts, filter_opts, sample_rides


def build_html(stats, charts, filter_opts, sample_rides):
    stats_js   = json.dumps(stats)
    charts_js  = json.dumps(charts)
    filters_js = json.dumps(filter_opts)
    rides_js   = json.dumps(sample_rides)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ride Fare Surge Analysis Dashboard</title>
    <meta name="description" content="Interactive analytics dashboard for Uber and Lyft ride surge pricing in Boston. Explore fare trends, surge multipliers, and location-based insights.">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {{
            --bg-color: #0b0f19;
            --card-bg: rgba(17,25,40,.65);
            --card-border: rgba(255,255,255,.08);
            --text-primary: #f3f4f6;
            --text-secondary: #9ca3af;
            --primary: #6366f1;
            --primary-hover: #4f46e5;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --cyan: #06b6d4;
            --pink: #ec4899;
            --font-main: 'Outfit',sans-serif;
            --br: 16px;
            --tr: all .3s cubic-bezier(.4,0,.2,1);
        }}
        *{{margin:0;padding:0;box-sizing:border-box;}}
        body{{background-color:var(--bg-color);background-image:radial-gradient(at 0% 0%,rgba(99,102,241,.12) 0,transparent 50%),radial-gradient(at 100% 100%,rgba(6,182,212,.1) 0,transparent 50%);background-attachment:fixed;color:var(--text-primary);font-family:var(--font-main);min-height:100vh;line-height:1.5;overflow-x:hidden;padding:2rem 1.5rem;}}
        .container{{max-width:1440px;margin:0 auto;display:flex;flex-direction:column;gap:2rem;}}
        header{{display:flex;justify-content:space-between;align-items:center;padding:1.5rem 2rem;background:var(--card-bg);backdrop-filter:blur(16px);border:1px solid var(--card-border);border-radius:var(--br);box-shadow:0 8px 32px 0 rgba(0,0,0,.37);}}
        .header-title h1{{font-size:1.75rem;font-weight:800;background:linear-gradient(135deg,#a5b4fc,#818cf8,#6366f1,#38bdf8);-webkit-background-clip:text;-webkit-text-fill-color:transparent;letter-spacing:-.5px;}}
        .header-title p{{color:var(--text-secondary);font-size:.875rem;margin-top:.25rem;}}
        .badge{{display:flex;align-items:center;gap:.5rem;font-size:.875rem;background:rgba(16,185,129,.1);color:var(--success);padding:.5rem 1rem;border-radius:9999px;border:1px solid rgba(16,185,129,.2);font-weight:500;}}
        .dot{{width:8px;height:8px;background:var(--success);border-radius:50%;box-shadow:0 0 12px var(--success);animation:pulse 2s infinite;}}
        .metrics-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1.5rem;}}
        .metric-card{{background:var(--card-bg);backdrop-filter:blur(12px);border:1px solid var(--card-border);border-radius:var(--br);padding:1.5rem;display:flex;align-items:center;justify-content:space-between;box-shadow:0 8px 32px 0 rgba(0,0,0,.2);transition:var(--tr);position:relative;overflow:hidden;}}
        .metric-card::before{{content:'';position:absolute;top:0;left:0;width:4px;height:100%;background:var(--primary);opacity:.7;}}
        .metric-card:hover{{transform:translateY(-4px);box-shadow:0 12px 40px 0 rgba(99,102,241,.15);border-color:rgba(99,102,241,.3);}}
        .metric-card.price::before{{background:var(--cyan);}}
        .metric-card.surge::before{{background:var(--warning);}}
        .metric-card.ratio::before{{background:var(--pink);}}
        .metric-info h3{{font-size:.875rem;color:var(--text-secondary);font-weight:500;text-transform:uppercase;letter-spacing:.5px;margin-bottom:.5rem;}}
        .metric-value{{font-size:2rem;font-weight:800;letter-spacing:-.5px;}}
        .metric-sub{{font-size:.75rem;color:var(--text-secondary);margin-top:.25rem;}}
        .metric-icon{{font-size:2.25rem;opacity:.15;}}
        .charts-grid{{display:grid;grid-template-columns:repeat(12,1fr);gap:1.5rem;}}
        .chart-card{{background:var(--card-bg);backdrop-filter:blur(12px);border:1px solid var(--card-border);border-radius:var(--br);padding:1.5rem;box-shadow:0 8px 32px 0 rgba(0,0,0,.2);transition:var(--tr);display:flex;flex-direction:column;gap:1rem;min-height:380px;}}
        .chart-card:hover{{border-color:rgba(255,255,255,.15);}}
        .chart-title{{font-size:1.1rem;font-weight:700;}}
        .chart-container{{position:relative;flex-grow:1;}}
        .w-6{{grid-column:span 6;}}
        .w-4{{grid-column:span 4;}}
        .w-8{{grid-column:span 8;}}
        .w-12{{grid-column:span 12;}}
        @media(max-width:1024px){{.w-6,.w-4,.w-8{{grid-column:span 12;}}}}
        .data-section{{display:grid;grid-template-columns:300px 1fr;gap:1.5rem;align-items:start;}}
        @media(max-width:900px){{.data-section{{grid-template-columns:1fr;}}}}
        .filter-panel{{background:var(--card-bg);backdrop-filter:blur(12px);border:1px solid var(--card-border);border-radius:var(--br);padding:1.75rem 1.5rem;box-shadow:0 8px 32px 0 rgba(0,0,0,.2);position:sticky;top:2rem;display:flex;flex-direction:column;gap:1.5rem;}}
        .panel-title{{font-size:1.25rem;font-weight:700;border-bottom:1px solid var(--card-border);padding-bottom:.75rem;display:flex;justify-content:space-between;align-items:center;}}
        .form-group{{display:flex;flex-direction:column;gap:.5rem;margin-bottom:1.2rem;}}
        .form-label{{font-size:.825rem;font-weight:600;color:var(--text-secondary);text-transform:uppercase;letter-spacing:.5px;}}
        select,input{{width:100%;background:rgba(31,41,55,.5);border:1px solid var(--card-border);border-radius:8px;color:var(--text-primary);padding:.75rem 1rem;font-family:var(--font-main);font-size:.9rem;outline:none;transition:var(--tr);}}
        select:focus,input:focus{{border-color:var(--primary);box-shadow:0 0 0 2px rgba(99,102,241,.2);}}
        .range-group{{display:grid;grid-template-columns:1fr 1fr;gap:.5rem;}}
        .btn{{width:100%;padding:.85rem;border-radius:8px;font-family:var(--font-main);font-weight:600;font-size:.95rem;cursor:pointer;transition:var(--tr);border:none;display:flex;justify-content:center;align-items:center;gap:.5rem;}}
        .btn-primary{{background:linear-gradient(135deg,var(--primary),var(--primary-hover));color:#fff;box-shadow:0 4px 14px 0 rgba(99,102,241,.4);margin-bottom:.75rem;}}
        .btn-primary:hover{{transform:translateY(-2px);box-shadow:0 6px 20px 0 rgba(99,102,241,.6);}}
        .btn-secondary{{background:rgba(255,255,255,.05);color:var(--text-primary);border:1px solid var(--card-border);}}
        .btn-secondary:hover{{background:rgba(255,255,255,.1);}}
        .data-panel{{background:var(--card-bg);backdrop-filter:blur(12px);border:1px solid var(--card-border);border-radius:var(--br);box-shadow:0 8px 32px 0 rgba(0,0,0,.2);overflow:hidden;display:flex;flex-direction:column;min-height:600px;}}
        .data-panel-header{{padding:1.5rem;border-bottom:1px solid var(--card-border);display:flex;justify-content:space-between;align-items:center;background:rgba(17,25,40,.4);}}
        .total-records{{color:var(--text-secondary);font-size:.875rem;font-weight:500;}}
        .total-records span{{color:var(--primary);font-weight:700;}}
        .table-responsive{{overflow-x:auto;flex-grow:1;}}
        table{{width:100%;border-collapse:collapse;text-align:left;font-size:.875rem;}}
        th{{background:rgba(17,25,40,.8);color:var(--text-secondary);font-weight:600;text-transform:uppercase;letter-spacing:.5px;font-size:.75rem;padding:1rem 1.5rem;border-bottom:1px solid var(--card-border);}}
        td{{padding:1rem 1.5rem;border-bottom:1px solid rgba(255,255,255,.04);color:var(--text-primary);white-space:nowrap;}}
        tr:hover td{{background:rgba(255,255,255,.02);}}
        .cab-badge{{display:inline-block;padding:.25rem .5rem;border-radius:6px;font-size:.75rem;font-weight:700;text-transform:uppercase;}}
        .cab-badge.lyft{{background:rgba(236,72,153,.1);color:var(--pink);border:1px solid rgba(236,72,153,.2);}}
        .cab-badge.uber{{background:rgba(255,255,255,.08);color:#fff;border:1px solid rgba(255,255,255,.2);}}
        .price-text{{font-weight:600;color:var(--cyan);}}
        .surge-badge{{display:inline-flex;align-items:center;padding:.25rem .5rem;border-radius:6px;font-size:.75rem;font-weight:700;}}
        .surge-badge.active-surge{{background:rgba(239,68,68,.1);color:var(--danger);border:1px solid rgba(239,68,68,.25);}}
        .surge-badge.no-surge{{background:rgba(156,163,175,.08);color:var(--text-secondary);border:1px solid rgba(156,163,175,.15);}}
        .pagination-container{{display:flex;justify-content:space-between;align-items:center;padding:1.25rem 1.5rem;background:rgba(17,25,40,.4);border-top:1px solid var(--card-border);}}
        .pagination-info{{font-size:.825rem;color:var(--text-secondary);}}
        .pagination-buttons{{display:flex;gap:.5rem;}}
        .pag-btn{{background:rgba(255,255,255,.05);border:1px solid var(--card-border);border-radius:6px;color:var(--text-primary);padding:.5rem 1rem;font-size:.825rem;cursor:pointer;transition:var(--tr);font-weight:600;}}
        .pag-btn:hover:not(:disabled){{background:var(--primary);border-color:var(--primary);}}
        .pag-btn:disabled{{opacity:.3;cursor:not-allowed;}}
        .no-data-msg{{text-align:center;padding:4rem;color:var(--text-secondary);font-weight:500;display:flex;flex-direction:column;align-items:center;gap:1rem;}}
        .no-data-icon{{font-size:3rem;opacity:.3;}}
        .static-note{{font-size:.75rem;color:var(--text-secondary);background:rgba(99,102,241,.08);border:1px solid rgba(99,102,241,.15);padding:.5rem 1rem;border-radius:8px;text-align:center;}}
        @keyframes pulse{{0%,100%{{transform:scale(1);box-shadow:0 0 12px var(--success);}}50%{{transform:scale(1.1);opacity:.7;box-shadow:0 0 4px var(--success);}}}}
    </style>
</head>
<body>
<div class="container">
    <header>
        <div class="header-title">
            <h1>Ride Fare Surge Analysis</h1>
            <p>Boston · Uber &amp; Lyft · Nov–Dec 2018 &nbsp;|&nbsp; 637,976 ride records analyzed</p>
        </div>
        <div class="badge"><span class="dot"></span>Live Analytics</div>
    </header>

    <div class="metrics-grid">
        <div class="metric-card">
            <div class="metric-info">
                <h3>Total Rides</h3>
                <div class="metric-value" id="kpi-total">—</div>
                <div class="metric-sub">Analyzed datasets</div>
            </div>
            <div class="metric-icon">🚗</div>
        </div>
        <div class="metric-card price">
            <div class="metric-info">
                <h3>Avg Fare</h3>
                <div class="metric-value" id="kpi-price">—</div>
                <div class="metric-sub">Across all cab types</div>
            </div>
            <div class="metric-icon">💵</div>
        </div>
        <div class="metric-card surge">
            <div class="metric-info">
                <h3>Avg Surge</h3>
                <div class="metric-value" id="kpi-surge">—</div>
                <div class="metric-sub">Surge pricing multiplier</div>
            </div>
            <div class="metric-icon">⚡</div>
        </div>
        <div class="metric-card ratio">
            <div class="metric-info">
                <h3>Surge Ratio</h3>
                <div class="metric-value" id="kpi-ratio">—</div>
                <div class="metric-sub">Percentage of surge rides</div>
            </div>
            <div class="metric-icon">📈</div>
        </div>
    </div>

    <div class="charts-grid">
        <div class="chart-card w-8">
            <div class="chart-title">Average Surge Multiplier by Hour of Day</div>
            <div class="chart-container"><canvas id="chart-hourly-surge"></canvas></div>
        </div>
        <div class="chart-card w-4">
            <div class="chart-title">Surge vs Non-Surge Rides</div>
            <div class="chart-container"><canvas id="chart-surge-ratio"></canvas></div>
        </div>
        <div class="chart-card w-6">
            <div class="chart-title">Top 10 Pickup Locations by Surge</div>
            <div class="chart-container"><canvas id="chart-location-surge"></canvas></div>
        </div>
        <div class="chart-card w-6">
            <div class="chart-title">Average Fare Trend by Hour ($)</div>
            <div class="chart-container"><canvas id="chart-hourly-fare"></canvas></div>
        </div>
        <div class="chart-card w-12">
            <div class="chart-title">Fare &amp; Surge by Cab Product</div>
            <div class="chart-container" style="min-height:250px;"><canvas id="chart-cab-stats"></canvas></div>
        </div>
    </div>

    <div class="data-section">
        <div class="filter-panel">
            <div class="panel-title"><span>Filter Rides</span><span style="font-size:.8rem;font-weight:normal;opacity:.6;">{SAMPLE_LIMIT:,} samples</span></div>
            <div class="form-group">
                <label class="form-label" for="f-source">Pickup Location</label>
                <select id="f-source"><option value="">All Locations</option></select>
            </div>
            <div class="form-group">
                <label class="form-label" for="f-dest">Destination</label>
                <select id="f-dest"><option value="">All Destinations</option></select>
            </div>
            <div class="form-group">
                <label class="form-label" for="f-cab">Cab Provider</label>
                <select id="f-cab">
                    <option value="">All Brands</option>
                    <option value="Uber">Uber</option>
                    <option value="Lyft">Lyft</option>
                </select>
            </div>
            <div class="form-group">
                <label class="form-label">Price Range ($)</label>
                <div class="range-group">
                    <input type="number" id="f-min-price" placeholder="Min" min="0" step="1">
                    <input type="number" id="f-max-price" placeholder="Max" min="0" step="1">
                </div>
            </div>
            <div class="form-group">
                <label class="form-label">Surge Multiplier</label>
                <div class="range-group">
                    <input type="number" id="f-min-surge" placeholder="Min 1.0" min="1" step="0.25">
                    <input type="number" id="f-max-surge" placeholder="Max" min="1" step="0.25">
                </div>
            </div>
            <button id="btn-apply" class="btn btn-primary">Apply Filters</button>
            <button id="btn-reset" class="btn btn-secondary">Reset Form</button>
            <p class="static-note">Showing a representative {SAMPLE_LIMIT:,}-ride sample of the full 637,976 dataset.</p>
        </div>

        <div class="data-panel">
            <div class="data-panel-header">
                <div class="total-records">Found <span id="records-count">0</span> matching rides</div>
                <div class="pagination-info">Page <span id="pg-num" style="color:var(--primary);">1</span></div>
            </div>
            <div class="table-responsive">
                <table id="rides-table">
                    <thead>
                        <tr>
                            <th>Brand</th><th>Class</th><th>Pickup</th><th>Destination</th>
                            <th>Distance</th><th>Fare</th><th>Surge</th><th>Date/Time</th>
                        </tr>
                    </thead>
                    <tbody id="rides-tbody"></tbody>
                </table>
                <div id="no-data" class="no-data-msg" style="display:none;">
                    <span class="no-data-icon">🔎</span>
                    <p>No rides match those criteria.</p>
                </div>
            </div>
            <div class="pagination-container">
                <div class="pagination-info">
                    Rows <span id="pg-start">0</span>–<span id="pg-end">0</span>
                </div>
                <div class="pagination-buttons">
                    <button id="btn-prev" class="pag-btn" disabled>&lt; Prev</button>
                    <button id="btn-next" class="pag-btn" disabled>Next &gt;</button>
                </div>
            </div>
        </div>
    </div>
</div>

<script>
// ── Embedded data ──────────────────────────────────────────────────────────
const STATS   = {stats_js};
const CHARTS  = {charts_js};
const FILTERS = {filters_js};
const ALL_RIDES = {rides_js};
// ──────────────────────────────────────────────────────────────────────────

const PER_PAGE = 20;
let filtered = [...ALL_RIDES];
let offset = 0;

// Init
document.addEventListener('DOMContentLoaded', () => {{
    populateKPIs();
    populateFilterDropdowns();
    renderCharts();
    applyFilters();
    document.getElementById('btn-apply').addEventListener('click', () => {{ offset=0; applyFilters(); }});
    document.getElementById('btn-reset').addEventListener('click', () => {{
        ['f-source','f-dest','f-cab','f-min-price','f-max-price','f-min-surge','f-max-surge']
            .forEach(id => document.getElementById(id).value = '');
        offset = 0; applyFilters();
    }});
    document.getElementById('btn-prev').addEventListener('click', () => {{
        if(offset >= PER_PAGE) {{ offset -= PER_PAGE; renderTable(); scrollToTable(); }}
    }});
    document.getElementById('btn-next').addEventListener('click', () => {{
        offset += PER_PAGE; renderTable(); scrollToTable();
    }});
}});

function scrollToTable() {{
    document.querySelector('.data-section').scrollIntoView({{behavior:'smooth'}});
}}

function populateKPIs() {{
    document.getElementById('kpi-total').textContent = Number(STATS.total_rides).toLocaleString();
    document.getElementById('kpi-price').textContent = '$' + STATS.avg_price.toFixed(2);
    document.getElementById('kpi-surge').textContent = STATS.avg_surge.toFixed(3) + 'x';
    document.getElementById('kpi-ratio').textContent = STATS.surge_percentage.toFixed(2) + '%';
}}

function populateFilterDropdowns() {{
    const srcSel  = document.getElementById('f-source');
    const destSel = document.getElementById('f-dest');
    FILTERS.sources.forEach(s => {{ const o=document.createElement('option'); o.value=o.textContent=s; srcSel.appendChild(o); }});
    FILTERS.destinations.forEach(d => {{ const o=document.createElement('option'); o.value=o.textContent=d; destSel.appendChild(o); }});
}}

function applyFilters() {{
    const src      = document.getElementById('f-source').value;
    const dest     = document.getElementById('f-dest').value;
    const cab      = document.getElementById('f-cab').value;
    const minPrice = parseFloat(document.getElementById('f-min-price').value) || null;
    const maxPrice = parseFloat(document.getElementById('f-max-price').value) || null;
    const minSurge = parseFloat(document.getElementById('f-min-surge').value) || null;
    const maxSurge = parseFloat(document.getElementById('f-max-surge').value) || null;

    filtered = ALL_RIDES.filter(r => {{
        if(src  && r.source      !== src)  return false;
        if(dest && r.destination !== dest) return false;
        if(cab  && r.cab_type    !== cab)  return false;
        if(minPrice !== null && r.price < minPrice) return false;
        if(maxPrice !== null && r.price > maxPrice) return false;
        if(minSurge !== null && r.surge_multiplier < minSurge) return false;
        if(maxSurge !== null && r.surge_multiplier > maxSurge) return false;
        return true;
    }});
    offset = 0;
    renderTable();
}}

function renderTable() {{
    const tbody = document.getElementById('rides-tbody');
    const noData = document.getElementById('no-data');
    const table  = document.getElementById('rides-table');
    document.getElementById('records-count').textContent = filtered.length.toLocaleString();

    if(filtered.length === 0) {{
        table.style.display='none'; noData.style.display='flex';
        ['pg-start','pg-end'].forEach(id => document.getElementById(id).textContent='0');
        document.getElementById('btn-prev').disabled = true;
        document.getElementById('btn-next').disabled = true;
        return;
    }}
    table.style.display='table'; noData.style.display='none';

    const page = filtered.slice(offset, offset + PER_PAGE);
    tbody.innerHTML = '';
    page.forEach(r => {{
        const brandLow   = (r.cab_type||'').toLowerCase();
        const brandBadge = `<span class="cab-badge ${{brandLow}}">${{r.cab_type}}</span>`;
        const isSurge    = r.surge_multiplier > 1.0;
        const surgeBadge = `<span class="surge-badge ${{isSurge?'active-surge':'no-surge'}}">${{Number(r.surge_multiplier).toFixed(2)}}x</span>`;
        let dateDisplay  = r.datetime || '';
        try {{ const dt = new Date(r.datetime); if(!isNaN(dt)) dateDisplay = dt.toLocaleString(undefined,{{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:true}}); }} catch(e){{}}
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${{brandBadge}}</td><td style="font-weight:500;">${{r.name||''}}</td><td>${{r.source||''}}</td><td>${{r.destination||''}}</td><td>${{Number(r.distance).toFixed(2)}} mi</td><td class="price-text">$${{Number(r.price).toFixed(2)}}</td><td>${{surgeBadge}}</td><td style="font-size:.8rem;color:var(--text-secondary);">${{dateDisplay}}</td>`;
        tbody.appendChild(tr);
    }});

    const pgStart = offset + 1;
    const pgEnd   = offset + page.length;
    document.getElementById('pg-start').textContent = pgStart;
    document.getElementById('pg-end').textContent   = pgEnd;
    document.getElementById('pg-num').textContent   = Math.floor(offset/PER_PAGE)+1;
    document.getElementById('btn-prev').disabled    = (offset === 0);
    document.getElementById('btn-next').disabled    = (offset + PER_PAGE >= filtered.length);
}}

// ── Charts ─────────────────────────────────────────────────────────────────
const chartInstances = {{}};
function renderCharts() {{
    // 1. Hourly Surge
    chartInstances['hs'] = new Chart(document.getElementById('chart-hourly-surge').getContext('2d'), {{
        type:'bar',
        data:{{ labels:CHARTS.hourly_surge.map(d=>d.hour+':00'), datasets:[{{label:'Avg Surge Multiplier',data:CHARTS.hourly_surge.map(d=>d.avg_surge),backgroundColor:'rgba(99,102,241,.65)',borderColor:'rgba(99,102,241,1)',borderWidth:1.5,borderRadius:4,hoverBackgroundColor:'rgba(99,102,241,.95)'}}] }},
        options:{{ responsive:true,maintainAspectRatio:false,scales:{{ y:{{min:1.0,grid:{{color:'rgba(255,255,255,.05)'}},ticks:{{color:'#9ca3af'}}}},x:{{grid:{{display:false}},ticks:{{color:'#9ca3af',maxTicksLimit:12}}}} }},plugins:{{legend:{{display:false}}}} }}
    }});
    // 2. Surge vs Non-Surge
    chartInstances['sr'] = new Chart(document.getElementById('chart-surge-ratio').getContext('2d'), {{
        type:'doughnut',
        data:{{ labels:['Non-Surge','Surge (>1x)'], datasets:[{{data:[CHARTS.surge_vs_non.non_surge,CHARTS.surge_vs_non.surge],backgroundColor:['rgba(156,163,175,.25)','rgba(239,68,68,.75)'],borderColor:['rgba(156,163,175,.5)','rgba(239,68,68,1)'],borderWidth:1}}] }},
        options:{{ responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{{legend:{{position:'bottom',labels:{{color:'#f3f4f6',font:{{family:'Outfit',size:11}},boxWidth:12}}}}}} }}
    }});
    // 3. Location Surge
    const locSorted = [...CHARTS.top_source_surge].reverse();
    chartInstances['ls'] = new Chart(document.getElementById('chart-location-surge').getContext('2d'), {{
        type:'bar',
        data:{{ labels:locSorted.map(d=>d.source), datasets:[{{label:'Avg Surge',data:locSorted.map(d=>d.avg_surge),backgroundColor:'rgba(245,158,11,.65)',borderColor:'rgba(245,158,11,1)',borderWidth:1.5,borderRadius:4,hoverBackgroundColor:'rgba(245,158,11,.95)'}}] }},
        options:{{ indexAxis:'y',responsive:true,maintainAspectRatio:false,scales:{{ x:{{min:1.0,grid:{{color:'rgba(255,255,255,.05)'}},ticks:{{color:'#9ca3af'}}}},y:{{grid:{{display:false}},ticks:{{color:'#9ca3af'}}}} }},plugins:{{legend:{{display:false}}}} }}
    }});
    // 4. Hourly Fare
    chartInstances['hf'] = new Chart(document.getElementById('chart-hourly-fare').getContext('2d'), {{
        type:'line',
        data:{{ labels:CHARTS.hourly_fare.map(d=>d.hour+':00'), datasets:[{{label:'Avg Fare ($)',data:CHARTS.hourly_fare.map(d=>d.avg_price),borderColor:'rgba(6,182,212,1)',backgroundColor:'rgba(6,182,212,.1)',fill:true,tension:0.4,borderWidth:2,pointBackgroundColor:'rgba(6,182,212,1)',pointRadius:3,pointHoverRadius:5}}] }},
        options:{{ responsive:true,maintainAspectRatio:false,scales:{{ y:{{grid:{{color:'rgba(255,255,255,.05)'}},ticks:{{color:'#9ca3af'}}}},x:{{grid:{{display:false}},ticks:{{color:'#9ca3af',maxTicksLimit:12}}}} }},plugins:{{legend:{{display:false}}}} }}
    }});
    // 5. Cab Stats
    const cs = [...CHARTS.cab_stats].sort((a,b)=>b.avg_price-a.avg_price);
    chartInstances['cs'] = new Chart(document.getElementById('chart-cab-stats').getContext('2d'), {{
        type:'bar',
        data:{{ labels:cs.map(d=>d.cab_type), datasets:[
            {{label:'Avg Fare ($)',data:cs.map(d=>d.avg_price),backgroundColor:'rgba(6,182,212,.7)',borderColor:'rgba(6,182,212,1)',borderWidth:1,borderRadius:4,yAxisID:'y'}},
            {{label:'Surge Excess % (multiplier-1)*100',data:cs.map(d=>(d.avg_surge-1)*100),backgroundColor:'rgba(236,72,153,.7)',borderColor:'rgba(236,72,153,1)',borderWidth:1,borderRadius:4,yAxisID:'y1'}}
        ] }},
        options:{{ responsive:true,maintainAspectRatio:false,scales:{{ y:{{type:'linear',position:'left',title:{{display:true,text:'Fare ($)',color:'#f3f4f6'}},grid:{{color:'rgba(255,255,255,.05)'}},ticks:{{color:'#9ca3af'}}}},y1:{{type:'linear',position:'right',title:{{display:true,text:'Surge Excess %',color:'#f3f4f6'}},grid:{{drawOnChartArea:false}},ticks:{{color:'#9ca3af'}}}},x:{{ticks:{{color:'#9ca3af',font:{{size:10}}}}}} }},plugins:{{legend:{{labels:{{color:'#f3f4f6',font:{{family:'Outfit'}}}}}}}} }}
    }});
}}
</script>
</body>
</html>"""
    return html


def main():
    if not os.path.exists(DB_PATH):
        print(f"ERROR: {DB_PATH} not found. Run build_clean_db.py first.")
        sys.exit(1)

    stats, charts, filter_opts, sample_rides = compute_all()

    print(f"Generating {OUTPUT_HTML}...")
    html = build_html(stats, charts, filter_opts, sample_rides)

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(OUTPUT_HTML) / 1024
    print(f"Done! Generated {OUTPUT_HTML} ({size_kb:.0f} KB)")
    print(f"Deploy this file on Vercel as a static site.")


if __name__ == "__main__":
    main()
