# Upland weather network

Daily observations from six volunteer-run stations.

- `data/stations.csv` – station ids, names, elevations
- `data/daily/<year>/<station_id>.csv` – one row per day: `date, precip_mm, tmax_c, tmin_c`.
  An empty `precip_mm` means the gauge reading is missing for that day.
- `notes/` – drafts and ideas for the newsletter
