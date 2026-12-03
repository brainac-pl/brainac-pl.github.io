"""Export active_vix_vw (+ hourly VIX index) to data.json.
Usage: DATABASE_URL=postgres://... [VIX_TZ=Europe/Warsaw] python export_data.py
"""
import os, json, calendar, datetime, time, urllib.request
from zoneinfo import ZoneInfo
import psycopg2

# Timezone of your contract timestamps (broker/server time). VIX bars are converted
# from UTC into this zone so both series line up on the chart.
VIX_TZ = os.environ.get("VIX_TZ", "Europe/Warsaw")

def to_epoch(v):
    """Accepts datetime objects or ISO strings like '2025-06-17 22:00:00'.
    Timezone-aware values are converted to UTC; naive ones are used as-is."""
    if isinstance(v, str):
        v = datetime.datetime.fromisoformat(v.strip())
    if v.tzinfo is not None:
        v = v.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return calendar.timegm(v.timetuple())

def fetch_vix(start_epoch):
    """Hourly ^VIX from Yahoo Finance (hourly history is limited to ~730 days)."""
    now = int(time.time())
    p1 = max(start_epoch - 2 * 86400, now - 729 * 86400)
    if p1 > start_epoch:
        print("Note: Yahoo only provides ~730 days of hourly data; VIX starts later than contracts.")
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX"
           f"?period1={p1}&period2={now}&interval=60m&includePrePost=true")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    res = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    tz, t, c = ZoneInfo(VIX_TZ), [], []
    for ts, close in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if close is None: continue
        local = datetime.datetime.fromtimestamp(ts, tz)
        t.append(calendar.timegm(local.timetuple())); c.append(round(float(close), 3))
    return {"t": t, "c": c, "tz": VIX_TZ}

conn = psycopg2.connect(os.environ["DATABASE_URL"])
cur = conn.cursor()
cur.execute("""
    SELECT key, contract, datetime, close
    FROM active_vix_vw
    WHERE close IS NOT NULL
    ORDER BY key, datetime
""")
contracts, n = {}, 0
for key, name, dt, close in cur:
    c = contracts.setdefault(key, {"name": name, "t": [], "c": []})
    c["t"].append(to_epoch(dt))
    c["c"].append(round(float(close), 3))
    n += 1
out = {"contracts": contracts}
print(f"Wrote {n} bars across {len(contracts)} contracts: {', '.join(contracts)}")

def load_old_vix():
    try:
        return json.load(open("data.json")).get("vix")
    except Exception:
        return None

old = load_old_vix()
try:
    start = min(c["t"][0] for c in contracts.values())
    new = fetch_vix(start)
    if old and old.get("tz") == new["tz"]:
        # Merge: keep bars that Yahoo no longer serves, let fresh bars win on overlap.
        merged = dict(zip(old["t"], old["c"]))
        merged.update(zip(new["t"], new["c"]))
        ts = sorted(merged)
        new = {"t": ts, "c": [merged[t] for t in ts], "tz": new["tz"]}
    elif old:
        print(f"VIX_TZ changed ({old.get('tz')} -> {new['tz']}); old VIX history dropped.")
    out["vix"] = new
    print(f"VIX: {len(new['t'])} hourly bars total")
except Exception as e:
    print("VIX fetch failed:", e)
    if old:
        out["vix"] = old; print("Kept previous VIX data")

json.dump(out, open("data.json", "w"), separators=(",", ":"))
