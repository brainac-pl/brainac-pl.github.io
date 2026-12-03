"""Export active_vix_vw to a compact data.json.
Usage: DATABASE_URL=postgres://... python export_data.py
"""
import os, json, calendar
import psycopg2

conn = psycopg2.connect(os.environ["DATABASE_URL"])
cur = conn.cursor()
cur.execute("""
    SELECT key, contract, datetime, close
    FROM active_vix_vw
    WHERE close IS NOT NULL
    ORDER BY key, datetime
""")

contracts = {}
n = 0
for key, name, dt, close in cur:
    c = contracts.setdefault(key, {"name": name, "t": [], "c": []})
    c["t"].append(calendar.timegm(dt.timetuple()))  # datetime stored as naive; treated as-is
    c["c"].append(round(float(close), 3))
    n += 1

json.dump({"contracts": contracts}, open("data.json", "w"), separators=(",", ":"))
print(f"Wrote {n} bars across {len(contracts)} contracts: {', '.join(contracts)}")
