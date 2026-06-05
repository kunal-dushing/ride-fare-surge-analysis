import http.server
import socketserver
import urllib.parse
import json
import sqlite3
import os
import time

PORT = 8000
DB_PATH = "Sql/rides_clean.db"

# Cache variables populated at startup
STATS_CACHE = {}
CHARTS_CACHE = {}
FILTER_OPTIONS_CACHE = {}

def get_db_connection():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)

def precompute_caches():
    global STATS_CACHE, CHARTS_CACHE, FILTER_OPTIONS_CACHE
    print("Pre-computing database caches for instant response times...")
    t0 = time.time()
    
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found. Please run build_clean_db.py first.")
        return
        
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Filter options
    print("Caching filter options...")
    c.execute("SELECT DISTINCT source FROM rides WHERE source IS NOT NULL ORDER BY source;")
    sources = [row[0] for row in c.fetchall()]
    
    c.execute("SELECT DISTINCT destination FROM rides WHERE destination IS NOT NULL ORDER BY destination;")
    destinations = [row[0] for row in c.fetchall()]
    
    c.execute("SELECT DISTINCT cab_type FROM rides WHERE cab_type IS NOT NULL ORDER BY cab_type;")
    cab_types = [row[0] for row in c.fetchall()]
    
    FILTER_OPTIONS_CACHE = {
        "sources": sources,
        "destinations": destinations,
        "cab_types": cab_types
    }
    
    # 2. Stats
    print("Caching global stats...")
    c.execute("SELECT COUNT(*) FROM rides;")
    total_rides = c.fetchone()[0]
    
    c.execute("SELECT AVG(price) FROM rides;")
    avg_price = c.fetchone()[0]
    
    c.execute("SELECT AVG(surge_multiplier) FROM rides;")
    avg_surge = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 1 OR is_surge = 'True';")
    surge_rides = c.fetchone()[0]
    
    surge_percentage = (surge_rides / total_rides * 100) if total_rides > 0 else 0
    
    STATS_CACHE = {
        "total_rides": total_rides,
        "avg_price": round(avg_price, 2) if avg_price else 0.0,
        "avg_surge": round(avg_surge, 3) if avg_surge else 1.0,
        "surge_rides": surge_rides,
        "surge_percentage": round(surge_percentage, 2)
    }
    
    # 3. Charts
    print("Caching chart data...")
    # Hourly surge
    c.execute("SELECT hour, AVG(surge_multiplier) FROM rides GROUP BY hour ORDER BY hour;")
    hourly_surge = [{"hour": row[0], "avg_surge": round(row[1], 4)} for row in c.fetchall()]
    
    # Daily surge
    c.execute("SELECT day, AVG(surge_multiplier) FROM rides GROUP BY day;")
    day_map = {row[0]: round(row[1], 4) for row in c.fetchall()}
    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    daily_surge = [{"day": day, "avg_surge": day_map.get(day, 1.0)} for day in day_order]
    
    # Top pickup locations by surge
    c.execute("SELECT source, AVG(surge_multiplier) FROM rides GROUP BY source ORDER BY AVG(surge_multiplier) DESC LIMIT 10;")
    top_source_surge = [{"source": row[0], "avg_surge": round(row[1], 4)} for row in c.fetchall()]
    
    # Hourly fare
    c.execute("SELECT hour, AVG(price) FROM rides GROUP BY hour ORDER BY hour;")
    hourly_fare = [{"hour": row[0], "avg_price": round(row[1], 2)} for row in c.fetchall()]
    
    # Cab type surge and fare
    c.execute("SELECT cab_type, AVG(price), AVG(surge_multiplier) FROM rides GROUP BY cab_type;")
    cab_stats = [{"cab_type": row[0], "avg_price": round(row[1], 2), "avg_surge": round(row[2], 4)} for row in c.fetchall()]
    
    # Surge vs non-surge count
    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 1 OR is_surge = 'True';")
    surge_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM rides WHERE is_surge = 0 OR is_surge = 'False';")
    non_surge_count = c.fetchone()[0]
    surge_vs_non = {
        "surge": surge_count,
        "non_surge": non_surge_count
    }
    
    CHARTS_CACHE = {
        "hourly_surge": hourly_surge,
        "daily_surge": daily_surge,
        "top_source_surge": top_source_surge,
        "hourly_fare": hourly_fare,
        "cab_stats": cab_stats,
        "surge_vs_non": surge_vs_non
    }
    
    conn.close()
    print(f"Pre-computation complete in {time.time() - t0:.2f} seconds.")

class DashboardRequestHandler(http.server.BaseHTTPRequestHandler):
    def get_db_connection(self):
        return get_db_connection()

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query_params = urllib.parse.parse_qs(parsed_url.query)

        self.cors_headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        }

        if path == "/":
            self.serve_html()
        elif path == "/api/filter-options":
            self.send_json_response(FILTER_OPTIONS_CACHE)
        elif path == "/api/stats":
            self.send_json_response(STATS_CACHE)
        elif path == "/api/charts":
            self.send_json_response(CHARTS_CACHE)
        elif path == "/api/rides":
            self.handle_rides(query_params)
        else:
            self.send_error(404, "Not Found")

    def do_OPTIONS(self):
        self.send_response(204)
        for key, val in self.cors_headers.items():
            self.send_header(key, val)
        self.end_headers()

    def send_json_response(self, data, status_code=200):
        try:
            json_str = json.dumps(data)
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            for key, val in self.cors_headers.items():
                self.send_header(key, val)
            self.end_headers()
            self.wfile.write(json_str.encode("utf-8"))
        except Exception as e:
            # Avoid sending headers again if they were already sent
            try:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(f"Internal Server Error: {str(e)}".encode("utf-8"))
            except:
                pass

    def serve_html(self):
        html_path = "index.html"
        if not os.path.exists(html_path):
            self.send_error(404, "HTML file not found.")
            return

        try:
            with open(html_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))
        except Exception as e:
            self.send_error(500, f"Error reading HTML file: {str(e)}")

    def handle_rides(self, query_params):
        try:
            limit = int(query_params.get("limit", [50])[0])
            offset = int(query_params.get("offset", [0])[0])
            
            source = query_params.get("source", [""])[0]
            destination = query_params.get("destination", [""])[0]
            cab_type = query_params.get("cab_type", [""])[0]
            
            min_price = query_params.get("min_price", [""])[0]
            max_price = query_params.get("max_price", [""])[0]
            min_surge = query_params.get("min_surge", [""])[0]
            max_surge = query_params.get("max_surge", [""])[0]
            
            conditions = []
            params = []
            
            if source:
                conditions.append("source = ?")
                params.append(source)
            if destination:
                conditions.append("destination = ?")
                params.append(destination)
            if cab_type:
                conditions.append("cab_type = ?")
                params.append(cab_type)
            if min_price:
                conditions.append("price >= ?")
                params.append(float(min_price))
            if max_price:
                conditions.append("price <= ?")
                params.append(float(max_price))
            if min_surge:
                conditions.append("surge_multiplier >= ?")
                params.append(float(min_surge))
            if max_surge:
                conditions.append("surge_multiplier <= ?")
                params.append(float(max_surge))
                
            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
            
            conn = self.get_db_connection()
            c = conn.cursor()
            
            # Get total count
            count_query = f"SELECT COUNT(*) FROM rides{where_clause};"
            c.execute(count_query, params)
            total_records = c.fetchone()[0]
            
            # Get rows
            data_query = f"""
                SELECT distance, cab_type, time_stamp, destination, source, price, surge_multiplier, id, name, datetime, is_surge
                FROM rides
                {where_clause}
                ORDER BY datetime DESC
                LIMIT ? OFFSET ?;
            """
            data_params = params + [limit, offset]
            c.execute(data_query, data_params)
            rows = c.fetchall()
            
            rides = []
            for row in rows:
                rides.append({
                    "distance": row[0],
                    "cab_type": row[1],
                    "time_stamp": row[2],
                    "destination": row[3],
                    "source": row[4],
                    "price": row[5],
                    "surge_multiplier": row[6],
                    "id": row[7],
                    "name": row[8],
                    "datetime": row[9],
                    "is_surge": bool(row[10])
                })
                
            conn.close()
            
            self.send_json_response({
                "rides": rides,
                "total": total_records,
                "limit": limit,
                "offset": offset
            })
        except Exception as e:
            self.send_json_response({"error": str(e)}, 500)

class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True

def run():
    # Precompute caches before starting the web server loop
    precompute_caches()
    
    server_address = ("", PORT)
    httpd = ThreadedHTTPServer(server_address, DashboardRequestHandler)
    print(f"Starting server on port {PORT}...")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        httpd.server_close()

if __name__ == "__main__":
    run()
