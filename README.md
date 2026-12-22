# Noted

A calm, responsive note-making workspace with five-level ranking, search, filters, sorting, and colorful note cards. Notes are stored in PostgreSQL on DigitalOcean App Platform; SQLite is used automatically for local development.

## Run locally

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:8080`. To use PostgreSQL locally, set `DATABASE_URL` to a valid connection string.

## Test

```sh
python -m unittest discover -s tests -v
```

## Deploy

The app is configured for DigitalOcean App Platform in `.do/app.yaml`. It uses a Python web service on port 8080, a managed PostgreSQL dev database, and a `/health` health check. Deploy through App Platform using the GitHub source after authorizing DigitalOcean to access this repository, or use the included Dockerfile with a DigitalOcean Container Registry image.

```sh
doctl apps create --spec .do/app.yaml
```

Notes support a title, up to 10,000 characters of content, one of five colors, and a rank from 1 (low) to 5 (highest). By default, higher-ranked and recently updated notes appear first.
