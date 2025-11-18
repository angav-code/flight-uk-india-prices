import os
import json
import datetime as dt

import requests
from flask import Flask, request
from google.cloud import storage

app = Flask(__name__)

BUCKET_NAME = os.environ["BUCKET_NAME"]
AMADEUS_KEY = os.environ["AMADEUS_API_KEY"]
AMADEUS_SECRET = os.environ["AMADEUS_API_SECRET"]
AMADEUS_HOST = os.environ.get("AMADEUS_HOST", "https://test.api.amadeus.com")

ORIGINS = ["LHR", "LGW", "MAN"]
DESTS_IN = ["DEL", "BOM", "BLR", "HYD", "MAA"]
HORIZON_DAYS = 180  # ~6 months

storage_client = storage.Client()
bucket = storage_client.bucket(BUCKET_NAME)

def get_access_token():
    url = f"{AMADEUS_HOST}/v1/security/oauth2/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": AMADEUS_KEY,
        "client_secret": AMADEUS_SECRET,
    }
    resp = requests.post(url, data=data, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]

def fetch_cheapest_dates(token, origin, dest):
    url = f"{AMADEUS_HOST}/v1/shopping/flight-dates"
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "origin": origin,
        "destination": dest,
        "oneWay": "false",   # round trip calendar
    }
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()

@app.route("/", methods=["POST", "GET"])
def handler():
    cron_token = os.environ.get("CRON_TOKEN")
    if cron_token and request.headers.get("X-CRON-TOKEN") != cron_token:
        return ("Unauthorized", 401)

    now = dt.datetime.utcnow().replace(microsecond=0)
    snapshot_ts = now.isoformat() + "Z"
    today = now.date()
    horizon = today + dt.timedelta(days=HORIZON_DAYS)

    token = get_access_token()

    records = []
    for origin in ORIGINS:
        for dest in DESTS_IN:
            try:
                payload = fetch_cheapest_dates(token, origin, dest)
            except Exception as e:
                print(f"Error for {origin}-{dest}: {e}")
                continue

            for item in payload.get("data", []):
                dep_str = item.get("departureDate")
                if not dep_str:
                    continue
                dep_date = dt.date.fromisoformat(dep_str)
                if not (today <= dep_date <= horizon):
                    continue

                price = item.get("price", {})
                records.append({
                    "snapshot_ts_utc": snapshot_ts,
                    "origin": origin,
                    "dest": dest,
                    "departure_date": dep_str,
                    "currency": price.get("currency"),
                    "price_total": price.get("total"),
                    "raw": item,
                })

    if records:
        y = now.strftime("%Y")
        m = now.strftime("%m")
        d = now.strftime("%d")
        h = now.strftime("%H")
        path = f"uk-india/year={y}/month={m}/day={d}/hour={h}/snapshot_{snapshot_ts}.json"
        blob = bucket.blob(path)
        blob.upload_from_string(json.dumps(records), content_type="application/json")
        print(f"Wrote {len(records)} records to {path}")

    return (f"OK {snapshot_ts} records={len(records)}", 200)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
