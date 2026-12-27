import "./InternalMarks.css";
import React, { useState, useEffect } from "react";
import api, { downloadFile, errorMessage } from "../services/api";
import Card from "../components/common/Card";
import PageContainer from "../components/layout/PageContainer";

function useRecords(path, watch = false) {
  const [data, set] = useState(null);
  const [error, fail] = useState("");
  const [revision, refresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let pending = false;
    async function load() {
      if (pending || (watch && document.hidden)) return;
      pending = true;
      try {
        const response = await api.get("/exams/" + path, { signal: controller.signal });
        if (!controller.signal.aborted) {
          set(response.data);
          fail("");
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          set(null);
          fail(errorMessage(error, "Records unavailable"));
        }
      } finally {
        pending = false;
      }
    }
    load();
    const timer = watch ? window.setInterval(load, 5000) : null;
    if (watch) document.addEventListener("visibilitychange", load);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", load);
    };
  }, [path, revision, watch]);
  async function run(fn) {
    try {
      fail("");
      await fn();
      refresh((x) => x + 1);
    } catch (e) {
      fail(errorMessage(e, "Could not complete the request"));
    }
  }
  return [
    data,
    error ? (
      <p role="alert" className="text-rose-700">
        {error}
      </p>
    ) : !data ? (
      <p>Loading…</p>
    ) : null,
    run,
  ];
}
const link = "text-sm font-medium text-teal-800 underline";
function AttendanceLine({ row, run }) {
  const critical = row.flag === "Critical";
  const warning = row.flag === "Warning";
  const [reason, set] = useState("");
  if (row.attendance == null) return <p>Attendance pending</p>;
  return (
    <div
      className={
        critical
          ? "rounded bg-rose-50 p-3 text-rose-800"
          : warning
            ? "rounded bg-amber-50 p-3 text-amber-900"
            : "text-teal-800"
      }
    >
      <strong>
        {row.attendance}% · {row.flag}
      </strong>{" "}
      {row.approved && " · Condonation approved"}
      {row.planner.map((p) => (
        <p key={p.target}>
          {p.target===75?"Above ":""}{p.target}% target ·{" "}
          {p.need
            ? "Attend the next " + p.need + " classes"
            : "Can miss " + p.miss + " more"}
        </p>
      ))}
      {warning &&
        !row.approved &&
        (row.request ? (
          <p>Request submitted</p>
        ) : (
          <form
            className="flex flex-wrap gap-2 mt-2"
            onSubmit={(e) => {
              e.preventDefault();
              run(() => api.post("/exams/request/" + row.id, { reason }));
            }}
          >
            <input
              required
              minLength={3}
              maxLength={500}
              placeholder="Medical reason or certificate reference"
              className="rounded border bg-white p-2"
              value={reason}
              onChange={(e) => set(e.target.value)}
            />
            <button className={link}>Request HOD medical condonation</button>
          </form>
        ))}
    </div>
  );
}

export function Overview() {
  const [data, status, run] = useRecords("overview");
  if (!data) return status;
  return (
    <Card
      title={data.trend ? "Academic overview" : "Today’s classes"}
      className="my-4"
    >
      <div className="space-y-2 text-sm">
        {status}
        {data.today?.length === 0 && <p>No classes scheduled today.</p>}
        {data.today?.map((line, i) => (
          <p key={i}>{line}</p>
        ))}
        {data.trend && (
          <>
            <p>
              Fees collected ₹{Number(data.fees).toLocaleString("en-IN")} ·{" "}
              {data.pending} admissions pending · {data.requests.length}{" "}
              condonation requests
            </p>
            {data.requests.map((x, i) => (
              <p key={i}>{x}</p>
            ))}
            <div className="flex gap-4 flex-wrap">
              {Object.entries(data.trend).map(([day, pct]) => (
                <div key={day}>
                  <p>
                    {day} · {pct}%
                  </p>
                  <progress
                    max="100"
                    value={pct}
                    className="accent-teal-700 w-28"
                  />
                </div>
              ))}
            </div>
          </>
        )}
        {data.low?.length > 0 && <strong>Low attendance</strong>}
        {data.low?.map((x) => (
          <p key={x} className="text-rose-800">
            {x}
          </p>
        ))}
        <div className="grid sm:grid-cols-2 gap-3">
          {data.rows?.map((row) => (
            <div key={row.id} className="border-t border-slate-100 py-2">
              <p className="mb-2">
                {row.subject} · CIE {row.cie ?? "Pending"} / {row.maximum}
                {["FacultyLocked", "Submitted", "Approved"].includes(row.cie_review) && " · Provisional"}
              </p>
              <AttendanceLine row={row} run={run} />
            </div>
          ))}
        </div>
      </div>
    </Card>
  );
}

function resultLabel(grade) {
  if (!grade) return "Pending";
  return ["F", "N", "Ab"].includes(grade) ? "Fail" : "Pass";
}

function Row({ course, result }) {
  const scores = course?.scores || {};
  const extra = Object.entries(scores).filter(([k]) => !/^MSE[123]$/.test(k));
  const state = resultLabel(result?.grade);
  const label = result || course;
  const cell = (name, value) => (
    <td key={name} data-label={name}>
      {value ?? "—"}
    </td>
  );
  return (
    <tr>
      <th scope="row">
        <span className="block text-xs font-semibold text-sky-800 mb-1">
          {label.code}
        </span>
        {label.subject}
        {(extra.length > 0 || course?.theory != null) && (
          <details className="mt-2 text-xs font-normal">
            <summary className="cursor-pointer text-blue-800">
              Component scores
            </summary>
            {extra.map(([key, s]) => (
              <p className="mt-2" key={key}>
                {key} · {s.score ?? s.status} / {s.maximum}
              </p>
            ))}
            {course?.theory != null && (
              <p>
                Scaled theory {course.theory} · Practical{" "}
                {course.breakdown.PBL ?? "—"}
              </p>
            )}
          </details>
        )}
      </th>
      {[1, 2, 3].map((n) => {
        const item = scores["MSE" + n] ?? scores["SESSIONAL_" + n];
        return cell(
          "MSE" + n,
          item && (
            <>
              {item.score ?? item.status}
              <span className="text-slate-500"> / {item.maximum}</span>
            </>
          ),
        );
      })}
      {cell(
        "CIE",
        <strong>
          {result?.cie ?? course?.cie ?? "—"}
          {course?.maximum != null && " / " + course.maximum}
        </strong>,
      )}
      {cell("End-sem raw", result?.raw==null ? null : result.raw + (result.see_maximum ? " / "+result.see_maximum : ""))}
      {cell("Scaled", result?.see)}
      {cell("Total", result?.total)}
      {cell(
        "Outcome",
        <div>
          <span
            className={
              "rounded-md px-2 py-1 font-semibold " +
              (state === "Pass"
                ? "bg-emerald-50 text-emerald-800"
                : state === "Fail"
                  ? "bg-rose-50 text-rose-800"
                  : "bg-slate-100 text-slate-600")
            }
          >
            {state}
            {result?.grade && " · " + result.grade}
          </span>
          {result?.reason && <p className="mt-2 text-xs">{result.reason}</p>}
        </div>,
      )}
    </tr>
  );
}

const componentNames = {
  LAB_MSE: "Lab exam", CONDUCTION: "Conduction", RECORD: "Record",
};
function componentName(code) {
  return componentNames[code] || code.replace(/^TASK/, "Task ")
    .replace(/^MSE|^SESSIONAL_/, "MSE").replace(/^EXP/, "Experiment ")
    .replace(/^PBL/, "Practical ").replace(/^INTERNAL/, "Internal ");
}

const columns = {
  MSE1: "MSE-1", MSE2: "MSE-2", MSE3: "MSE-3",
  TASK1: "Task-1", TASK2: "Task-2", TASK3: "Task-3",
  RECORD: "Record", CONDUCTION: "Conduction", LAB_MSE: "MSE (Lab)",
};
const stages = {
  FacultyLocked: "Locked", Submitted: "In review",
  Approved: "HOD approved", Published: "Published", Pending: "Pending",
};
const roman = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
function displayScore(mark) {
  if (mark?.status === "ABSENT") return "Absent";
  return mark?.score == null ? "—" : Number(mark.score).toFixed(2);
}

function InternalGrid({ entries, term }) {
  const [expanded, expand] = useState(null);
  const rows = entries.map(({ course, result }) => {
    const scores = { ...course?.scores };
    delete scores.SEE;
    for (const n of [1, 2, 3]) {
      const legacy = "SESSIONAL_" + n;
      if (scores[legacy] && !scores["MSE" + n]) {
        scores["MSE" + n] = scores[legacy];
        delete scores[legacy];
      }
    }
    return { course, subject: course || result, scores, total: result?.cie ?? course?.cie,
      stage: result ? "Published" : course?.cie_review || "Pending" };
  });
  const keys = [...new Set([...Object.keys(columns), ...rows.flatMap(r => Object.keys(r.scores))])];
  const label = key => columns[key] || componentName(key);
  return <>
    <div className="cie-scroll" tabIndex={0} role="region" aria-label="Internal marks by subject">
      <table className="cie-matrix" aria-label="Internal assessment breakdown">
        <thead><tr>
          {["No.", "Sem", "Sub. code", "Subject name", ...keys.map(label), "Final CIE", "Status"].map(
            (title, i) => <th scope="col" key={i}>{title}</th>
          )}
        </tr></thead>
        <tbody>{rows.map(({ course, subject, scores, total, stage }, index) => {
          const id = term + "-" + (course?.id ?? subject.code);
          const open = expanded === id;
          const available = keys.filter(k => scores[k]);
          return <React.Fragment key={id}>
            <tr className="cie-line">
              <td>{index + 1}</td><td>{roman[term] || term}</td>
              <td className="cie-code">{subject.code}</td>
              <th scope="row">{available.length ?
                <button type="button" aria-expanded={open} onClick={() => expand(open ? null : id)}>
                  <span>{subject.subject}</span><span aria-hidden="true">{open ? "−" : "+"}</span>
                </button> : subject.subject}</th>
              {keys.map(key => {
                const mark = scores[key];
                return <td key={key} data-label={label(key)} className={mark ? "cie-value" : "cie-blank"}
                  title={mark ? label(key) + " · " + displayScore(mark) + " / " + mark.maximum : undefined}>
                  {displayScore(mark)}
                </td>;
              })}
              <td className="cie-total" data-label="Final CIE">
                {total == null ? "—" : Number(total).toFixed(2)}
                {course?.maximum != null && <small> / {course.maximum}</small>}
              </td>
              <td className="cie-state"><span data-stage={stage}>{stages[stage] || stage}</span></td>
            </tr>
            {open && available.length > 0 && <tr className="cie-detail">
              <td colSpan={keys.length + 6}><div>
                {available.map(key => <span key={key}>{componentName(key)} <b>{displayScore(scores[key])} / {scores[key].maximum}</b></span>)}
                {course?.theory != null && <span>Scaled theory <b>{course.theory}</b></span>}
                {course?.breakdown?.PBL != null && <span>Weighted practical <b>{course.breakdown.PBL}</b></span>}
                {course?.breakdown?.TASK != null && <span>Weighted tasks <b>{course.breakdown.TASK}</b></span>}
              </div></td>
            </tr>}
          </React.Fragment>;
        })}</tbody>
      </table>
    </div>
    <p className="cie-note">LA = task marks. A dash means unavailable or inapplicable. Select a subject marked + to see maximum and scaled marks.</p>
    <p className="cie-note">Locked marks are provisional until published. The CIE PDF includes published marks only.</p>
  </>;
}

function StudentRecord({ results = false }) {
  const [work, workStatus, run] = useRecords("mine", !results);
  const [transcript, cardStatus, download] = useRecords("results");
  const [selection, choose] = useState(null);
  const cards = transcript?.cards || [];
  const terms = [
    ...new Set(
      [...cards, ...(results ? [] : work || [])].map((x) => x.semester),
    ),
  ].sort((a, b) => b - a);
  const term = terms.includes(selection) ? selection : terms[0];
  const releases = cards.filter((c) => c.semester === term);
  const subjects = (work || []).filter((r) => r.semester === term);
  const final = releases.flatMap((c) => c.rows);
  const courses = new Map(subjects.map((r) => [r.code, r]));
  const entries = final.map((r) => ({
    course: courses.get(r.code),
    result: r,
  }));
  if (!results)
    subjects
      .filter((s) => !final.some((r) => r.code === s.code))
      .forEach((course) => entries.push({ course }));
  const stats = [
    ["Subjects", entries.length],
    ["Passed", final.filter((r) => resultLabel(r.grade) === "Pass").length],
    ["Pending", entries.filter((r) => !r.result?.grade).length],
    ["SGPA", releases.length === 1 ? (releases[0].sgpa ?? "—") : "—"],
  ];
  return (
    <PageContainer className={results ? "min-w-0" : "min-w-0 cie-page"}>
      {workStatus}
      {cardStatus}
      <section className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-sm">
        <div className={results ? "bg-gradient-to-r from-[#123c65] to-[#146aa6] text-white p-5 sm:p-6 flex flex-wrap justify-between items-center gap-4" : "cie-title"}>
          {!results && <span>{term && entries.length + (entries.length === 1 ? " subject" : " subjects")}</span>}
          <div>
            <h2 className="text-xl font-bold">
              {results ? "Semester results" : "Internal marks"}
            </h2>
            {results && <p className="text-sm text-sky-100 mt-1">
              CGPA {transcript?.cgpa ?? "—"}
              {transcript &&
                " · Backlogs " + (transcript.backlogs.join(", ") || "None")}
            </p>}
          </div>
          {term && (
            <select
              aria-label="Semester"
              className="bg-white text-slate-900 font-semibold rounded-lg px-3 py-2 text-sm"
              value={term}
              onChange={(e) => choose(Number(e.target.value))}
            >
              {terms.map((n) => (
                <option value={n} key={n}>
                  Semester {n}
                </option>
              ))}
            </select>
          )}
        </div>
        {results && term && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 p-5">
            {stats.map(([name, value]) => (
              <div key={name} className="border-l-2 border-sky-200 pl-3">
                <p className="text-xs font-medium text-slate-600">{name}</p>
                <p className="text-xl font-bold text-slate-900 tabular-nums">
                  {value}
                </p>
              </div>
            ))}
          </div>
        )}
        {!term && work && transcript && (
          <p className="p-5">
            {results ? "No published results yet." : "No courses to display."}
          </p>
        )}
      </section>
      {term && (
        <section className="overflow-hidden bg-white rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between flex-wrap gap-3 px-4 py-3 bg-[#086da6] text-white">
            <h3 className="font-semibold text-sm">
              {results ? "Semester " + term + " · Subject scores" : "MSE / CIE Details"}
            </h3>
            <div className="flex flex-wrap gap-4 text-xs font-semibold underline underline-offset-4">
              {subjects.some(s => Object.values(s.scores || {}).some(mark => mark.published)) && (
                <button
                  onClick={() =>
                    run(() =>
                      downloadFile("/reports/marksheet", "CIE.pdf", {
                        semester: term,
                      }),
                    )
                  }
                >
                  Published CIE PDF
                </button>
              )}
              {releases.map((c) => (
                <button
                  key={c.ref}
                  onClick={() =>
                    download(() =>
                      downloadFile("/exams/card/" + c.ref, "grade-card.pdf"),
                    )
                  }
                >
                  Grade card PDF{c.version > 1 && " · Revised v" + c.version}
                </button>
              ))}
            </div>
          </div>
          {!results && <InternalGrid key={term} entries={entries} term={term} />}
          {(results || final.length > 0) && <>
          {!results && <h3 className="p-4 font-semibold">Published end-semester results</h3>}
          <div className="overflow-x-auto">
            <table className="record-grid">
              <thead>
                <tr>
                  {[
                    "Subject",
                    "MSE1",
                    "MSE2",
                    "MSE3",
                    "CIE",
                    "End-sem raw",
                    "Scaled",
                    "Total",
                    "Outcome",
                  ].map((h) => (
                    <th key={h} scope="col">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {entries.filter(e => e.result).map(({ course, result }, i) => (
                  <Row
                    key={term + "-" + i + "-" + (result || course).code}
                    course={course}
                    result={result}
                  />
                ))}
              </tbody>
            </table>
          </div>
          <p className="p-4 text-xs leading-5 text-slate-600">
            Scores show marks obtained / maximum when available. Legacy sessional scores fill empty MSE columns. A dash
            means unavailable or not applicable. End-semester scores and
            outcomes appear after results are published.
          </p>
          </>}
        </section>
      )}
      {releases.map((c) => (
        <Card key={c.ref} title={"Grade details · SGPA " + (c.sgpa ?? "—")}>
          <div className="overflow-x-auto">
            <table className="record-grid">
              <thead>
                <tr>
                  {["Subject", "Credits", "Grade", "Points"].map((h) => (
                    <th scope="col" key={h}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {c.rows.map((r) => (
                  <tr key={r.code}>
                    <th scope="row">
                      {r.code} · {r.subject}
                    </th>
                    <td data-label="Credits">{r.credits}</td>
                    <td data-label="Grade">{r.grade}</td>
                    <td data-label="Points">{r.points}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ))}
    </PageContainer>
  );
}

export default function SessionalMarks() {
  return <StudentRecord />;
}
export function Results() {
  return <StudentRecord results />;
}
