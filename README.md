# CampusERP 3.1 · Local setup and upgrade

The web client uses React, Tailwind and Vite. FastAPI serves the API. Use Python 3.12, Node.js 22.12+ and MySQL 8.4. The commands below use Windows Command Prompt in VS Code. Open the extracted CampusERP-NMAM folder as the project root. Read REVIEW.md for the changes and test boundaries.

## Updating from the previous MSE release

For the individual lock update only, replace backend/app/core/exams.py, backend/app/api/routes/{exams,marks,faculty_portal}.py and frontend/src/pages/{FacultyMarksEntry,SessionalMarks}.jsx. Restart FastAPI and Vite, or rebuild the frontend if serving static files. No new database migration is needed for this change. Earlier versions still require the upgrade below.

## Existing installation

1. Stop the old backend and all writers. Keep the previous project and make an independent MySQL export. Test the upgrade on a restored copy first. Do not paste this version over an old source tree because that leaves obsolete files in place.
2. Copy your existing backend/.env into the new backend folder. Keep SECRET_KEY and credentials private. Verify DATABASE_URL points to the intended database, such as campus_erp_31. Copy backend/uploads if you have existing study materials. Keep your old backups outside the application. New assignment files are stored in MySQL.
3. From the project root, prepare the API and preview the migration.

```bat
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
set "PATH=C:\Program Files\MySQL\MySQL Server 8.4\bin;%PATH%"
where mysqldump
python migrate_academics.py
```

This update targets the MySQL CampusERP 3.1 schema with exams, labs and applications already installed. If the database name is wrong or checks report issues, stop. Resolve duplicate student/subject/assessment codes against the original records. Never delete marks to bypass a conflict. Verify missing timestamps and lab assignments against original records.

4. After reviewing the preview, run the following in the same terminal. **Applying permanently drops store_orders and store_books.** The script makes a timestamped mysqldump under backend/backups before writing. It aborts if that backup fails. Protect this folder because it includes student records and documents. MySQL DDL commits implicitly. If an operation fails, keep writers stopped, inspect the error, then correct and rerun or restore the backup into a clean database and use the previous version. A transaction rollback cannot restore dropped tables.

```bat
python migrate_academics.py --apply
python migrate_academics.py
python -m uvicorn app.main:app --reload
```

The second preview should show zero pending renames and no remaining store tables. The migration updates marks.assessment_type and exam_scores.code, reinstates the assessment enum, applies missing application review fields, adds assignment_pdfs, validates grade, timestamp and lab rules, and leaves historical audit evidence unchanged. Older API clients must send MSE1, MSE2 or MSE3. Separate historical SESSIONAL and MARKUP categories are preserved. No timetable or student import is needed.

## New installation only

Run these commands from the root instead of migrating. setup_mysql.py creates a local MySQL login, a .env with a random secret and the campus_erp and campus_erp_test schemas. Use only for a clean local setup. Enter the administrator account information you want to use when prompted.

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

## Frontend for either installation

Open a second terminal in the project root.

```bat
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173/portal/admin for administration, /portal/faculty for teaching and /login for students. Check http://127.0.0.1:8000/api/v1/health. Vite forwards /api to port 8000. A local console email transport does not deliver mail externally.

## Assignment policy

Create work under Assignments against a teaching slot. Study Materials remains a separate resource library. A student in the assigned class can upload or replace a PDF until the end of the due date in India, unless already graded. Maximum 20 MiB (20,971,520 bytes). Set MySQL max_allowed_packet to at least 64 MiB and allow 21 MiB multipart requests if using an intermediary. Clients post multipart field file to /api/v1/services/activities/{aid}/submit. Only the owner and the current slot teacher in the Faculty workspace can download from /api/v1/services/submissions/{sid}/pdf. The application checks PDF structure and rejects encrypted documents and selected active content. These checks do not provide malware scanning. Include MySQL BLOBs in backups and protect access to the database.

## Verification

Run python -m pytest -q in the backend virtual environment for temporary SQLite tests with CAMPUSERP_TEST_DATABASE_URL unset. To use MySQL, run python run_mysql_tests.py only with a disposable campus_erp_test database. The test fixture drops and recreates tables there. Never point tests at live data. Run npm run build from frontend for a production compilation check.

Verify a real class by choosing its subject in My Classes, opening attendance and marks, and reviewing the student view. Students see each locked internal component as provisional before HOD submission. Unlocking hides it again. The active Internal marks tab refreshes every five seconds. The published CIE PDF intentionally excludes drafts and provisional scores. Keep backend/data/letterhead.png in place.
