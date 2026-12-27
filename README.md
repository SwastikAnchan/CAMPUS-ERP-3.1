# CampusERP 3.1

A campus management system for students, faculty and administrators, built with React, FastAPI and MySQL.

![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)

## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [New installation](#new-installation)
- [Run the frontend](#run-the-frontend)
- [Upgrading an existing installation](#upgrading-an-existing-installation)
- [Assignment policy](#assignment-policy)
- [Testing and verification](#testing-and-verification)

## Features

- **Separate portals** for administration, faculty and students
- **Student applications** with admin review
- **Attendance** marking and reports
- **Internal marks** (MSE1, MSE2, MSE3 and more) with locking, HOD submission and a published CIE PDF
- **Exams, labs and timetable** management
- **Assignments** with PDF upload and grading, plus a separate study materials library
- **Fees, NOC, placements, notices and discussion forum**
- **PDF reports** on the college letterhead

<!-- Add screenshots here, for example:
## Screenshots
![Student dashboard](docs/screenshots/student-dashboard.png)
-->

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, Tailwind CSS, Vite |
| Backend | FastAPI (Python 3.12) |
| Database | MySQL 8.4 |

## Prerequisites

- Python 3.12
- Node.js 22.12 or later
- MySQL 8.4

The commands below use **Windows Command Prompt**. Run them from the project root:

```bat
git clone https://github.com/SwastikAnchan/Campus-ERP-3.1.git
cd Campus-ERP-3.1
```

See [REVIEW.md](REVIEW.md) for the changes and test boundaries.

## New installation

> Use this only for a clean local setup.

`setup_mysql.py` creates a local MySQL login, a `.env` file with a random secret, and the `campus_erp` and `campus_erp_test` schemas. Enter your administrator details when prompted.

```bat
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python setup_mysql.py
python -m app.db.init_db
set /p ADMIN_USER=Administrator username:
set /p ADMIN_EMAIL=Administrator email:
set /p ADMIN_NAME=Administrator full name:
python provision_admin.py create "%ADMIN_USER%" --email "%ADMIN_EMAIL%" --name "%ADMIN_NAME%"
python -m uvicorn app.main:app --reload
```

## Run the frontend

Open a second terminal in the project root:

```bat
cd frontend
npm ci
npm run dev
```

| Page | URL |
|---|---|
| Administration | http://localhost:5173/portal/admin |
| Faculty | http://localhost:5173/portal/faculty |
| Students | http://localhost:5173/login |
| API health check | http://127.0.0.1:8000/api/v1/health |

Vite forwards `/api` to port 8000. The local console email transport does not deliver mail externally.

## Upgrading an existing installation

This targets the MySQL CampusERP 3.1 schema with exams, labs and applications already installed.

> [!WARNING]
> Applying the migration **permanently drops `store_orders` and `store_books`**. MySQL DDL commits implicitly, so a transaction rollback cannot restore dropped tables.

<details>
<summary><b>Show upgrade steps</b></summary>

### Updating from the previous MSE release

For the individual lock update only, replace these files:

- `backend/app/core/exams.py`
- `backend/app/api/routes/exams.py`, `marks.py`, `faculty_portal.py`
- `frontend/src/pages/FacultyMarksEntry.jsx`, `SessionalMarks.jsx`

Restart FastAPI and Vite, or rebuild the frontend if serving static files. No database migration is needed. Earlier versions still require the full upgrade below.

### Full upgrade

1. Stop the old backend and all writers. Keep the previous project and make an independent MySQL export. Test the upgrade on a restored copy first. Do not paste this version over an old source tree, as that leaves obsolete files in place.
2. Copy your existing `backend/.env` into the new `backend` folder and keep `SECRET_KEY` and credentials private. Check that `DATABASE_URL` points to the intended database, such as `campus_erp_31`. Copy `backend/uploads` if you have study materials. Keep old backups outside the application. New assignment files are stored in MySQL.
3. Prepare the API and preview the migration:

```bat
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
set "PATH=C:\Program Files\MySQL\MySQL Server 8.4\bin;%PATH%"
where mysqldump
python migrate_academics.py
```

If the database name is wrong or checks report issues, **stop**. Resolve duplicate student/subject/assessment codes against the original records, and never delete marks to bypass a conflict. Verify missing timestamps and lab assignments the same way.

4. After reviewing the preview, apply it in the same terminal:

```bat
python migrate_academics.py --apply
python migrate_academics.py
python -m uvicorn app.main:app --reload
```

The script makes a timestamped `mysqldump` under `backend/backups` before writing, and aborts if the backup fails. Protect this folder, as it includes student records and documents. If an operation fails, keep writers stopped and inspect the error. Then correct and rerun, or restore the backup into a clean database and use the previous version.

The second preview should show zero pending renames and no remaining store tables.

### What the migration changes

- Updates `marks.assessment_type` and `exam_scores.code`, and reinstates the assessment enum
- Applies missing application review fields and adds `assignment_pdfs`
- Validates grade, timestamp and lab rules
- Leaves historical audit evidence and separate `SESSIONAL` and `MARKUP` categories unchanged

Older API clients must send `MSE1`, `MSE2` or `MSE3`. No timetable or student import is needed.

</details>

## Assignment policy

- Create work under **Assignments** against a teaching slot.
- Students in the assigned class can upload or replace a PDF until the end of the due date (India time), unless already graded.
- Maximum size is 20 MiB (20,971,520 bytes).
- Set MySQL `max_allowed_packet` to at least 64 MiB, and allow 21 MiB multipart requests if using an intermediary.
- Clients post the multipart field `file` to `/api/v1/services/activities/{aid}/submit`.
- Only the owner and the current slot teacher (in the Faculty workspace) can download from `/api/v1/services/submissions/{sid}/pdf`.

PDF structure is checked, and encrypted documents and selected active content are rejected. **This is not malware scanning.** Include MySQL BLOBs in backups and protect database access.

## Testing and verification

Run the backend tests on temporary SQLite, with `CAMPUSERP_TEST_DATABASE_URL` unset:

```bat
python -m pytest -q
```

To test with MySQL, run `python run_mysql_tests.py` only against a disposable `campus_erp_test` database. The test fixture **drops and recreates tables**, so never point tests at live data.

Check the production build from `frontend`:

```bat
npm run build
```

**Manual check:** choose a subject in **My Classes**, open attendance and marks, then review the student view. Students see each locked internal component as provisional before HOD submission, and unlocking hides it again. The active Internal marks tab refreshes every five seconds. The published CIE PDF excludes drafts and provisional scores.

> Keep `backend/data/letterhead.png` in place.