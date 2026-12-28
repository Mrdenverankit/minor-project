# Healthcare Management System

A Flask + MongoDB hospital-management demo with a static HTML/CSS/JavaScript frontend.
The app includes patient and doctor management, role-based dashboards, appointments,
medical records, prescriptions, lab requests, pharmacy inventory, billing, emergency
cases and operational reports.

Administrators can search patient records, review full patient details, update active
records, and archive or restore records from the Patients page. Archiving preserves
the patient history in the database.
Reception staff can record check-in vitals and refer a patient to a selected doctor
from the Reception module. Doctors see their own checkup queue, manage consultation
status, and use the existing Medical Records and Prescriptions modules for clinical
notes and medicine orders.

## Requirements

- Python 3.10 or later
- MongoDB 6.x or MongoDB Atlas
- A browser; the frontend can be served with Python's built-in HTTP server

## First-time setup (Windows PowerShell)

Run commands from the project root unless noted:

```powershell
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a unique `SECRET_KEY` plus `MONGODB_URI` for local MongoDB or
MongoDB Atlas. Use `DB_NAME=healthcare_db`. Keep `.env` private; it is ignored by Git.
MongoDB collections are created automatically when the application first writes data.
Then seed the fictional demo accounts, departments, lab tests and medicine stock:

```powershell
Set-Location backend
python -m utils.seed
```

Every seeded account uses the password `Demo@1234`:

| Role | Email |
| --- | --- |
| Admin | `admin@hms.demo` |
| Receptionist | `reception@hms.demo` |
| Doctor | `doctor@hms.demo` |
| Patient | `patient@hms.demo` |

Change demo passwords and use fictional records only. This project is a learning
demo, not a production medical-record system.

Use `http://127.0.0.1:5000/admin-login.html` for the separate admin sign-in.
After signing in, use **Create Admin** in the admin navigation to add another
administrator. Admin registration is not public; only an existing admin session
can create an admin account.

## Run

Start the app from the project root:

```powershell
Set-Location backend
python app.py
```

## Render deployment

The repository includes `render.yaml` for a Render Blueprint. The Blueprint builds
from the repository root so the Flask service can serve both the frontend and API.

1. Push the project to GitHub.
2. Create a MongoDB Atlas database and a database user with access only to that database.
   Configure Atlas network access so Render can connect.
3. In Render, choose **New > Blueprint**, connect the GitHub repository, and apply
   the Blueprint from `render.yaml`.
4. In the new service's **Environment** settings, set `MONGODB_URI` to the Atlas
   connection string. Keep the generated `SECRET_KEY`; do not commit credentials.
5. Wait for the deploy to finish, then open the service URL. The frontend and API
   use the same origin, so `FRONTEND_ORIGIN` is not needed for this deployment.
6. Confirm `https://<your-service>.onrender.com/api/health` returns
   `{"status":"ok","database":"connected"}`.

The Blueprint binds Gunicorn to Render's `$PORT`, uses `/api/health` as its
database-aware health check, and enables secure session cookies for HTTPS.
If the frontend is later hosted on a different origin, set `FRONTEND_ORIGIN` on
the Render service to that exact origin.

To load the fictional demo data, set `MONGODB_URI` in a trusted local environment,
then run the seed script from the backend directory:

```powershell
Set-Location backend
python -m utils.seed
```

Never expose the database password or use real patient information in this learning demo.

Open `http://127.0.0.1:5000/`. This single Flask server serves the frontend and API.
The backend health endpoint is
`http://127.0.0.1:5000/api/health`; it reports whether MongoDB is reachable.

Role-specific demo portals:

- Doctor registration/sign-in: `http://127.0.0.1:5000/doctor-register.html` and
  `http://127.0.0.1:5000/doctor-login.html`
- Receptionist registration/sign-in: `http://127.0.0.1:5000/receptionist-register.html` and
  `http://127.0.0.1:5000/receptionist-login.html`

Reception staff can approve appointments and send patient vitals/checkup complaints to an
assigned doctor. Doctors can use the checkup queue to record diagnosis, treatment, clinical
notes and optional medicines.

## Tests

From the project root:

```powershell
python -m pytest -q
```

Route tests mock the database-facing services and do not need a configured MongoDB
instance.

## Migrate existing MySQL data to MongoDB

The one-time migration utility copies every source table and row, including users,
doctor/receptionist/admin profiles, patients, appointments and billing records:

```powershell
Set-Location backend
$env:MYSQL_PASSWORD="your-mysql-root-password"
python -m utils.migrate_mysql_to_mongo
```

Optional source settings are `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, and
`MYSQL_DATABASE`. The default database name is `healthcare_db`.