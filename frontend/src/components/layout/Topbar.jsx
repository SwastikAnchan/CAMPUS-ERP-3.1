import { nitteLogo } from "../../utils/branding";
import {marksRoute} from "../../portals";
import { allowed, special, names } from "../../portals";
import { Moon, Sun } from "lucide-react";
import api from "../../services/api";
import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, Search, X, Megaphone, ChevronRight, Menu } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { getNotices } from "../../services/erpService";
import {
  getUserInitials,
  getUserDisplayName,
  getUserAccountLabel,
} from "../../utils/userUtils";
import ProfileModal from "../common/ProfileModal";

const systemNavigationLinks = [
  ...["assignments", "calendar", "services", "sessions"].map((path, i) => ({
    name: [
      "Assignments",
      "Academic calendar",
      "Requests and documents",
      "Active sessions",
    ][i],
    path: "/" + path,
    category: "Campus",
  })),
  {
    name: "Student Dashboard",
    path: "/dashboard",
    category: "General",
    role: "STUDENT",
  },
  {
    name: "Attendance Tracker & Calculator",
    path: "/attendance",
    category: "Academics",
    role: "STUDENT",
  },
  {
    name: "Semester Registration Log",
    path: "/registration",
    category: "Academics",
    role: "STUDENT",
  },
  {
    name: "No Objection Certificate (NOC)",
    path: "/noc",
    category: "Services",
    role: "STUDENT",
  },
  {
    name: "Fee Info & Receipt Portal",
    path: "/fees",
    category: "Finance",
    role: "STUDENT",
  },
  { name: "CIE marks", path: "/marks", category: "Academics", role: "STUDENT" },
  {
    name: "Campus Placement Drives",
    path: "/placement",
    category: "Career",
    role: "STUDENT",
  },
  {
    name: "Student & Faculty Discussion Forum",
    path: "/forum",
    category: "Community",
  },
  { name: "Weekly Class Timetable", path: "/timetable", category: "Academics" },
  {
    name: "Notes & Assignment Repository",
    path: "/materials",
    category: "Academics",
  },

  // Faculty Specific
  {
    name: "Faculty Dashboard & Overview",
    path: "/faculty/dashboard",
    category: "Faculty",
    role: "FACULTY",
  },
  {
    name: "Faculty Attendance Marker",
    path: "/faculty/attendance",
    category: "Faculty",
    role: "FACULTY",
  },
  {
    name: "Faculty CIE entry",
    path: "/faculty/marks",
    category: "Faculty",
    role: "FACULTY",
  },
  {
    name: "Upload Study Material",
    path: "/faculty/materials",
    category: "Faculty",
    role: "FACULTY",
  },

  // Admin Specific
  {
    name: "Admin Control Center",
    path: "/admin/dashboard",
    category: "Admin",
    role: "ADMIN",
  },
  {
    name: "NOC Applications Reviewer",
    path: "/admin/noc-review",
    category: "Admin",
    role: "ADMIN",
  },
  {
    name: "Publish Campus Notice",
    path: "/admin/notices",
    category: "Admin",
    role: "ADMIN",
  },
  {
    name: "Publish Placement Drive",
    path: "/admin/placements",
    category: "Admin",
    role: "ADMIN",
  },
];

export default function Topbar({ title = "Dashboard", onToggleMobileMenu }) {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const searchRef = useRef(null);

  const [notices, setNotices] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifOpen, setNotifOpen] = useState(false);
  const [selectedNotice, setSelectedNotice] = useState(null);
  const notifRef = useRef(null);

  const [profileOpen, setProfileOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const [{ data }, announcements] = await Promise.all([
          api.get("/exams/notifications"),
          special[user.office] ? [] : getNotices().catch(() => []),
        ]);
        if (active) {
          setNotices([...data.items, ...announcements]);
          setUnreadCount(data.unread);
        }
      } catch {
        if (active) setNotices([]);
      }
    };
    refresh();
    const timer = setInterval(refresh, 60000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    function handleClickOutside(e) {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setSearchOpen(false);
      }
      if (notifRef.current && !notifRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const [night, toggle] = useState(
    localStorage.getItem("campus-theme") === "dark",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = night ? "dark" : "light";
    localStorage.setItem("campus-theme", night ? "dark" : "light");
  }, [night]);
  const filteredLinks = [
    ...systemNavigationLinks,
    ...(!marksRoute[user.office]||user.office==='FACULTY'?[]:[{name:({ADMIN:"Academic settings",HOD:"CIE approvals",EXAM_CELL:"SEE and results"})[user.office],category:"Academics",path:marksRoute[user.office]}]),
    { name: "Laboratories", category: "Academics", path: "/labs" },
    { name: "Department reports", category: "Campus", path: "/insights" },
  ].filter((item) => {
    if (!allowed(user, item.path)) return false;
    if (
      item.role &&
      user &&
      item.role !== user.role &&
      !(user.role === "ADMIN" && item.path === "/faculty/marks")
    ) {
      return false;
    }
    if (!searchQuery.trim()) return true;
    return (
      item.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.category.toLowerCase().includes(searchQuery.toLowerCase())
    );
  });

  const handleSelectLink = (path) => {
    navigate(path);
    setSearchQuery("");
    setSearchOpen(false);
  };

  const markAllRead = async () => {
    await api.post("/exams/read");
    setUnreadCount(0);
  };

  return (
    <header className="h-16 bg-white border-b border-slate-200/80 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-30">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onToggleMobileMenu}
          aria-label="Toggle navigation"
          title="Toggle sidebar"
          className="p-1.5 -ml-1 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition shrink-0"
        >
          <Menu className="w-5 h-5" />
        </button>

        <img src={nitteLogo} alt="NITTE" className="h-6 sm:h-7 w-auto shrink-0 object-contain" />
        <h2 className="text-sm sm:text-base font-semibold text-slate-900 tracking-tight truncate">
          {title}
        </h2>
        <span className="office-tag hidden xl:inline">
          {(user?.office || user?.role || "").replaceAll("_", " ")}
        </span>
      </div>

      <div className="flex items-center gap-3 sm:gap-4">
        <button aria-label="Switch colour theme" onClick={() => toggle(!night)}>
          {night ? <Sun size={17} /> : <Moon size={17} />}
        </button>
        {/* Search */}
        <div ref={searchRef} className="relative">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setSearchOpen(true);
              }}
              onFocus={() => setSearchOpen(true)}
              aria-label="Search features" placeholder="Search features..."
              className="pl-8 pr-7 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-slate-900 w-24 sm:w-48 lg:w-56 text-slate-900 placeholder-slate-400 transition"
            />
            {searchQuery && (
              <button
                onClick={() => {
                  setSearchQuery("");
                  setSearchOpen(false);
                }}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
              >
                <X className="w-3 h-3" />
              </button>
            )}
          </div>

          {/* Search Dropdown */}
          {searchOpen && (
            <div className="fixed left-3 right-3 top-14 sm:top-auto sm:left-auto sm:absolute sm:right-0 mt-2 sm:w-96 bg-white border border-slate-200 rounded-xl shadow-lg z-50 overflow-hidden text-xs animate-slide-down">
              <div className="p-3 bg-slate-50 border-b border-slate-100 flex items-center justify-between font-medium text-slate-500">
                <span>Quick navigation</span>
                <span className="text-[11px] text-slate-400">
                  {filteredLinks.length} found
                </span>
              </div>
              <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                {filteredLinks.length > 0 ? (
                  filteredLinks.map((item, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleSelectLink(item.path)}
                      className="w-full text-left p-3 hover:bg-slate-50 flex items-center justify-between transition group"
                    >
                      <div>
                        <p className="font-medium text-slate-900 group-hover:text-slate-700 transition">
                          {item.path === "/faculty/marks"
                            ? {
                                ADMIN: "Academic settings",
                                HOD: "CIE approval",
                                EXAM_CELL: "SEE & results",
                              }[user.office] || item.name
                            : item.name}
                        </p>
                        <span className="text-[10px] text-slate-400">
                          {item.category}
                        </span>
                      </div>
                      <ChevronRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 transition" />
                    </button>
                  ))
                ) : (
                  <div className="p-6 text-center text-slate-400">
                    No matching features found
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Notifications */}
        <div ref={notifRef} className="relative">
          <button
            onClick={() => setNotifOpen(!notifOpen)}
            className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-lg relative transition"
            title="Campus notices"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="text-[10px] px-1 bg-rose-600 text-white rounded-full absolute -top-1 -right-1">
                {unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="fixed left-3 right-3 top-14 sm:top-auto sm:left-auto sm:absolute sm:right-0 mt-2 sm:w-96 bg-white border border-slate-200 rounded-xl shadow-lg z-50 overflow-hidden text-xs animate-slide-down">
              <div className="p-3.5 bg-[#0A0D14] text-white flex items-center justify-between">
                <span className="font-medium text-xs">Notifications</span>
                {unreadCount > 0 && (
                  <button
                    onClick={markAllRead}
                    className="text-[11px] text-slate-300 hover:text-white transition"
                  >
                    Mark as read
                  </button>
                )}
              </div>

              <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                {notices.length > 0 ? (
                  notices.map((n) => (
                    <div
                      key={n.id}
                      onClick={() => setSelectedNotice(n)}
                      className="p-3.5 hover:bg-slate-50 transition cursor-pointer space-y-1"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-semibold text-slate-700">
                          {n.category}
                        </span>
                        <span className="text-slate-400">{n.posted_date}</span>
                      </div>
                      <p className="font-medium text-slate-900">{n.title}</p>
                      <p className="text-slate-500 text-xs line-clamp-2">
                        {n.content}
                      </p>
                    </div>
                  ))
                ) : (
                  <div className="p-6 text-center text-slate-400">
                    No new notices
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Profile trigger */}
        <button
          onClick={() => setProfileOpen(true)}
          className="flex items-center gap-2.5 pl-3 border-l border-slate-200 hover:opacity-80 transition text-left cursor-pointer group"
          title="Open profile details"
        >
          <div className="w-7 h-7 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold text-xs shrink-0">
            {getUserInitials(user)}
          </div>
          <div className="hidden md:block">
            <p className="text-xs font-semibold text-slate-900 leading-tight">
              {getUserDisplayName(user)}
            </p>
            <p className="text-[10px] text-slate-400">
              {names[user.office || user.role]}
            </p>
          </div>
        </button>
      </div>

      <ProfileModal
        isOpen={profileOpen}
        onClose={() => setProfileOpen(false)}
        user={user}
      />

      {/* Notice Detail Modal */}
      {selectedNotice && (
        <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs z-50 flex items-center justify-center p-4 animate-fade-in">
          <div className="bg-white rounded-2xl p-6 max-w-lg w-full shadow-xl border border-slate-200 space-y-4 animate-scale-in">
            <div className="flex items-start justify-between">
              <div>
                <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                  {selectedNotice.category}
                </span>
                <h3 className="text-base font-bold text-slate-900 mt-1">
                  {selectedNotice.title}
                </h3>
              </div>
              <button
                onClick={() => setSelectedNotice(null)}
                className="p-1 text-slate-400 hover:text-slate-600 rounded-lg transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed bg-slate-50 p-4 rounded-xl border border-slate-200/70">
              {selectedNotice.content}
            </p>
            <div className="flex justify-between items-center text-xs text-slate-400 pt-2 border-t border-slate-100">
              <span>
                Issued by: {selectedNotice.posted_by || "Administration"}
              </span>
              <span>{selectedNotice.posted_date}</span>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
