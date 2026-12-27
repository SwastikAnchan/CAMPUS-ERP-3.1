import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { ArrowUpRight, Layers, ClipboardList, Clock3 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api, { errorMessage } from "../services/api";
import { names } from "../portals";
import Card from "../components/common/Card";
import PageContainer from "../components/layout/PageContainer";
const links = {
  HOD: [
    ["CIE and medical approvals", "/hod/review"],
    ["Department reports", "/insights"],
    ["Lab allocations", "/labs"],
    ["Student requests", "/services"],
  ],
  EXAM_CELL: [
    ["Lock CIE and enter SEE", "/examination/results"],
    ["Verify and release results", "/examination/results?tab=review"],
    ["Hall tickets and revaluation", "/services"],
    ["Examination calendar", "/calendar"],
  ],
  SUPER_ADMIN: [
    ["Manage permissions", "/insights"],
    ["Audit and delivery", "/insights"],
    ["Security sessions", "/sessions"],
  ],
};
export default function Office() {
  const { user } = useAuth(),
    role = user.office;
  const [info, set] = useState(null),
    [error, fail] = useState("");
  useEffect(() => {
    let live = true;
    api
      .get("/portals/" + role.toLowerCase() + "/summary")
      .then((r) => live && set(r.data))
      .catch((e) => live && fail(errorMessage(e, "Dashboard unavailable")));
    return () => {
      live = false;
    };
  }, [role]);
  return (
    <PageContainer>
      <div className="office space-y-5">
        <div className="office-banner">
          <p>NMAM Institute of Technology, Nitte</p>
          <h1>{names[role]}</h1>
          <span>
            {user.full_name} · {info?.department || "Campus operations"}
          </span>
        </div>
        {error ? (
          <p role="alert">{error}</p>
        ) : !info ? (
          <div className="skeleton" />
        ) : (
          <div className="grid gap-4 sm:grid-cols-3">
            {info.metrics.map(({ label, value }, i) => {
              const Icon = [Layers, ClipboardList, Clock3][i];
              return (
                <Card key={label} title={label} icon={Icon}>
                  <strong className="text-3xl">{value}</strong>
                </Card>
              );
            })}
          </div>
        )}
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="Workspace">
            {links[role].map(([name, path]) => (
              <Link className="office-link" key={name} to={path}>
                {name}
                <ArrowUpRight size={17} />
              </Link>
            ))}
          </Card>
          <Card
            title={
              role === "SUPER_ADMIN" ? "Accounts by role" : "CIE review status"
            }
          >
            {info && (
              <ResponsiveContainer width="100%" height={215}>
                <BarChart data={info.chart}>
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} width={28} />
                  <Tooltip />
                  <Bar
                    dataKey="value"
                    fill="#4656c7"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={52}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
