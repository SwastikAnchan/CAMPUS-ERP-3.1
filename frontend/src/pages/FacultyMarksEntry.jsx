import useUnsaved, { confirmDiscard } from "../components/common/useUnsaved";
import RuleFields from "../components/common/RuleFields";
import React, { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import PageContainer from "../components/layout/PageContainer";
import Card from "../components/common/Card";
import api, { downloadFile, errorMessage } from "../services/api";

const input =
  "rounded-lg border border-slate-300 bg-white p-2 text-sm max-w-full";
const button =
  "rounded-lg bg-slate-900 text-white text-sm px-3 py-2 disabled:opacity-50";
const secondary =
  "rounded-lg bg-slate-100 text-sm px-3 py-2 disabled:opacity-50";
const bar = "flex gap-2 items-center flex-wrap my-3";
const base = "/exams/";
function Upload({ path, run, title }) {
  return (
    <label className={secondary + " cursor-pointer"}>
      {title}
      <input
        className="sr-only"
        type="file"
        accept=".xlsx,.csv"
        onChange={(e) => {
          const file = e.target.files[0];
          if (!file) return;
          const form = new FormData();
          form.append("file", file);
          e.target.value = "";
          if (confirm("Import scores from this file?")) run(() => api.post(base + path, form, {headers: {"Content-Type":"multipart/form-data"}}));
        }}
      />
    </label>
  );
}

function Settings({ data, run }) {
  const [id, select] = useState(0);
  const subject = data.subjects.find((s) => s.id === id) || data.subjects[0];
  const [faculty, pick] = useState([]);
  function save(e, path) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    run(() =>
      api.put(
        base + path,
        form.has("kind")
          ? { kind: form.get("kind"), formula: JSON.parse(form.get("json")) }
          : JSON.parse(form.get("json")),
      ),
    );
  }
  return (
    <div className="space-y-4">
      {subject && (
        <Card
          title="Subject assessment formula"
          subtitle="Separate component maxima with commas. Check all thresholds before saving."
        >
          <select
            aria-label="Subject"
            className={input}
            value={subject.id}
            onChange={(e) => select(+e.target.value)}
          >
            {data.subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.code} · {s.name}
              </option>
            ))}
          </select>
          <form
            key={subject.id}
            onSubmit={(e) => save(e, "settings/" + subject.id)}
          >
            <select
              aria-label="Course type"
              className={input + " my-2"}
              name="kind"
              defaultValue={subject.kind}
            >
              {["THEORY", "LAB", "IPCC_PBL", "CIE_ONLY"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <RuleFields initial={subject.formula} />
            <button className={button}>Save subject</button>
          </form>
        </Card>
      )}
      <Card title="Institution rules">
        <details>
          <summary className="cursor-pointer text-sm">
            Edit thresholds, grade bands, rounding, GPA and email alerts
          </summary>
          <form onSubmit={(e) => save(e, "settings")}>
            <RuleFields initial={data.rules} />
            <button className={button}>Save rules</button>
          </form>
        </details>
      </Card>
      <Card
        title="Faculty invitations"
        subtitle="Activates imported profiles and emails password setup instructions."
      >
        <div className="grid sm:grid-cols-2 text-sm gap-2 max-h-64 overflow-auto">
          {data.faculty.map((f) => (
            <label key={f.id}>
              <input
                type="checkbox"
                checked={faculty.includes(f.id)}
                onChange={(e) =>
                  pick(
                    e.target.checked
                      ? [...faculty, f.id]
                      : faculty.filter((i) => i !== f.id),
                  )
                }
              />{" "}
              {f.name}
            </label>
          ))}
        </div>
        <div className={bar}>
          <button
            className={secondary}
            onClick={() => pick(data.faculty.map((f) => f.id))}
          >
            Select all
          </button>
          <button
            className={button}
            disabled={!faculty.length}
            onClick={() => run(() => api.post(base + "activate", faculty))}
          >
            Activate and invite ({faculty.length})
          </button>
        </div>
      </Card>
      <Card
        title="Import students"
        subtitle="Upload CSV or XLSX. Each student receives an account invitation."
      >
        <div className={bar}>
          <a
            className={secondary}
            download="students.csv"
            href="data:text/csv,usn,full_name,email,branch,semester,section%0A"
          >
            CSV template
          </a>
          <Upload run={run} path="import" title="Import roster" />
        </div>
      </Card>
    </div>
  );
}

function Review({ data, run, slot }) {
  const [at, time] = useState("");
  const action = (name) =>
    run(() =>
      api.post(base + "review/" + slot, {
        action: name,
        at: name === "schedule" ? new Date(at).toISOString() : null,
      }),
    );
  return (
    <Card
      title={"Semester results · " + data.state + " · v" + (data.version || 1)}
      subtitle="Includes every subject scheduled for this cohort and academic term. Unpublish before issuing a correction."
    >
      <div className={bar}>
        {data.state === "Draft" && (
          <button className={button} onClick={() => action("verify")}>
            Verify cohort
          </button>
        )}
        {data.state === "Verified" && (
          <>
            <button className={secondary} onClick={() => action("draft")}>
              Return to draft
            </button>
            <button className={button} onClick={() => action("publish")}>
              Publish now
            </button>
            <input
              type="datetime-local"
              aria-label="Publication time"
              value={at}
              onChange={(e) => time(e.target.value)}
              className={input}
            />
            <button
              disabled={!at}
              className={secondary}
              onClick={() => action("schedule")}
            >
              Schedule
            </button>
            {data.scheduled && <span>Scheduled {data.scheduled} UTC</span>}
          </>
        )}
        {data.state === "Published" && (
          <>
            <button
              className={button}
              onClick={() => {
                if (
                  confirm(
                    "Withdraw this cohort’s results and start a new version?",
                  )
                )
                  action("unpublish");
              }}
            >
              Unpublish
            </button>
            {["csv", "pdf"].map((fmt) => (
              <button
                className={secondary}
                key={fmt}
                onClick={() =>
                  run(() =>
                    downloadFile(
                      base + "report/" + slot + "/" + fmt,
                      "class-results." + fmt,
                    ),
                  )
                }
              >
                Report {fmt.toUpperCase()}
              </button>
            ))}
          </>
        )}
      </div>
      {data.students.map((s) => (
        <div
          key={s.rows[0].usn}
          className="border-t border-slate-200 py-3 text-sm"
        >
          <strong>
            {s.rows[0].name} · {s.rows[0].usn} · SGPA{" "}
            {s.rows.every((r) => r.grade) ? (s.sgpa ?? "—") : "Pending"}
          </strong>
          {s.rows.map((r) => (
            <p key={r.code}>
              {r.code} · CIE {r.cie ?? "—"} · SEE {r.see ?? "—"} · Total{" "}
              {r.total ?? "—"} · {r.grade} {r.reason}
            </p>
          ))}
        </div>
      ))}
    </Card>
  );
}

function Sheet({ data, run, slot, onDirty }) {
  const { user } = useAuth();
  const role = user.office;
  const state = data.review?.state || "Draft";
  const canWrite =
    (role === "FACULTY" && state === "Draft") ||
    (role === "EXAM_CELL" && state === "Locked");

  const [choice, choose] = useState(
    sessionStorage.getItem("exam-component-" + slot) || "",
  );
  const code =
    (Object.hasOwn(data.limits, choice) ? choice : "") ||
    Object.keys(data.limits)[0];
  const [draft, set] = useState({});
  const [search, filter] = useState("");
  const count = Object.keys(draft).length;
  useEffect(() => { onDirty(count > 0); return () => onDirty(false); }, [count, onDirty]);
  const valid = value => {
    const raw = value.trim().toUpperCase();
    return ["ABSENT", "NOT_ENTERED"].includes(raw) || (/^\d+(?:\.\d{1,4})?$/.test(raw) && Number(raw) <= data.limits[code]);
  };
  const invalid = Object.keys(draft).filter(k => !valid(draft[k]));
  const [warning, warn] = useState("");
  if (!code) return <Card>No end-semester assessment for this course.</Card>;
  const stats = data.stats[code];
  const rows = data.rows.filter((r) =>
    (r.usn + " " + r.name).toLowerCase().includes(search.toLowerCase()),
  );
  function submit(action) {
    const selected = (action === "save" ? data.rows : rows).filter((r) =>
      action === "save" ? draft[r.usn] !== undefined :
        r.scores[code] && r.scores[code].status !== "NOT_ENTERED" &&
        Boolean(r.scores[code].locked) === (action === "unlock"),
    );
    if (!selected.length) return warn("No saved scores match your selection.");
    if (invalid.length) return warn("Fix invalid marks before saving.");
    const notice = code === "SEE" || action === "save" ? "" :
      action === "lock" ? " Students will see these marks immediately." :
        " These marks will be hidden from students again.";
    if (!confirm(`${action.toUpperCase()} ${code} for ${selected.length} students? ${action === "save" ? "Includes all edited rows, even hidden matches." : "Only matching students are affected."}${notice}`)) return;
    run(() =>
      api.post(base + "sheet/" + slot, {
        code,
        action,
        rows: selected.map((r) => ({ usn: r.usn, score: draft[r.usn] })),
      }),
    );
  }
  return (
    <Card
      title={data.name + " · " + data.kind}
      subtitle={
        canWrite
          ? "Enter ABSENT for a missed assessment or NOT_ENTERED to clear a score. Save all edits before continuing."
          : "Read-only sheet · " + state
      }
    >
      <div className={bar}>
        <select
          aria-label="Component"
          className={input}
          value={code}
          onChange={(e) => {
            if (count && !confirmDiscard()) return;
            warn("");
            sessionStorage.setItem("exam-component-" + slot, e.target.value);
            choose(e.target.value);
            set({});
          }}
        >
          {Object.entries(data.limits).map(([k, max]) => (
            <option key={k} value={k}>
              {k} / {max}
              {k === "MSE3" && !data.formula.mse3 ? " (excluded)" : ""}
            </option>
          ))}
        </select>
        <input
          className={input}
          type="search" aria-label="Search students" placeholder="Search name or USN"
          value={search}
          onChange={(e) => filter(e.target.value)}
        />
        <button
          className={secondary}
          onClick={() =>
            run(() => downloadFile(base + "template/" + slot, code + ".csv"))
          }
        >
          Template
        </button>
        {canWrite && !count && (
          <Upload
            run={run}
            path={"upload/" + slot + "/" + code}
            title={"Import " + code + " CSV / XLSX"}
          />
        )}
      </div>
      {canWrite && <div className="flex flex-wrap items-center gap-3 text-sm mb-3">
        <span>{rows.length} shown · {count} unsaved</span>
        <button className={secondary} onClick={() => {
          const missing = rows.filter(r=>draft[r.usn] === undefined && (!r.scores[code] || r.scores[code].status === "NOT_ENTERED") && !r.scores[code]?.locked);
          if (!missing.length) return warn("No blank unlocked marks in this view.");
          warn("");
          set({...draft,...Object.fromEntries(missing.map(r=>[r.usn,"ABSENT"]))});
        }}>Mark shown blanks absent</button>
        {count > 0 && <button className="underline" onClick={()=>{if(confirmDiscard()){set({});warn("");}}}>Discard edits</button>}
      </div>}
      {invalid.length > 0 && <p role="alert" className="text-rose-700">Use 0–{data.limits[code]} (up to four decimal places), ABSENT or NOT_ENTERED for {invalid.join(", ")}.</p>}
      {warning && <p role="alert">{warning}</p>}
      {stats && (
        <p className="bg-teal-50 p-3 text-sm rounded">
          Average {stats.average} · Highest {stats.highest} · Lowest{" "}
          {stats.lowest} · Below minimum {stats.below}
        </p>
      )}
      <div className="overflow-auto">
        <table className="entry-table text-left text-sm w-full">
          <thead>
            <tr>
              {["Student", code, "Status", "Final CIE", "Attendance"].map(
                (x) => (
                  <th className="p-2" key={x}>
                    {x}
                  </th>
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const entry = r.scores[code];
              return (
                <tr className="border-t border-slate-100" key={r.usn}>
                  <td className="p-2">
                    {r.name}
                    <br />
                    {r.usn}
                  </td>
                  <td>
                    <input
                      aria-invalid={invalid.includes(r.usn)}
                      aria-label={code + " " + r.usn}
                      className={input + " w-32"}
                      disabled={!canWrite || entry?.locked}
                      value={
                        draft[r.usn] ?? entry?.score ?? entry?.status ?? ""
                      }
                      onChange={(e) =>
                        {warn("");set({ ...draft, [r.usn]: e.target.value })}
                      }
                    />
                    {entry && entry.maximum !== data.limits[code] && (
                      <p>
                        Original / {entry.maximum}. Enter new score /{" "}
                        {data.limits[code]}.
                      </p>
                    )}
                  </td>
                  <td>
                    {entry?.locked ? "Locked · " : ""}
                    {code === "SEE"
                      ? "Scaled " + (r.see ?? "—")
                      : entry?.published
                        ? "Published"
                        : entry
                          ? (entry.locked && state === "Draft" ? "Visible to student" : state)
                          : "Pending"}
                  </td>
                  <td>
                    {r.cie ?? "Pending"} / {r.maximum}
                    {r.theory != null && (
                      <p>
                        {r.theory} + {r.breakdown.PBL}
                      </p>
                    )}
                  </td>
                  <td className="p-2">
                    {r.attendance ?? "—"} · {r.flag}
                    {r.approved
                      ? " · Approved"
                      : role === "HOD" &&
                        r.request &&
                        r.flag === "Warning" && (
                          <button
                            className={secondary}
                            onClick={() => {
                              const reason = prompt(
                                "HOD medical verification note",
                                r.request || "",
                              );
                              if (reason)
                                run(() =>
                                  api.post(
                                    base +
                                      "approve/" +
                                      slot +
                                      "/" +
                                      r.student_id,
                                    { reason },
                                  ),
                                );
                            }}
                          >
                            Approve condonation
                          </button>
                        )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {!rows.length && <p>No matching students.</p>}
      {canWrite && (
        <div className={bar}>
          <button
            className={button}
            disabled={!count || !!invalid.length}
            onClick={() => submit("save")}
          >
            Save changes
          </button>
          {["lock", "unlock"].map((action) => (
            <button
              key={action}
              disabled={!!Object.keys(draft).length}
              className={secondary + " capitalize"}
              onClick={() => submit(action)}
            >
              {action} {code}
            </button>
          ))}
        </div>
      )}
    </Card>
  );
}

export default function FacultyMarksEntry() {
  const { user } = useAuth();
  const manager = user.role === "ADMIN";
  const admin = manager || user.office === "EXAM_CELL";
  const [params] = useSearchParams();
  const [tab, open] = useState(
    user.office === "EXAM_CELL" && params.get("tab") === "review"
      ? "review"
      : "sheet",
  );
  const [dirty, onDirty] = useState(false);
  useUnsaved(dirty);
  const [classes, list] = useState([]);
  const [listing, setListing] = useState(true);
  const [fetching, setFetching] = useState(false);
  const [slot, select] = useState(0);
  const [data, show] = useState(null);
  const [feedback, tell] = useState("");
  const [busy, wait] = useState(false);
  const [revision, reload] = useState(0);
  useEffect(() => {
    api
      .get(base + "classes")
      .then(({ data }) => {
        list(data);
        select(
          (
            data.find(
              (t) =>
                t.semester === Number(params.get("semester")) &&
                t.section === params.get("section") &&
                t.branch === params.get("branch") && (!params.get("subject_id") || t.subject_id === Number(params.get("subject_id"))),
            ) || data[0]
          )?.id || 0,
        );
      })
      .catch((e) => tell(errorMessage(e, "Classes unavailable")))
      .finally(() => setListing(false));
  }, []);
  const path = tab === "settings" ? tab : slot ? tab + "/" + slot : "";
  useEffect(() => {
    let live = true;
    show(null);
    setFetching(Boolean(path));
    if (path)
      api
        .get(base + path)
        .then((r) => {
          if (live) show(r.data);
        })
        .catch((e) => {
          if (live) tell(errorMessage(e, "Unable to load records"));
        }).finally(() => { if (live) setFetching(false); });
    return () => {
      live = false;
    };
  }, [path, revision]);
  async function run(fn) {
    wait(true);
    tell("");
    try {
      const result = await fn();
      if (result) {
        tell(result.data.message);
        reload((x) => x + 1);
      }
    } catch (e) {
      tell(
        errorMessage(
          e,
          e instanceof SyntaxError ? "Check the JSON format" : "Action failed",
        ),
      );
    } finally {
      wait(false);
    }
  }
  return (
    <PageContainer>
      <fieldset disabled={busy} className="min-w-0">
        {admin && (
          <div className={bar}>
            {[
              ["sheet", manager ? "Cohort selection" : "SEE marks"],
              ...(!manager ? [["review", "Semester results"]] : []),
              ...(manager ? [["settings", "Rules & imports"]] : []),
            ].map(([id, name]) => (
              <button
                key={id}
                className={id === tab ? button : secondary}
                onClick={() => {
                  if (dirty && !confirmDiscard()) return;
                  open(id);
                  tell("");
                }}
              >
                {name}
              </button>
            ))}
          </div>
        )}
        {tab !== "settings" && (
          <div className={bar}>
            {slot ? (
              <select
                className={input}
                aria-label="Class"
                value={slot}
                onChange={(e) => {
                  if (dirty && !confirmDiscard()) return;
                  select(+e.target.value);
                  tell("");
                }}
              >
                {classes.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
            ) : (
              <p role="status">{listing ? "Loading classes…" : "No assigned classes available."}</p>
            )}
            {manager && slot > 0 && (
              <button
                className={secondary}
                onClick={() => {
                  run(async () => {
                    const { data: people } = await api.get(
                      "/services/promotion/" + slot,
                    );
                    if (!people.length) throw new Error("Empty cohort");
                    if (
                      confirm(
                        "Promote " +
                          people.length +
                          " students? " +
                          people.join(", "),
                      )
                    )
                      return api.post(base + "promote/" + slot);
                  });
                }}
              >
                Promote cohort
              </button>
            )}
          </div>
        )}
        {fetching && <p role="status">Loading records…</p>}
        {feedback && (
          <p role="status" className="rounded bg-slate-100 p-3 my-3 text-sm">
            {feedback}
          </p>
        )}
        {data && tab === "settings" && data.subjects && (
          <Settings data={data} run={run} />
        )}
        {dirty && <p role="status">Save or discard your marks before submitting the sheet.</p>}
        {data && tab === "sheet" && !manager && !dirty && (
          <ReviewActions
            role={user.office}
            review={data.review}
            slot={slot}
            run={run}
          />
        )}
        {slot > 0 && manager && tab === "sheet" && (
          <p>
            Manage enrolment here. Open Rules &amp; imports to configure course
            types. Only the Examination Cell can publish results.
          </p>
        )}
        {data && !manager && tab === "sheet" && data.rows && (
          <Sheet key={slot} data={data} onDirty={onDirty} run={run} slot={slot} />
        )}
        {data && tab === "review" && data.students && (
          <Review data={data} run={run} slot={slot} />
        )}
      </fieldset>
    </PageContainer>
  );
}

function ReviewActions({ role, review, slot, run }) {
  const state = review?.state || "Draft";
  const options =
    {
      FACULTY: { Draft: ["submit"] },
      HOD: { Submitted: ["approve", "return"] },
      EXAM_CELL: { Approved: ["lock", "return"], Locked: ["return"] },
    }[role]?.[state] || [];
  return (
    <div className="line review-actions">
      <strong>CIE · {state}</strong>
      <span>{review?.note}</span>
      {options.map((action) => (
        <button
          key={action}
          className={button}
          onClick={() => {
            const note =
              action === "return"
                ? prompt("Reason for returning to faculty")
                : "";
            if (action === "return" && !note) return;
            if (
              confirm(
                "Apply " +
                  action +
                  " to the entire saved CIE sheet? Unsaved changes will be lost.",
              )
            )
              run(() => api.post("/academic/review/" + slot, { action, note }));
          }}
        >
          {
            {
              submit: "Submit to HOD",
              approve: "Approve CIE",
              return: "Return to faculty",
              lock: "Lock and release CIE",
            }[action]
          }
        </button>
      ))}
    </div>
  );
}
