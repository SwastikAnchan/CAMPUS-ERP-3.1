import {marksRoute} from "./portals";
import { landing, portalPaths, allowed } from "./portals";
import { useLocation } from "react-router-dom";
import { Toaster } from "sonner";
const Office = lazy(() => import("./pages/Office"));
const Labs = lazy(() => import("./pages/Labs"));
import React, { lazy, Suspense } from "react";
import { createBrowserRouter, RouterProvider, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AppLayout from "./components/layout/AppLayout";
const Login = lazy(() => import("./pages/Login"));
const Signup = lazy(() => import("./pages/Signup"));
const ApplicationStatus = lazy(() => import("./pages/ApplicationStatus"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Attendance = lazy(() => import("./pages/Attendance"));
const RegistrationLog = lazy(() => import("./pages/RegistrationLog"));
const NocApplication = lazy(() => import("./pages/NocApplication"));
const FeeInfo = lazy(() => import("./pages/FeeInfo"));
const SessionalMarks = lazy(() => import("./pages/SessionalMarks"));
const Results = lazy(() => import("./pages/SessionalMarks").then(({ Results }) => ({ default: Results })));
const Sms = lazy(() => import("./pages/Sms"));
const Placement = lazy(() => import("./pages/Placement"));
const DiscussionForum = lazy(() => import("./pages/DiscussionForum"));
const Timetable = lazy(() => import("./pages/Timetable"));
const NotesAssignments = lazy(() => import("./pages/NotesAssignments"));

// Faculty Pages
const FacultyDashboard = lazy(() => import("./pages/FacultyDashboard"));

// Admin Pages
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const AdminNocReviewer = lazy(() => import("./pages/AdminNocReviewer"));
const AdminNoticePublisher = lazy(() => import("./pages/AdminNoticePublisher"));
const NotFound = lazy(() => import("./pages/NotFound"));

const Services = lazy(() => import("./pages/Services"));
const AdminOperations = lazy(() => import("./pages/AdminOperations"));
const CampusManagement = lazy(() => import("./pages/CampusManagement"));
const FacultyAttendanceMarker = lazy(
  () => import("./pages/FacultyAttendanceMarker"),
);
const FacultyClassView = lazy(() => import("./pages/FacultyClassView"));
const FacultyMarksEntry = lazy(() => import("./pages/FacultyMarksEntry"));
const FacultyUploadMaterial = lazy(
  () => import("./pages/FacultyUploadMaterial"),
);
const AdminPlacementPublisher = lazy(
  () => import("./pages/AdminPlacementPublisher"),
);

function ProtectedRoute({ children, allowedRoles }) {
  const { user, initializing } = useAuth();
  const path = useLocation().pathname;
  if (initializing)
    return (
      <p role="status" className="p-6">
        Checking session…
      </p>
    );
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if(path==="/faculty/marks" && marksRoute[user.office] && marksRoute[user.office]!==path) return <Navigate to={marksRoute[user.office]} replace/>
  if (!allowed(user, path))
    return <Navigate to={landing[user.office || user.role]} replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    // Redirect to respective dashboard if authorized elsewhere
    if (landing[user.office])
      return <Navigate to={landing[user.office]} replace />;
    if (user.role === "ADMIN")
      return <Navigate to="/admin/dashboard" replace />;
    if (user.role === "FACULTY")
      return <Navigate to="/faculty/dashboard" replace />;
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

function RootRedirect() {
  const { user, initializing } = useAuth();
  const path = useLocation().pathname;
  if (initializing)
    return (
      <p role="status" className="p-6">
        Checking session…
      </p>
    );
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (landing[user.office])
    return <Navigate to={landing[user.office]} replace />;
  if (user.role === "ADMIN") return <Navigate to="/admin/dashboard" replace />;
  if (user.role === "FACULTY")
    return <Navigate to="/faculty/dashboard" replace />;
  return <Navigate to="/dashboard" replace />;
}

function ApplicationRoutes() {
  return (
    <>
        <Toaster position="bottom-right" richColors />
        <Suspense
          fallback={
            <div role="status" aria-label="Loading" className="skeleton" />
          }
        >
          <Routes>
            {/* Public Landing & Auth Routes */}
            <Route path="/" element={<RootRedirect />} />
            {Object.keys(portalPaths).map((portal) => (
              <Route
                key={portal}
                path={"/portal/" + portal}
                element={<Login portal={portal} />}
              />
            ))}
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/application" element={<ApplicationStatus />} />

            {/* Student & Common Portal Routes */}
            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              {[
                "assignments",
                "calendar",
                "services",
                "insights",
                "sessions",
              ].map((path) => (
                <Route
                  key={path}
                  path={path}
                  element={<Services key={path} />}
                />
              ))}
              {["hod", "examination", "superadmin"].map((k) => (
                <Route key={k} path={k + "/dashboard"} element={<Office />} />
              ))}
              {["hod/review","examination/results","admin/academic"].map(path=><Route key={path} path={path} element={<FacultyMarksEntry/>}/>)}
              <Route path="labs" element={<Labs />} />
              {/* Student Specific */}
              <Route
                path="dashboard"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <Dashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="attendance"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <Attendance />
                  </ProtectedRoute>
                }
              />
              <Route
                path="registration"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <RegistrationLog />
                  </ProtectedRoute>
                }
              />
              <Route
                path="noc"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <NocApplication />
                  </ProtectedRoute>
                }
              />
              <Route
                path="fees"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <FeeInfo />
                  </ProtectedRoute>
                }
              />
              <Route
                path="results"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <Results />
                  </ProtectedRoute>
                }
              />
              <Route
                path="marks"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <SessionalMarks />
                  </ProtectedRoute>
                }
              />
              <Route
                path="placement"
                element={
                  <ProtectedRoute allowedRoles={["STUDENT"]}>
                    <Placement />
                  </ProtectedRoute>
                }
              />
              <Route
                path="materials"
                element={
                  <ProtectedRoute
                    allowedRoles={["STUDENT", "FACULTY", "ADMIN"]}
                  >
                    <NotesAssignments />
                  </ProtectedRoute>
                }
              />

              {/* Faculty Specific */}
              <Route
                path="faculty/dashboard"
                element={
                  <ProtectedRoute allowedRoles={["FACULTY"]}>
                    <FacultyDashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="faculty/classes"
                element={
                  <ProtectedRoute allowedRoles={["FACULTY", "ADMIN"]}>
                    <FacultyClassView />
                  </ProtectedRoute>
                }
              />
              <Route
                path="faculty/attendance"
                element={
                  <ProtectedRoute allowedRoles={["FACULTY", "ADMIN"]}>
                    <FacultyAttendanceMarker />
                  </ProtectedRoute>
                }
              />
              <Route
                path="faculty/marks"
                element={
                  <ProtectedRoute allowedRoles={["FACULTY", "ADMIN"]}>
                    <FacultyMarksEntry />
                  </ProtectedRoute>
                }
              />
              <Route
                path="faculty/materials"
                element={
                  <ProtectedRoute allowedRoles={["FACULTY", "ADMIN"]}>
                    <FacultyUploadMaterial />
                  </ProtectedRoute>
                }
              />

              {/* Admin Specific */}
              <Route
                path="admin/dashboard"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AdminDashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/operations"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AdminOperations />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/campus"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <CampusManagement />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/noc-review"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AdminNocReviewer />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/notices"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AdminNoticePublisher />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/placements"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AdminPlacementPublisher />
                  </ProtectedRoute>
                }
              />

              {/* Common Shared */}
              <Route path="messages" element={<Sms />} />
              <Route path="forum" element={<DiscussionForum />} />
              <Route path="timetable" element={<Timetable />} />
            </Route>

            {/* Fallback 404 Route */}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
    </>
  );
}

const router = createBrowserRouter([{path: "*", element: <ApplicationRoutes />}]);
export default function App() {
  return <AuthProvider><RouterProvider router={router} /></AuthProvider>;
}
