import { collegeLogo } from "../../utils/branding";
import {marksRoute} from "../../portals";
import { Layers } from "lucide-react";
import { landing, names, portalPaths } from "../../portals";
import React from "react";
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  CalendarCheck,
  FileCheck,
  FileText,
  CreditCard,
  Award,
  BookOpen,
  MessageSquare,
  Briefcase,
  MessagesSquare,
  Calendar,
  BookMarked,
  LogOut,
  CheckSquare,
  Edit3,
  Upload,
  Megaphone,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  getUserInitials,
  getUserDisplayName,
  getUserAccountLabel,
} from "../../utils/userUtils";
import ProfileModal from "../common/ProfileModal";

const studentNavItems = [
  { name: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
  { name: "Study materials", path: "/materials", icon: BookMarked },
  { name: "Attendance", path: "/attendance", icon: CalendarCheck },
  { name: "Registration log", path: "/registration", icon: FileCheck },
  { name: "NOC application", path: "/noc", icon: FileText },
  { name: "Fees & receipts", path: "/fees", icon: CreditCard },
  { name: "Results", path: "/results", icon: Award },
  { name: "Internal marks", path: "/marks", icon: Award },
  { name: "Messages & grievances", path: "/messages", icon: MessageSquare },
  { name: "Placement drives", path: "/placement", icon: Briefcase },
  { name: "Discussion forum", path: "/forum", icon: MessagesSquare },
  { name: "Timetable", path: "/timetable", icon: Calendar },
];

const facultyNavItems = [
  {
    name: "Faculty dashboard",
    path: "/faculty/dashboard",
    icon: LayoutDashboard,
  },
  {
    name: "Upload notes & materials",
    path: "/faculty/materials",
    icon: Upload,
  },
  { name: "Materials repository", path: "/materials", icon: BookMarked },
  { name: "My classes", path: "/faculty/classes", icon: Users },
  { name: "Mark attendance", path: "/faculty/attendance", icon: CheckSquare },
  { name: "Enter CIE marks", path: "/faculty/marks", icon: Edit3 },
  { name: "Timetable", path: "/timetable", icon: Calendar },
  { name: "Discussion forum", path: "/forum", icon: MessagesSquare },
  { name: "Messages & grievances", path: "/messages", icon: MessageSquare },
];

const adminNavItems = [
  { name: "Academic settings", path: "/faculty/marks", icon: Award },
  { name: "Dashboard", path: "/admin/dashboard", icon: ShieldCheck },
  { name: "Materials repository", path: "/materials", icon: BookMarked },
  { name: "Admissions & fees", path: "/admin/operations", icon: FileCheck },
  { name: "Campus management", path: "/admin/campus", icon: Users },
  { name: "NOC approvals", path: "/admin/noc-review", icon: FileText },
  { name: "Publish official notice", path: "/admin/notices", icon: Megaphone },
  {
    name: "Publish placement drive",
    path: "/admin/placements",
    icon: Briefcase,
  },
  { name: "Messages & grievances", path: "/messages", icon: MessageSquare },
  { name: "Discussion forum", path: "/forum", icon: MessagesSquare },
];

export default function Sidebar({
  isMobileOpen = false,
  onCloseMobile = () => {},
  isDesktopOpen = true,
}) {
  const { logout, user } = useAuth();
  const [profileOpen, setProfileOpen] = React.useState(false);
  const role = user?.role || "STUDENT";

  let navItems = studentNavItems;
  if (role === "FACULTY") {
    navItems = facultyNavItems;
  } else if (role === "ADMIN") {
    navItems = adminNavItems;
  }

  const common = [
    { name: "Assignments", path: "/assignments", icon: BookOpen },
    { name: "Academic calendar", path: "/calendar", icon: Calendar },
    { name: "Requests & documents", path: "/services", icon: FileText },
    { name: "Active sessions", path: "/sessions", icon: ShieldCheck },
  ];
  if (role === "ADMIN" || user.office === "HOD")
    common.push({ name: "Department reports", path: "/insights", icon: Users });
  let groups =
    role === "STUDENT"
      ? [
          ["Overview", "/dashboard", "/timetable", "/calendar"],
          [
            "Academics",
            "/attendance",
            "/marks",
            "/results",
            "/assignments",
            "/materials",
          ],
          [
            "Services",
            "/fees",
            "/services",
            "/registration",
            "/noc",
            "/placement",
          ],
        ]
      : role === "ADMIN"
        ? [
            [
              "Administration",
              "/admin/dashboard",
              "/admin/campus",
              "/admin/operations",
              "/insights",
            ],
            [
              "Academic affairs",
              "/faculty/marks",
              "/calendar",
              "/assignments",
              "/services",
              "/admin/noc-review",
              "/materials",
            ],
            ["Campus", "/admin/notices", "/admin/placements"],
          ]
        : [
            [
              "Overview",
              "/faculty/dashboard",
              "/calendar",
              "/timetable",
              "/insights",
            ],
            [
              "Teaching",
              "/faculty/classes",
              "/faculty/attendance",
              "/faculty/marks",
              "/assignments",
              "/faculty/materials",
              "/materials",
            ],
            ["Services", "/services"],
          ];
  const scope = user.office || role;
  common.push({ name: "Laboratories", path: "/labs", icon: Layers });
  if (["HOD", "SUPER_ADMIN", "EXAM_CELL"].includes(scope)) {
    const home = landing[scope];
    groups = [
      [
        names[scope],
        home,
        ...(scope === "HOD"
          ? ["/faculty/marks", "/insights", "/labs", "/services"]
          : scope === "EXAM_CELL"
            ? ["/faculty/marks", "/services", "/calendar"]
            : ["/insights"]),
      ],
    ];
    navItems = [
      { name: "Overview", path: home, icon: LayoutDashboard },
      {
        name: scope === "HOD" ? "CIE & condonation" : "SEE & results",
        path: "/faculty/marks",
        icon: Award,
      },
      {
        name:
          scope === "SUPER_ADMIN"
            ? "Permissions & audit"
            : "Department reports",
        path: "/insights",
        icon: Users,
      },
    ];
  } else groups[0].push("/labs");
  groups.push(["Community", "/messages", "/forum", "/sessions"]);
  const links = [...navItems, ...common];
  navItems = groups.flatMap(([group, ...paths]) =>
    paths
      .map((path) => links.find((x) => x.path === path))
      .filter(Boolean)
      .map((item, i) => ({ ...item, group: i === 0 ? group : null })),
  );
  navItems=navItems.map(x=>x.path==="/faculty/marks"?{...x,path:marksRoute[scope]}:x)
  const renderContent = (isMobile = false) => (
    <div className="flex flex-col justify-between h-full campus-nav text-slate-300">
      <div>
        {/* Header Branding */}
        <div className="p-5 border-b border-slate-800/80 flex items-center justify-between">
          <div className="flex flex-col items-start gap-2 min-w-0">
            <img
              src={collegeLogo}
              alt=""
              className="h-auto w-full max-w-52 rounded bg-white p-1.5 object-contain"
            />
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="font-bold text-white tracking-tight text-sm">
                  CampusERP 3.1
                </span>
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              </div>
              <p className="text-[10px] text-slate-400 truncate">
                NMAMIT · Nitte
              </p>
            </div>
          </div>
          {isMobile && (
            <button
              onClick={onCloseMobile}
              className="p-1.5 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition lg:hidden"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {user.workspaces
          ?.filter((x) => x !== scope)
          .map((x) => (
            <button
              key={x}
              className="text-xs px-5 py-2 text-white"
              onClick={async () => {
                if (confirm("Sign out and continue to " + names[x] + "?")) {
                  await logout();
                  window.location.assign(
                    "/portal/" +
                      Object.keys(portalPaths).find(
                        (k) => portalPaths[k] === x,
                      ),
                  );
                }
              }}
            >
              Switch to {names[x]} →
            </button>
          ))}
        {/* Navigation Section */}
        <nav className="p-3 space-y-0.5 overflow-y-auto max-h-[calc(100vh-140px)] no-scrollbar">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <React.Fragment key={item.path}>
                {item.group && <div className="nav-group">{item.group}</div>}
                <NavLink
                  key={item.path}
                  to={item.path}
                  onClick={() => {
                    if (isMobile) onCloseMobile();
                  }}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-all duration-150 ${
                      isActive
                        ? "bg-white text-slate-950 font-semibold shadow-xs"
                        : "text-slate-400 hover:text-white hover:bg-white/5 hover:translate-x-0.5"
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" strokeWidth={1.8} />
                  <span>{item.name}</span>
                </NavLink>
              </React.Fragment>
            );
          })}
        </nav>
      </div>

      {/* User Footer & Logout */}
      <div className="p-4 border-t border-slate-800/80 bg-slate-950/40">
        <div className="flex items-center justify-between gap-2">
          <button
            onClick={() => setProfileOpen(true)}
            className="flex items-center gap-2.5 truncate hover:opacity-90 transition cursor-pointer text-left flex-1 min-w-0 group"
            title="View personal profile"
          >
            <div className="w-7 h-7 rounded-lg bg-white/10 text-white flex items-center justify-center font-bold text-xs shrink-0 border border-white/10 group-hover:border-white/30 transition">
              {getUserInitials(user)}
            </div>
            <div className="truncate">
              <p className="text-xs font-semibold text-white truncate">
                {getUserDisplayName(user)}
              </p>
              <p className="text-[10px] text-slate-400 truncate mt-0.5">
                {names[scope]}
              </p>
            </div>
          </button>
          <button
            onClick={() => {
              if (isMobile) onCloseMobile();
              logout();
            }}
            title="Sign out"
            className="p-1.5 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition shrink-0"
          >
            <LogOut className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col justify-between shrink-0 h-screen sticky top-0 border-r border-slate-800/80 transition-all duration-300 overflow-hidden ${
          isDesktopOpen
            ? "w-60"
            : "w-0 border-r-0 opacity-0 pointer-events-none"
        }`}
      >
        {renderContent(false)}
      </aside>

      {/* Mobile Drawer Slide-over */}
      {isMobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs transition-opacity animate-fade-in"
            onClick={onCloseMobile}
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] shadow-2xl border-r border-slate-800 animate-slide-up">
            {renderContent(true)}
          </aside>
        </div>
      )}

      {/* Profile Details Modal */}
      <ProfileModal
        isOpen={profileOpen}
        onClose={() => setProfileOpen(false)}
        user={user}
      />
    </>
  );
}
