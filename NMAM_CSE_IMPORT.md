# NMAMIT CSE catalog import

This import uses the [official department faculty page](https://nitte.edu.in/nmamit/department-computer-science.php#Faculty) and the supplied B.Tech. Computer Science and Engineering regulations and syllabus, 2024–28.

- The 52 faculty profiles retain their published designations, professional email, joining dates when listed, profile images, qualifications, experience, interests, publications and Subjects Teaching sections. A Subjects Teaching entry is a reference to the official profile. It does not establish a current section allocation.
- The Semester 1–7 scheme comes from physical PDF pages 21–27. The 41 professional elective choices come from physical page 136 and the 61 open elective choices from pages 335–336. The catalog retains open-elective restrictions, alternative options, bridges, the internship, and the value-added DevOps entry.
- The catalog records 66 scheme entries. It creates 57 distinct coded subjects. Internship I appears twice in the syllabus and has a single subject record for its Semester 4 grade. Elective slots and uncoded entries stay as curriculum records. Elective choices are stored separately so they are available for planning without being assigned to every student.
- The importer creates or reuses seven semester records for the chosen intake. Its 2024 default follows the published 2024–28 scheme. Academic years are 2024–25 for Semesters 1–2, 2025–26 for 3–4, 2026–27 for 5–6, and 2027–28 for 7. The existing CampusERP database uses a globally unique subject code, so import once for the intended academic intake. The importer reports any existing code belonging to a different term or branch and keeps the existing subject.
- New faculty profiles can be selected when manually scheduling a class. Their sign-in accounts start disabled. Records that match an existing faculty email are linked where possible, with that account's current role, credentials and profile preserved. The importer sends no email.
- Neither source publishes the actual section, instructor, room and time for every class. CampusERP keeps existing timetable slots and requires confirmed values when an administrator creates new slots.

## Import into your existing Windows installation

Use the complete examination release. Run migrate_exams.py before seeding an existing installation. The older standalone seed patch targets CampusERP 2.0 and can overwrite upgraded files. Leave your existing `backend\.env` in place so the command connects to your MySQL database.

From the project root in Command Prompt:

```cmd
cd backend
.venv\Scripts\python.exe seed_nmam_cse.py --dry-run
.venv\Scripts\python.exe seed_nmam_cse.py
```

Use `--intake-year` with the same year on both commands if you want a different intake. Dry-run creates the required catalog tables if they are missing, then rolls back the data import. Rerunning the import for the same intake updates the catalog without duplicating the accounts or subjects.

Restart the backend and open **Admin → Campus management → CSE catalog**. With Vite running, the frontend picks up the files automatically. The Classes tab takes the course code and title from the catalog along with the confirmed instructor, section, day, time, and room.
