# Michigan Math Practice By Haochen Tang

Flask demo site for a University of Michigan math practice platform. The app serves randomized Math 105, Math 115, and Math 215 practice problems, answer checking, a problem browser, and a best-effort WeBWorK PG-to-JSON converter. 

## Disclaimer:
This is an independent project and is not affiliated with, endorsed by, or connected to any university.

## Run Locally

From the project root, install dependencies and run the Flask app:

```bash
python -m pip install -r requirements.txt
cd backend
python app.py
```

Then open:

```text
http://127.0.0.1:5000
```

Optional environment variables:

- `PORT` - port for the Flask development server. Defaults to `5000`.
- `FLASK_DEBUG` - set to `1`, `true`, or `yes` only for local debugging.

## Webserver Deployment

Production entry point:

```text
backend/app.py:app
```

The root `Procfile` is suitable for platforms that support Gunicorn:

```text
web: gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT
```

The root `requirements.txt` lists all runtime dependencies:

```text
flask==3.1.0
sympy==1.13.3
gunicorn==23.0.0
```

The app expects the platform to provide `PORT`. Static files and templates are served through Flask from `backend/static/` and `backend/templates/`.
