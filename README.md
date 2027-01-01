# CampusERP 3.1

CampusERP connects student applications, classroom work and exam results in one web application. Faculty can record attendance and grades for their classes, department heads can review marks, and students can track their progress through publication of the final report.

[Local setup](#local-setup) · [Upgrades](#upgrading-an-existing-installation) · [Assignment uploads](#assignment-policy) · [Testing](#testing-and-verification)

## What each portal supports

| User | Tasks |
| --- | --- |
| Applicants | Submit an application and check its review status. |
| Students | Check attendance, download study materials, submit assignments, view marks and track fees and clearance requests. |
| Faculty | Open a teaching slot, mark attendance, grade PDFs and lock individual assessment scores. |
| Department heads and exam staff | Review submitted marks and manage exam results and published reports. |
| Administrators | Review applications and manage student records, timetables and labs. |

CampusERP also includes placement listings, notices, discussion forums and PDF reports on college letterhead.

### How marks reach students

When a teacher locks an internal assessment such as MSE1, students can see that score as **provisional**. Unlocking it hides the score again. Faculty submit marks to the head of department for review. The published continuous internal evaluation (CIE) PDF excludes drafts and provisional scores.

## Local setup

The [React frontend](frontend/) uses Vite and Tailwind CSS. The [FastAPI backend](backend/) stores application data in MySQL.

Install Git, Python 3.12, Node.js 22.12 or later and MySQL 8.4. Start MySQL and have the local MySQL administrator password ready. The commands below use **Windows Command Prompt**.

```bat
git clone https://github.com/SwastikAnchan/Campus-ERP-3.1.git
cd Campus-ERP-3.1
```

Already running CampusERP? Follow the [upgrade guide](#upgrading-an-existing-installation).

### 1. Start the backend

> Use this only for a clean local setup.

`setup_mysql.py` creates a local MySQL login, a `.env` file with a random secret, and the `campus_erp` and `campus_erp_test` schemas. The setup script asks for the MySQL administrator password. The later prompts create a separate CampusERP administrator account with a 12–128 character password. Keep `backend/.env` private.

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

### 2. Start the frontend

Open a second terminal in the project root:

```bat
cd frontend
npm ci
npm run dev
```

| Page | URL |
|---|---|
| Apply | http://localhost:5173/signup |
| Application status | http://localhost:5173/application |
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

From `backend` with the virtual environment active, run the backend tests on temporary SQLite, with `CAMPUSERP_TEST_DATABASE_URL` unset:

```bat
python -m pytest -q
```

To test with MySQL, run `python run_mysql_tests.py` only against a disposable `campus_erp_test` database. The test fixture **drops and recreates tables**, so never point tests at live data.

Check the production build from `frontend`:

```bat
npm run build
```

**Manual check** — Open a subject in **My Classes** and record attendance. Lock one internal score and check the student’s **Internal marks** tab. It refreshes every five seconds. Confirm that unlocking the score hides it again.

Keep [the college letterhead](backend/data/letterhead.png) in place for PDF reports.

## Further reading

- [API routes and access requirements](API_ACCESS.md)
- [NMAM CSE data import](NMAM_CSE_IMPORT.md)
- [Release review and test coverage](REVIEW.md)
