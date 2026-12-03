# Task 22 – solution

Read `app/config.py`: base.toml → `<APP_ENV>.toml` → `PHOTOBOX_UPLOAD_MAX_MB`. Look at how production
runs: `deploy/photobox.service` (APP_ENV=production, EnvironmentFile=deploy/production.env) →
`PHOTOBOX_UPLOAD_MAX_MB=40`. Check nginx (`client_max_body_size 100m`) does not cut lower. Answer:

    40 MB
    deploy/production.env sets PHOTOBOX_UPLOAD_MAX_MB=40, which app/config.py applies last.

(Optional one-line check: `PHOTOBOX_UPLOAD_MAX_MB=40 APP_ENV=production python -m app.main` prints 41943040 bytes.)
