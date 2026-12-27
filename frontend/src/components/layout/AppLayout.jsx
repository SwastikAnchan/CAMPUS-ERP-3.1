import React, { useState, useEffect } from "react";
import { Outlet, useLocation } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

import { motion } from "framer-motion";
const titleMap = {"/hod/review":"CIE and medical approvals","/examination/results":"Examination results","/admin/academic":"Academic settings",
  "/labs": "Laboratories",
  "/hod/dashboard": "Department office",
  "/examination/dashboard": "Examination Cell",
  "/superadmin/dashboard": "System administration",
  "/admin/campus": "Campus management",
  "/admin/operations": "Admissions and fees",
  "/assignments": "Assignments",
  "/services": "Requests and documents",
  "/calendar": "Academic calendar",
  "/sessions": "Account security",
  "/insights": "Department reports",
  "/dashboard": "Student dashboard",
  "/attendance": "Attendance",
  "/registration": "Semester Registration Log",
  "/noc": "No Objection Certificate (NOC) Applications",
  "/fees": "Fee Info & Receipt Portal",
  "/results": "Published results",
  "/marks": "Internal marks",
  "/messages": "Messages & Grievances",
  "/placement": "Placement Drives & Readiness",
  "/forum": "Student & Faculty Discussion Forum",
  "/timetable": "Weekly Class Timetable",
  "/materials": "Notes & Assignment Repository",
  "/faculty/dashboard": "Faculty dashboard",
  "/faculty/classes": "My classes",
  "/faculty/attendance": "Mark attendance",
  "/faculty/marks": "Examinations",
  "/faculty/materials": "Study Materials & Notes",
  "/admin/dashboard": "Administration",
  "/admin/noc-review": "NOC Submissions Reviewer",
  "/admin/notices": "Campus Notice Publisher",
  "/admin/placements": "Placement Drive Manager",
};

export default function AppLayout() {
  const location = useLocation();
  useEffect(() => {
    function label() {
      for (const t of document.querySelectorAll(
        "main table:not(.record-grid):not(.cie-matrix)",
      )) {
        const heads = [...t.querySelectorAll("thead th")].map((h) =>
          h.textContent.trim(),
        );
        if (!heads.length || t.querySelector("th[colspan]")) continue;
        t.classList.add("mobile-rows");
        for (const row of t.querySelectorAll("tbody tr"))
          [...row.cells].forEach((cell, i) => {
            cell.dataset.label = cell.colSpan === 1 ? heads[i] || "" : "";
          });
      }
    }
    label();
    const observer = new MutationObserver(label);
    observer.observe(document.querySelector("main"), {
      childList: true,
      subtree: true,
    });
    return () => observer.disconnect();
  }, []);
  const title = titleMap[location.pathname] || "CampusERP";
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(true);

  // Close mobile drawer on route navigation
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleToggleSidebar = () => {
    // If screen is mobile/tablet (< 1024px), toggle mobileMenuOpen
    if (window.innerWidth < 1024) {
      setMobileMenuOpen((prev) => !prev);
    } else {
      setDesktopSidebarOpen((prev) => !prev);
    }
  };

  return (
    <div className="erp-shell flex min-h-screen bg-[#F8F9FA] text-[#0A0D14]">
      <Sidebar
        isMobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        isDesktopOpen={desktopSidebarOpen}
        onToggleDesktop={() => setDesktopSidebarOpen((prev) => !prev)}
      />
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          title={title}
          onToggleMobileMenu={handleToggleSidebar}
          isDesktopSidebarOpen={desktopSidebarOpen}
        />
        <main className="flex-1 overflow-y-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0.5, y: 3 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.15 }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
