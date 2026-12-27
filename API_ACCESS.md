# API access inventory

FastAPI dependency checks plus office checks for CampusERP 3.1. Signed-in handlers also check ownership, department, approval state and class assignment where relevant. Office grants supplement the underlying account role. Each office session is constrained by app/core/portals.py. Super Administrator sessions cannot exercise the normal administrator functions.
|Method|Path|Entry requirement|Handler|
|---|---|---|---|
| GET | `/api/v1/health` | Public | health.py · health_check |
| GET | `/api/v1/auth/captcha` | Public | auth.py · get_captcha |
| POST | `/api/v1/auth/portal/{portal}/login` | Public | auth.py · login |
| POST | `/api/v1/auth/login` | Public | auth.py · login |
| GET | `/api/v1/auth/me` | Signed in | auth.py · get_me |
| POST | `/api/v1/auth/forgot-password` | Public | auth.py · forgot_password |
| POST | `/api/v1/auth/verify-code` | Public | auth.py · verify_reset_code |
| POST | `/api/v1/auth/reset-password` | Public | auth.py · reset_password |
| POST | `/api/v1/auth/change-password` | Signed in | auth.py · change_password |
| GET | `/api/v1/auth/options` | Public | auth.py · account_options |
| POST | `/api/v1/auth/refresh` | Public | auth.py · refresh |
| GET | `/api/v1/students/me` | STUDENT | students.py · get_my_student_profile |
| GET | `/api/v1/dashboard` | STUDENT | dashboard.py · get_dashboard_data |
| GET | `/api/v1/attendance/semesters` | STUDENT | attendance.py · get_student_semesters |
| GET | `/api/v1/attendance/summary` | STUDENT | attendance.py · get_attendance_summary |
| GET | `/api/v1/attendance/day-wise` | STUDENT | attendance.py · get_day_wise_attendance |
| POST | `/api/v1/attendance/calculate` | STUDENT | attendance.py · calculate_attendance |
| GET | `/api/v1/registration` | STUDENT | registration.py · get_registration_history |
| POST | `/api/v1/noc` | STUDENT | noc.py · submit_noc_application |
| GET | `/api/v1/noc` | Signed in | noc.py · get_noc_applications |
| GET | `/api/v1/fees` | STUDENT | fees.py · get_fee_records |
| GET | `/api/v1/fees/{fee_id}/receipt` | Signed in | fees.py · latest_receipt |
| GET | `/api/v1/fees/{fee_id}/payments` | Signed in | fees.py · payment_history |
| GET | `/api/v1/fees/payments/{payment_id}/receipt` | Signed in | fees.py · payment_receipt |
| GET | `/api/v1/marks` | STUDENT | marks.py · get_marks |
| GET | `/api/v1/messages/recipients` | Signed in | messaging.py · get_message_recipients |
| GET | `/api/v1/messages` | Signed in | messaging.py · get_messages |
| PATCH | `/api/v1/messages/{message_id}/read` | Signed in | messaging.py · mark_read |
| PATCH | `/api/v1/messages/{message_id}/grievance` | ADMIN | messaging.py · update_grievance |
| POST | `/api/v1/messages` | Signed in | messaging.py · send_message |
| GET | `/api/v1/placements` | Signed in | placement.py · get_placement_drives |
| PATCH | `/api/v1/placements/profile` | STUDENT | placement.py · update_placement_profile |
| GET | `/api/v1/placements/applications` | STUDENT | placement.py · my_placement_applications |
| POST | `/api/v1/placements/{drive_id}/apply` | STUDENT | placement.py · apply_for_drive |
| GET | `/api/v1/placements/{drive_id}/applications` | ADMIN | placement.py · list_drive_applications |
| PATCH | `/api/v1/placements/applications/{application_id}` | ADMIN | placement.py · review_placement_application |
| GET | `/api/v1/forum` | Signed in | forum.py · get_forum_posts |
| POST | `/api/v1/forum` | Signed in | forum.py · create_forum_post |
| POST | `/api/v1/forum/{post_id}/comments` | Signed in | forum.py · post_comment |
| GET | `/api/v1/timetable` | Signed in | timetable.py · get_timetable |
| GET | `/api/v1/timetable/professional-electives` | Student | Lists choices for the student's configured Semester VI cohort |
| POST | `/api/v1/timetable/professional-electives` | Student | Saves one option per group and preserves existing choices |
| GET | `/api/v1/academic-materials` | Signed in | academic_materials.py · get_academic_materials |
| GET | `/api/v1/academic-materials/{material_id}/download` | Signed in | academic_materials.py · download_material |
| GET | `/api/v1/faculty-portal/dashboard` | FACULTY or ADMIN | faculty_portal.py · get_faculty_dashboard |
| GET | `/api/v1/faculty-portal/classes` | FACULTY or ADMIN | faculty_portal.py · get_faculty_classes |
| GET | `/api/v1/faculty-portal/students` | FACULTY or ADMIN | faculty_portal.py · get_enrolled_students |
| POST | `/api/v1/faculty-portal/attendance` | FACULTY or ADMIN | faculty_portal.py · mark_attendance |
| POST | `/api/v1/faculty-portal/marks` | FACULTY or ADMIN | faculty_portal.py · submit_sessional_marks |
| POST | `/api/v1/faculty-portal/marks/bulk` | FACULTY or ADMIN | faculty_portal.py · submit_bulk_sessional_marks |
| GET | `/api/v1/faculty-portal/records` | FACULTY or ADMIN | faculty_portal.py · class_records |
| PATCH | `/api/v1/faculty-portal/marks/{mark_id}/unlock` | ADMIN | faculty_portal.py · unlock_mark |
| POST | `/api/v1/faculty-portal/materials` | FACULTY or ADMIN | faculty_portal.py · upload_study_material |
| POST | `/api/v1/faculty-portal/materials/upload-file` | FACULTY or ADMIN | faculty_portal.py · upload_material_file |
| GET | `/api/v1/admin-portal/dashboard` | ADMIN | admin_portal.py · get_admin_dashboard |
| GET | `/api/v1/admin-portal/noc-applications` | ADMIN | admin_portal.py · get_detailed_noc_applications |
| PATCH | `/api/v1/admin-portal/noc/{noc_id}` | ADMIN | admin_portal.py · review_noc_application |
| GET | `/api/v1/admin-portal/notices` | Signed in | admin_portal.py · get_all_notices |
| POST | `/api/v1/admin-portal/notices` | ADMIN | admin_portal.py · post_notice |
| DELETE | `/api/v1/admin-portal/notices/{notice_id}` | ADMIN | admin_portal.py · delete_notice |
| GET | `/api/v1/admin-portal/placements/all` | Signed in | admin_portal.py · get_all_placement_drives |
| POST | `/api/v1/admin-portal/placements` | ADMIN | admin_portal.py · publish_placement_drive |
| DELETE | `/api/v1/admin-portal/placements/{drive_id}` | ADMIN | admin_portal.py · delete_placement_drive |
| POST | `/api/v1/admin-portal/attendance/reset` | ADMIN | admin_portal.py · reset_attendance_cycle |
| GET | `/api/v1/campus/directory` | ADMIN | campus_management.py · directory |
| POST | `/api/v1/campus/accounts` | ADMIN | campus_management.py · add_account |
| POST | `/api/v1/campus/classes` | ADMIN | campus_management.py · add_class |
| PUT | `/api/v1/campus/classes/{slot_id}` | ADMIN | campus_management.py · edit_class |
| PATCH | `/api/v1/campus/students/{student_id}/cohort` | ADMIN | campus_management.py · edit_cohort |
| PATCH | `/api/v1/campus/accounts/{user_id}/status` | ADMIN | campus_management.py · update_account_status |
| POST | `/api/v1/campus/registrations` | ADMIN | campus_management.py · register_semester |
| PUT | `/api/v1/campus/fees` | ADMIN | campus_management.py · save_fee |
| POST | `/api/v1/campus/payments` | ADMIN | campus_management.py · post_payment |
| GET | `/api/v1/campus/fees` | ADMIN | campus_management.py · list_statements |
| GET | `/api/v1/campus/audit` | ADMIN | campus_management.py · list_audit |
| GET | `/api/v1/campus/students` | ADMIN | campus_management.py · list_students |
| GET | `/api/v1/campus/directory.csv` | ADMIN | campus_management.py · export_directory |
| GET | `/api/v1/campus/fees.csv` | ADMIN | campus_management.py · export_payments |
| GET | `/api/v1/campus/audit.csv` | ADMIN | campus_management.py · export_audit |
| GET | `/api/v1/auth/registration-options` | Public | student_applications.py · registration_options |
| POST | `/api/v1/auth/register` | Public | student_applications.py · apply |
| POST | `/api/v1/auth/application/login` | CAPTCHA and original credentials | Issues an applicant-only session |
| POST | `/api/v1/auth/application/recovery` | CAPTCHA and original email/USN | Requests a recovery code for a legacy rejection |
| GET | `/api/v1/auth/application/me` | Applicant cookie | Reads the owner's application status and rejected form |
| PATCH | `/api/v1/auth/application/me` | Applicant cookie | Resubmits the owner's rejected application |
| POST | `/api/v1/auth/application/logout` | Browser request header | Clears the applicant cookie |
| GET | `/api/v1/auth/applications` | ADMIN | student_applications.py · list_applications |
| PATCH | `/api/v1/auth/applications/{application_id}` | ADMIN | student_applications.py · review |
| GET | `/api/v1/auth/applications/{application_id}/photo` | ADMIN | student_applications.py · application_photo |
| GET | `/api/v1/reports/marksheet` | Signed in | reports.py · marksheet |
| GET | `/api/v1/reports/attendance/student` | Signed in | reports.py · student_attendance |
| GET | `/api/v1/reports/attendance/class` | Signed in | reports.py · class_attendance |
| GET | `/api/v1/campus/nmam-cse` | ADMIN | nmam_cse.py · catalog |
| GET | `/api/v1/campus/nmam-cse/faculty/{site_id}` | ADMIN | nmam_cse.py · profile |
| GET | `/api/v1/exams/settings` | ADMIN | exams.py · settings |
| PUT | `/api/v1/exams/settings/{sid}` | ADMIN | exams.py · setup |
| PUT | `/api/v1/exams/settings` | ADMIN | exams.py · policy |
| GET | `/api/v1/exams/classes` | ADMIN or FACULTY | exams.py · classes |
| GET | `/api/v1/exams/mine` | STUDENT | exams.py · mine |
| GET | `/api/v1/exams/sheet/{slot_id}` | ADMIN or FACULTY | exams.py · sheet |
| POST | `/api/v1/exams/sheet/{slot_id}` | ADMIN or FACULTY | exams.py · save_sheet |
| POST | `/api/v1/exams/upload/{slot_id}/{code}` | ADMIN or FACULTY | exams.py · upload |
| GET | `/api/v1/exams/template/{slot_id}` | ADMIN or FACULTY | exams.py · template |
| GET | `/api/v1/exams/review/{slot_id}` | EXAM_CELL | exams.py · review |
| POST | `/api/v1/exams/review/{slot_id}` | EXAM_CELL | exams.py · transition |
| GET | `/api/v1/exams/results` | STUDENT | exams.py · results |
| GET | `/api/v1/exams/card/{ref}` | Signed in | exams.py · grade_card |
| GET | `/api/v1/exams/report/{slot_id}/{fmt}` | EXAM_CELL | exams.py · report |
| POST | `/api/v1/exams/request/{sid}` | STUDENT | exams.py · request_waiver |
| POST | `/api/v1/exams/approve/{slot_id}/{student_id}` | ADMIN or FACULTY | exams.py · approve |
| POST | `/api/v1/exams/activate` | ADMIN | exams.py · activate |
| POST | `/api/v1/exams/import` | ADMIN | exams.py · import_students |
| POST | `/api/v1/exams/promote/{slot_id}` | ADMIN | exams.py · promote |
| GET | `/api/v1/exams/notifications` | Signed in | exams.py · notifications |
| POST | `/api/v1/exams/read` | Signed in | exams.py · read |
| GET | `/api/v1/exams/overview` | Signed in | exams.py · overview |
| PUT | `/api/v1/services/office` | SUPER_ADMIN | services.py · grant |
| POST | `/api/v1/services/requests` | Signed in | services.py · apply |
| PATCH | `/api/v1/services/requests/{rid}` | Reviewer, excluding self | services.py · decide |
| GET | `/api/v1/services/requests/{rid}/pdf` | Student owner | services.py · document |
| GET | `/api/v1/services/documents` | Scoped reviewers | services.py · documents |
| GET | `/api/v1/services/transcript` | STUDENT | services.py · consolidated |
| POST | `/api/v1/services/activities` | Staff with activity permission | services.py · create |
| POST | `/api/v1/services/activities/{aid}/submit` | STUDENT | services.py · submit (multipart PDF) |
| GET | `/api/v1/services/submissions/{sid}/pdf` | Owner or currently assigned faculty | services.py · submission_pdf |
| PUT | `/api/v1/services/submissions/{sid}` | Assigned staff | services.py · evaluate |
| GET | `/api/v1/services/desk` | Signed in | services.py · desk |
| GET | `/api/v1/services/sessions` | Signed in | services.py · sessions |
| DELETE | `/api/v1/services/sessions/{sid}` | Signed in | services.py · revoke |
| GET | `/api/v1/services/insights` | ADMIN or HOD | services.py · insights |
| GET | `/api/v1/services/promotion/{slot_id}` | ADMIN | services.py · preview |
| GET | `/api/v1/services/directory` | ADMIN | services.py · page |
| POST | `/api/v1/services/batch` | ADMIN | services.py · batch |
| POST | `/api/v1/services/schedule` | ADMIN | services.py · schedule |
| GET | `/api/v1/services/id-card` | STUDENT | services.py · identity |
| POST | `/api/v1/services/verify-card` | Staff | services.py · verify_card |
| POST | `/api/v1/academic/review/{slot}` | Signed in | academic.py · review |
| GET | `/api/v1/academic/labs` | Signed in | academic.py · labs |
| POST | `/api/v1/academic/labs` | Signed in | academic.py · schedule |
| GET | `/api/v1/academic/labs/{lid}` | Signed in | academic.py · roll |
| POST | `/api/v1/academic/labs/{lid}` | Signed in | academic.py · mark |
| POST | `/api/v1/academic/rooms` | Signed in | academic.py · room |
| GET | `/api/v1/portals/{workspace}/summary` | Signed in | academic.py · summary |
