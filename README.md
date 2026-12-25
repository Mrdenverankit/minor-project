# Healthcare Management System

A Flask + MySQL hospital-management demo with a static HTML/CSS/JavaScript frontend.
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
- MySQL 8.x
- A browser; the frontend can be served with Python's built-in HTTP server

## First-time setup (Windows PowerShell)

Run commands from the project root unless noted:

```powershell
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a unique `SECRET_KEY` and the credentials for your local MySQL
account. Keep `.env` private; it is ignored by Git.

Create the `healthcare_db` schema by running `database\healthcare_db.sql` in MySQL
Workbench or with the MySQL command-line client. **The SQL script drops and
recreates `healthcare_db`; back up any existing database before running it.**
For an existing installation, apply the additive
`database\migrations\001_patient_checkups.sql` migration instead of recreating the
database.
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

The repository includes `render.yaml` for a Render Web Service:

1. Create a reachable MySQL 8 database and import `database/healthcare_db.sql`.
2. In Render, choose **New > Blueprint** and connect this GitHub repository.
3. Set `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `FRONTEND_ORIGIN`.
4. Deploy the blueprint. Render starts the service with Gunicorn.

The health endpoint is `/api/health`; it should return `200` only when MySQL is reachable.

Open `http://127.0.0.1:5000/`. This single Flask server serves the frontend and API.
The backend health endpoint is
`http://127.0.0.1:5000/api/health`; it reports whether MySQL is reachable.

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

Route tests mock the database-facing services and do not need a configured MySQL
instance.