# UK → India Flight Price Pipeline (GCP)

This project collects 6-month cheapest flight fare calendars every 2 hours
between:

UK Airports:
- LHR
- LGW
- MAN

Indian Airports:
- DEL, BOM, BLR, HYD, MAA

Architecture:
- Cloud Scheduler → Cloud Run → GCS → BigQuery

Output:
- Hourly/2-hourly JSON/Parquet snapshots in Google Cloud Storage

