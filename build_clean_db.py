import pandas as pd
import sqlite3
import os
import time

def main():
    start_time = time.time()
    csv_path = "Outputs/cleaned_rides.csv"
    db_path = "Sql/rides_clean.db"
    
    print(f"Checking for CSV file at {csv_path}...")
    if not os.path.exists(csv_path):
        print(f"Error: {csv_path} does not exist.")
        return
        
    print(f"Reading {csv_path}...")
    # Read CSV
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} rows. Memory usage: {df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB")
    
    # Ensure Sql directory exists
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    # If db already exists, remove it to start clean
    if os.path.exists(db_path):
        print(f"Removing existing {db_path}...")
        try:
            os.remove(db_path)
        except Exception as e:
            print(f"Could not remove {db_path}: {e}")
            print("Will attempt to overwrite instead.")
            
    print(f"Connecting to SQLite database at {db_path}...")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    print("Writing data to 'rides' table...")
    df.to_sql("rides", conn, if_exists="replace", index=False)
    
    print("Creating indexes for faster search and filtering...")
    # Add indexes for key query parameters
    c.execute("CREATE INDEX idx_rides_source ON rides(source);")
    c.execute("CREATE INDEX idx_rides_destination ON rides(destination);")
    c.execute("CREATE INDEX idx_rides_cab_type ON rides(cab_type);")
    c.execute("CREATE INDEX idx_rides_price ON rides(price);")
    c.execute("CREATE INDEX idx_rides_surge_multiplier ON rides(surge_multiplier);")
    c.execute("CREATE INDEX idx_rides_hour ON rides(hour);")
    c.execute("CREATE INDEX idx_rides_day ON rides(day);")
    
    conn.commit()
    
    print("Verifying database schema...")
    c.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = c.fetchall()
    print("Tables created:", tables)
    
    for tbl in tables:
        tbl_name = tbl[0]
        c.execute(f"SELECT COUNT(*) FROM {tbl_name};")
        row_count = c.fetchone()[0]
        print(f"Table '{tbl_name}' contains {row_count} rows.")
        
    conn.close()
    elapsed = time.time() - start_time
    print(f"Database generation completed in {elapsed:.2f} seconds.")

if __name__ == "__main__":
    main()
