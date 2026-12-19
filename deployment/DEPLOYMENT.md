# Deployment notes

## Configuration (environment variables)

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Signs login sessions. **Required** when `APP_ENV=production` | development value (local only) |
| `APP_ENV` | `production` makes the app refuse to start with the default secret key | unset |
| `DATABASE_URL` | SQLAlchemy URL of the SQLite file | `sqlite:///expenses.db` (stored in `instance/`) |
| `FLASK_DEBUG` | `1` enables debug mode when running `python app.py` | `0` |

`.env.example` in the project root lists them with safe example values.

## Docker

* `Dockerfile` – Python 3.13 slim image, installs `requirements.txt`, runs as a non-root user, serves with
  gunicorn (4 workers x 2 threads, `--preload`) on port 8000, has a `/health` HEALTHCHECK.
* The SQLite file lives in `/data`; mount a volume there (`-v expense_data:/data`) or data is lost when the
  container is removed.
* `docker-compose.yml` does the build, reads `.env`, publishes port 8000 and mounts the `/data` volume.

## Database

Tables are created automatically at start-up (`db.create_all()`), together with the default categories and
a few indexes. There is no migration tool: if a table definition changes, delete the SQLite file (development)
or migrate by hand.

## Demo data

`python deployment/seed_demo_data.py` (run in the same environment/`DATABASE_URL` as the app).

## Known limits

* SQLite allows one writer at a time; it is fine for this project's scale, not for heavy multi-user writing.
* Forms do not use CSRF tokens (not required by the SRS). Add Flask-WTF/CSRFProtect before a real deployment.
* Serve over HTTPS (reverse proxy) in a real deployment; the app itself speaks plain HTTP.
