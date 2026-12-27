export const names = {
  SUPER_ADMIN: "Super Administrator",
  ADMIN: "Administrator",
  EXAM_CELL: "Examination Cell",
  HOD: "Head of Department",
  STUDENT: "Student",
  FACULTY: "Faculty",
};
export const landing = {
  HOD: "/hod/dashboard",
  EXAM_CELL: "/examination/dashboard",
  SUPER_ADMIN: "/superadmin/dashboard",
  ADMIN: "/admin/dashboard",
  STUDENT: "/dashboard",
  FACULTY: "/faculty/dashboard",
};
export const portalPaths = {
  student: "STUDENT",
  admin: "ADMIN",
  superadmin: "SUPER_ADMIN",
  faculty: "FACULTY",
  hod: "HOD",
  examination: "EXAM_CELL",
};
export const special = {
  HOD: ["/hod/dashboard", "/faculty/marks", "/insights", "/services", "/labs"],
  EXAM_CELL: [
    "/examination/dashboard",
    "/faculty/marks",
    "/services",
    "/calendar",
  ],
  SUPER_ADMIN: ["/superadmin/dashboard", "/insights"],
};
export const marksRoute={HOD:"/hod/review",EXAM_CELL:"/examination/results",ADMIN:"/admin/academic",FACULTY:"/faculty/marks"}
export function allowed(u, path) {
  const scope = u.office || u.role;
  if (["/sessions", "/messages", "/forum"].includes(path)) return true;
  if(Object.values(marksRoute).includes(path))return path===marksRoute[scope]
  if (special[scope]) return special[scope].includes(path);
  if (path.startsWith("/admin/") || path === "/insights")
    return scope === "ADMIN";
  if (path.startsWith("/faculty/"))
    return (
      scope === "FACULTY" || (scope === "ADMIN" && path === "/faculty/attendance")
    );
  if (Object.values(landing).includes(path)) return landing[scope] === path;
  return true;
}
