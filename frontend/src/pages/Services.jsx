import React, { useEffect, useState } from "react";
import { useLocation, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import api, { downloadFile, errorMessage } from "../services/api";
import PageContainer from "../components/layout/PageContainer";
import Card from "../components/common/Card";

const dateText = (value) =>
  value
    ? new Date(value.slice(0, 10) + "T12:00:00").toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "";
function Pick({ name, items, onChange, label }) {
  return (
    <label>
      {label}
      <select required name={name} onChange={(e) => onChange?.(e.target.value)}>
        {items.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    </label>
  );
}
function Table({ rows }) {
  if (!rows.length) return <p>No records yet.</p>;
  const keys = Object.keys(rows[0]);
  return (
    <div className="overflow-auto">
      <table className="record-grid">
        <thead>
          <tr>
            {keys.map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {keys.map((x) => (
                <td data-label={x} key={x}>
                  {r[x] ?? "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function Services() {
  const { user, logout } = useAuth();
  const page = useLocation().pathname.slice(1);
  const student = user.role === "STUDENT";
  const [data, set] = useState(null),
    [error, fail] = useState(""),
    [message, notice] = useState(""),
    [busy, wait] = useState(false);
  const [kind, pick] = useState(""),
    [search, filter] = useState(""),
    [revision, refresh] = useState(0);
  const endpoint = ["sessions", "insights"].includes(page) ? page : "desk";
  useEffect(() => {
    let live = true;
    api
      .get("/services/" + endpoint)
      .then((r) => {
        if (live) set(r.data);
      })
      .catch((e) => {
        if (live) fail(errorMessage(e, "Could not load records."));
      });
    return () => {
      live = false;
    };
  }, [endpoint, revision]);
  async function run(fn, form) {
    wait(true);
    fail("");
    notice("");
    try {
      const response = await fn();
      if (response) {
        notice(response.data.message);
        form?.reset();
        pick("");
        refresh((n) => n + 1);
      }
    } catch (e) {
      fail(
        errorMessage(
          e,
          "Could not complete action. Check the selection and try again.",
        ),
      );
    } finally {
      wait(false);
    }
  }
  async function submitPDF(event, task) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = form.elements.file.files[0];
    if (!file || !/\.pdf$/i.test(file.name) || file.type !== "application/pdf")
      return fail("Choose a PDF document.");
    if (!file.size || file.size > 20 * 1024 * 1024)
      return fail("Choose a non-empty PDF up to 20 MB.");
    const data = new FormData(form);
    if (task.work.length && !confirm("Replace your submitted work with this PDF?")) return;
    await run(async () => {
      if (await file.slice(0,5).text() !== "%PDF-") { fail("The selected file is not a valid PDF."); return; }
      return api.post("/services/activities/" + task.id + "/submit", data,
        { headers: { "Content-Type": "multipart/form-data" } });
    }, form);
  }
  const send =
    (url, method = "post") =>
    (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const values = Object.fromEntries(new FormData(form));
      run(
        () => api.request({ method, url: "/services/" + url, data: values }),
        form,
      );
    };
  const pdf = (url, file) => () =>
    run(() => downloadFile("/services/" + url, file + ".pdf"));
  const matches = (row) =>
    JSON.stringify(row).toLowerCase().includes(search.toLowerCase());
  const documents = (data?.requests || []).filter(matches).filter(
    x => !x.mine && x.state === 'Approved' && ['Exam registration','Bonafide certificate'].includes(x.kind)
  );
  const calendar = page === "calendar";
  const activities =
    data?.activities
      ?.filter((x) =>
        calendar ? x.kind !== "Assignment" : x.kind === "Assignment",
      )
      .filter(matches) || [];
  const types =
    data?.types?.filter((x) =>
      calendar ? x !== "Assignment" : x === "Assignment",
    ) || [];
  const choice = kind || types[0];
  const current = kind || data?.request_types?.[0];
  return (
    <PageContainer className="desk">
      {error && (
        <p className="text-rose-800 bg-rose-50 p-3" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="text-emerald-800 bg-emerald-50 p-3" role="status">
          {message}
        </p>
      )}
      {!data && !error && <p>Loading records…</p>}
      {data && (
        <fieldset className="space-y-4 min-w-0" disabled={busy}>
          {page === "sessions" ? (
            <Card
              title="Active sessions"
              subtitle="Session times are shown in your local time zone."
            >
              {data.map((x) => (
                <div key={x.id} className="line">
                  <div>
                    <strong>
                      {x.current ? "This browser" : "Other session"}
                    </strong>
                    <p>
                      Signed in {new Date(x.created + "Z").toLocaleString()} ·
                      Expires {new Date(x.expires + "Z").toLocaleString()}
                    </p>
                  </div>
                  <button
                    onClick={() =>
                      x.current
                        ? logout()
                        : run(() => api.delete("/services/sessions/" + x.id))
                    }
                  >
                    Sign out
                  </button>
                </div>
              ))}
            </Card>
          ) : page === "insights" ? (
            <>
              {user.office === "SUPER_ADMIN" && (
                <Card
                  title="Staff permissions"
                  subtitle="Assign an office to an existing staff username. Default restores the original role."
                >
                  <form onSubmit={send("office", "put")}>
                    <label>
                      Username
                      <input name="username" required />
                    </label>
                    <Pick
                      name="name"
                      label="Office"
                      items={["HOD", "EXAM_CELL", "SUPER_ADMIN", "DEFAULT"]}
                    />
                    <button>Update permissions</button>
                  </form>
                </Card>
              )}
              {Object.entries(data).map(([title, rows]) => (
                <Card key={title} title={title}>
                  <Table rows={rows} />
                </Card>
              ))}
            </>
          ) : (
            <>
              <div className="line">
                <input
                  type="search"
                  placeholder="Search records"
                  aria-label="Search records"
                  value={search}
                  onChange={(e) => filter(e.target.value)}
                />
                {student && page==="services"&&<button onClick={pdf("id-card","Student-ID")}>Student ID card</button>}
                {student && page === "services" && (
                  <button onClick={pdf("transcript", "Transcript")}>
                    Download transcript
                  </button>
                )}
                {data.office === "EXAM_CELL" && (
                  <Link to="/examination/results">Open examinations →</Link>
                )}
              </div>
              {page === "services" ? (
                <>
                  {!student&&<Card title="Verify student ID"><form onSubmit={send("verify-card")}><label>Scanned QR text<input required name="code" maxLength={600}/></label><button>Verify card</button></form></Card>}
                  <Card title="New request">
                    <form onSubmit={send("requests")}>
                      <Pick
                        label="Service"
                        items={data.request_types}
                        name="kind"
                        onChange={pick}
                      />
                      {/leave|Substitution/.test(current) && (
                        <>
                          <label>
                            From
                            <input required type="date" name="start" />
                          </label>
                          <label>
                            Through
                            <input required type="date" name="end" />
                          </label>
                        </>
                      )}
                      <label className="wide">
                        Details
                        <textarea
                          name="detail"
                          required
                          minLength={3}
                          maxLength={1800}
                          placeholder="Include relevant dates, semester and subject codes."
                        />
                      </label>
                      <button>Submit request</button>
                    </form>
                  </Card>
                  <Card title="Requests and decisions">
                    {documents.length>0 && <button disabled={documents.length>50}
                      onClick={()=>run(()=>downloadFile('/services/documents?'+documents.map(x=>'ids='+x.id).join('&'),'documents.zip'))}>
                      {documents.length>50 ? 'Filter to 50 documents or fewer' : 'Download matching documents ('+documents.length+')'}
                    </button>}
                    {!data.requests.filter(matches).length && (
                      <p>No matching requests.</p>
                    )}
                    {data.requests.filter(matches).map((x) => (
                      <article key={x.id}>
                        <div className="line">
                          <strong>
                            #{x.id} · {x.kind} · {x.mine ? "You" : x.owner}
                          </strong>
                          <span>{x.state}</span>
                        </div>
                        <p>
                          {x.department}{" "}
                          {x.start &&
                            dateText(x.start) + " – " + dateText(x.end)}
                        </p>
                        <p>{x.detail}</p>
                        {x.response && (
                          <p className="mt-2 font-medium">{x.response}</p>
                        )}
                        {x.mine &&
                          x.state === "Approved" &&
                          [
                            "Exam registration",
                            "Bonafide certificate",
                          ].includes(x.kind) && (
                            <button
                              onClick={pdf("requests/" + x.id + "/pdf", x.kind)}
                            >
                              Download{" "}
                              {x.kind === "Exam registration"
                                ? "hall ticket"
                                : "certificate"}
                            </button>
                          )}
                        {!x.mine && x.state === "Pending" && (
                          <form onSubmit={send("requests/" + x.id, "patch")}>
                            <Pick
                              name="state"
                              label="Decision"
                              items={["Approved", "Rejected"]}
                            />
                            <label>
                              Official remarks
                              <input
                                name="response"
                                required
                                minLength={3}
                                maxLength={800}
                              />
                            </label>
                            <button>Confirm decision</button>
                          </form>
                        )}
                      </article>
                    ))}
                  </Card>
                </>
              ) : (
                <>
                  {types.length > 0 && (
                    <Card
                      title={
                        calendar ? "Add an event or lesson" : "New assignment"
                      }
                    >
                      <form onSubmit={send("activities")}>
                        <Pick
                          items={types}
                          name="kind"
                          label="Type"
                          onChange={pick}
                        />
                        {[
                          "Assignment",
                          "Lesson plan",
                          "Course coverage",
                        ].includes(choice) && (
                          <label>
                            Class
                            <select name="slot_id" required>
                              <option value="">Choose class</option>
                              {Object.entries(data.classes).map(
                                ([id, title]) => (
                                  <option value={id} key={id}>
                                    {title}
                                  </option>
                                ),
                              )}
                            </select>
                          </label>
                        )}
                        <label>
                          Title
                          <input
                            name="title"
                            required
                            minLength={2}
                            maxLength={160}
                          />
                        </label>
                        <label>
                          {calendar ? "Date" : "Due date"}
                          <input type="date" required name="day" />
                        </label>
                        {!calendar && (
                          <label>
                            Maximum marks
                            <input
                              type="number"
                              name="maximum"
                              min="1"
                              max="1000"
                              required
                            />
                          </label>
                        )}
                        <label className="wide">
                          Instructions
                          <textarea
                            required
                            name="detail"
                            minLength={2}
                            maxLength={2400}
                          />
                        </label>
                        <button>Publish</button>
                      </form>
                    </Card>
                  )}
                  {!activities.length && (
                    <Card title={calendar ? "Calendar" : "Assignments"}>
                      <p>No matching items.</p>
                    </Card>
                  )}
                  {activities.map((x) => (
                    <Card
                      key={x.id}
                      title={x.title}
                      subtitle={
                        x.scope + " · " + x.kind + " · " + dateText(x.day)
                      }
                    >
                      <p>{x.detail}</p>
                      {x.work.map((w) => (
                        <article key={w.id}>
                          <strong>
                            {student ? "Your submission" : w.name} ·{" "}
                            {w.grade ?? "Awaiting review"} / {x.maximum}
                          </strong>
                          {w.body && <p className="break-words">{w.has_pdf ? "Previous text submission · " : ""}{w.body}</p>}
                          {w.has_pdf && <button type="button" onClick={pdf("submissions/"+w.id+"/pdf","submission-"+w.id)}>Download PDF</button>}
                          <p>{w.feedback}</p>
                          {!student && (
                            <form onSubmit={send("submissions/" + w.id, "put")}>
                              <label>
                                Marks
                                <input
                                  type="number"
                                  name="grade"
                                  required
                                  min="0"
                                  max={x.maximum}
                                  defaultValue={w.grade}
                                />
                              </label>
                              <label>
                                Feedback
                                <input
                                  required
                                  name="feedback"
                                  minLength={2}
                                  defaultValue={w.feedback}
                                />
                              </label>
                              <button>Save grade</button>
                            </form>
                          )}
                        </article>
                      ))}
                      {student && !calendar && x.work[0]?.grade == null && (
                        x.closed ? <p>Deadline passed</p> :
                        <form onSubmit={e => submitPDF(e, x)}>
                          <label className="wide">
                            PDF up to 20 MB · Due {dateText(x.day)} by 11:59 pm IST
                            <input type="file" name="file" accept=".pdf,application/pdf" required />
                          </label>
                          <button>{x.work.length ? "Replace submission" : "Submit PDF"}</button>
                        </form>
                      )}
                    </Card>
                  ))}
                </>
              )}
            </>
          )}
        </fieldset>
      )}
    </PageContainer>
  );
}
