# CampusERP engineering review

This update builds on the previously revised CampusERP workspace, including application corrections, grouped electives, student CIE visibility and lab attendance. Source inventory and automated structural review covered the project. Targeted manual tracing focused on the requested features. This is not a line-by-line certification of every legacy module.

## Confirmed issues and changes

| Area | Before and reproduction | Change |
|---|---|---|
| Marks | Old marks used IA codes while the exam engine used MSE codes. The internal view also displayed IA headings. | Unified the enum, API inputs, display, tests and report data. Migration rejects colliding keys and preserves row IDs. |
| Class selection | Teach two subjects to one cohort and open My Classes. Deduplication discarded a subject and links selected the first matching class. | Keep the subject ID in presets, roster requests, timetable filtering and both editor links. Prevent initial requests for a hardcoded semester. |
| Teacher timetable | Open the weekly timetable as a teacher. Semester and section were omitted from rows. | Class, subject, lecturer, time, period and room are visible for teaching slots and assigned lab batches. Today's classroom list also includes semester and room. |
| Individual mark visibility | Lock one component before submitting the sheet. The student previously saw nothing. | Show locked active-subject marks to the owner, keep other drafts and SEE hidden, and refresh Internal marks automatically. Existing published scores remain available. Legacy imports no longer publish drafts. |
| Marks editing | Edit two students, search for one and save. Reload lost the hidden draft. | Save all edits, validate range and precision, display invalid USNs, confirm counts and support bulk absence for visible blanks. Distinguish submitted and approved status. |
| Accidental loss | Change component, class, date or route with unsaved marks or attendance. | Warn before losing edits, guard browser exits and block review submission while edits remain. Added discard actions, loading and no-match states. |
| Attendance | Saving sent every existing mark. Removing a selected period could hide unsaved changes. | Submit only changed periods, search names and USNs, scope bulk actions to visible rows, protect edited periods and report partial batch progress. Reject duplicate period writes and cache policy and assignment lookups per request. |
| Attendance alerts | Exactly the critical threshold produced a warning despite critical eligibility. | Aligned the low-attendance email threshold. The calculator now requires a student session. |
| Assignment submission | The student form accepted text or links. The generic request limit prevented 20 MB files. | Added multipart PDF upload, private database storage, server and browser limits, due-date and grade locks, replacement and authorized downloads. Retained earlier text submissions. The desk list fetches metadata without document bytes. |
| Login | An unavailable CAPTCHA left the form generating indefinitely. A manual refresh could leave a stale answer. | Clear the old answer, ignore stale responses, display retry guidance and disable input until a challenge arrives. |
| Reports | Shared ALL-section electives could return empty class attendance. Subject-level faculty reports could include the wrong group or year. | Scope reports to the selected academic term and matching timetable membership. Use shared-section roster logic. |
| Receipts | Rapid history clicks could display an earlier response. Fee heads could be confused with amount received. | Ignore stale responses, label statement history and assessed charges, preserve decimal currency and separate paid and outstanding amounts. |
| PDF layout | Uniform column widths crowded subjects and monetary values. | Size columns by report, right-align numbers, repeat headings and split long tables. Only the supplied official letterhead is used. Missing artwork produces an explicit error. |
| Mobile | The feature search crowded the brand on small screens. | Compact search, responsive timetable rows, wrapping controls and stronger focus indicators. |

## Removal and database changes

Removed the bookstore client, staff controls, service calls, navigation, API handlers, models, enums, schemas and test scenarios. Its tables are removed by the backed-up migration. Removed deployment templates, container configuration, hosting redirects, old review inventories, demo seeding and unused client helpers from this distribution. The optional NMAM CSE catalog is retained. No user data or credentials are packaged.

Assignment PDFs have a primary key that also references the submission, enforcing one document per submission and cascading when the submission is deleted. The existing unique student/activity key is retained. Added non-null content and timestamps, byte-length checks, nonnegative grades and valid lab staff, batch and period constraints. Existing timetable, fee and assessment keys remain in force.

## Test record and limits
 
For the individual lock change, 44 SQLite tests and three focused MySQL 8.4 tests passed. The production frontend built successfully. A Chromium check with separate student and faculty sessions verified hidden draft, provisional MSE2 display on an already open mobile page, and automatic removal on unlock. All checks used isolated data. No changes were made to the live college database.

### Earlier release checks

- SQLite suite passed 44 tests. MySQL 8.4 suite passed 44 tests in an isolated instance. After the full run, focused MySQL tests also passed for deadline, exact 20 MiB upload, oversized file, malformed document, replacement, grade locking and permissions. The suite emits deprecation warnings, including datetime.utcnow.
- Ran migration preview, backup, apply and repeat apply on a separate MySQL 8.4 database. Verified all three code changes in marks and exam_scores, preserved linked values and publication/lock flags, and rejection of duplicate target keys. No migration was run on the user's database.
- Vite production build passed. Chromium checked desktop faculty login, timetable, filtered attendance, navigation warning, filtered marks save, student login, mobile assignment upload/download and student screens. A separate run checked registration, rejection, prefill, correction, resubmission, approval and login. Browser tests used an isolated database and a deterministic challenge in an external test harness. That override is not shipped.
- Rendered receipt, marksheet, attendance and a six-page attendance stress case. Checked repeated letterhead and page numbers. The automated API inventory checks which operations require authentication. Public health and pre-login account operations remain available.
- Not verified on the user's Windows installation, actual database contents, real SMTP, external hosting, physical printers, every browser, every role/endpoint combination or production load. No antivirus service is included. This update targets the requested pages and shared controls. Other pages retain their existing layouts. Legacy list pagination can still load the authorized collection before slicing. Back up and test on a copy before switching.
