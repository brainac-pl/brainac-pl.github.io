"""Export active_vix_vw to a compact data.json.
Usage: DATABASE_URL=postgres://... python export_data.py
"""
import os, json, calendar, datetime
import psycopg2

conn = psycopg2.connect(os.environ["DATABASE_URL"])
cur = conn.cursor()
cur.execute("""
    SELECT key, contract, datetime, close
    FROM active_vix_vw
    WHERE close IS NOT NULL
    ORDER BY key, datetime
""")

def to_epoch(v):
    """Accepts datetime objects or ISO strings like '2025-06-17 22:00:00'.
    Timezone-aware values are converted to UTC; naive ones are used as-is."""
    if isinstance(v, str):
        v = datetime.datetime.fromisoformat(v.strip())
    if v.tzinfo is not None:
        v = v.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return calendar.timegm(v.timetuple())

contracts = {}
n = 0
for key, name, dt, close in cur:
    c = contracts.setdefault(key, {"name": name, "t": [], "c": []})
    c["t"].append(to_epoch(dt))
    c["c"].append(round(float(close), 3))
    n += 1

json.dump({"contracts": contracts}, open("data.json", "w"), separators=(",", ":"))
print(f"Wrote {n} bars across {len(contracts)} contracts: {', '.join(contracts)}")
