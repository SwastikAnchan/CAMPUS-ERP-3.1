import React, { useState } from "react";
import api, { errorMessage } from "../../services/api";
import Card from "./Card";

export default function BatchTools({ directory, refresh }) {
  const [status, set] = useState(""),
    [busy, wait] = useState(false);
  const [rates, setRates] = useState(() => {
    try {
      const r = JSON.parse(localStorage.getItem("campus-tuition") || "[]");
      return Array.isArray(r) ? r.filter(x=>x && typeof x.label==="string" && Number.isInteger(x.amount)) : [];
    } catch { return []; }
  });
  function remember(next) {
    try {
      localStorage.setItem("campus-tuition",JSON.stringify(next));
      setRates(next);
    } catch { set("This browser does not allow storing templates."); }
  }
  function storeRate(form) {
    const amount = form.elements.fee.valueAsNumber;
    if (!form.elements.fee.reportValidity() || !amount) return set("Enter a positive tuition amount.");
    const label = prompt("Template name (stored only in this browser, no student details)")?.trim();
    if (!label || label.length>55) return set("Use 1 to 55 characters for the template name.");
    if (rates.some(r=>r.label===label) && !confirm("Update this tuition template?")) return;
    remember([...rates.filter(r=>r.label!==label), {label,amount}]);
  }
  async function save(e, type) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    wait(true);
    set("");
    try {
      if (type === "schedule") body.content = await body.content.text();
      const url = "/services/" + type;
      const { data } = await api.post(url, body);
      const summary =
        type === "schedule"
          ? data.message
          : data.year +
            " · " +
            data.ids.length +
            " students · " +
            data.names.join(", ") +
            (Number(body.fee) ? " · New fee ₹" + body.fee + " each" : "");
      if (!confirm(summary + "\nApply these changes?")) return;
      const saved = await api.post(url, { ...body, confirm: data.ids || true });
      set(saved.data.message);
      form.reset();
      try {
        await refresh();
      } catch {
        set("Saved. Refresh to update the directory.");
      }
    } catch (err) {
      set(errorMessage(err, "Could not process request."));
    } finally {
      wait(false);
    }
  }
  return (
    <fieldset disabled={busy} className="desk space-y-4 min-w-0">
      {status && (
        <p role="status" className="bg-blue-50 p-3">
          {status}
        </p>
      )}
      <Card
        title="Academic year and admission batch"
        subtitle="Register a class for the selected year. The preview lists all active students matching this intake. Existing fee statements are skipped."
      >
        <form onSubmit={(e) => save(e, "batch")}>
          <label>
            Department
            <select required name="branch">
              <option value="">Select department</option>
              {directory.branches?.map((b) => (
                <option key={b}>{b}</option>
              ))}
            </select>
          </label>
          <label>
            Admission year
            <input
              name="admission_year"
              type="number"
              min="1990"
              max="2100"
              required
            />
          </label>
          <label>
            Academic start year
            <input name="year" type="number" min="1990" max="2100" required />
          </label>
          <label>
            Semester
            <input name="semester" required type="number" min="1" max="12" />
          </label>
          <label>
            Section
            <input required name="section" maxLength="1" pattern="[A-Za-z]" />
          </label>
          <label>
            Tuition per student (₹, 0 to skip)
            <input type="number" min="0" max="10000000" name="fee" defaultValue="0" required />
          </label>
          <button type="button" onClick={e=>storeRate(e.currentTarget.form)}>Save tuition template locally</button>
          {rates.map(r=><div key={r.label} className="line">
            <button type="button" onClick={e=>{e.currentTarget.form.elements.fee.value=r.amount;}}>{r.label} · ₹{r.amount}</button>
            <button type="button" onClick={()=>remember(rates.filter(t=>t.label!==r.label))}>Remove</button>
          </div>)}
          <button>Preview registration</button>
        </form>
      </Card>
      <Card
        title="Import timetable"
        subtitle="Use catalog subject codes and employee IDs. Up to 300 rows per CSV."
      >
        <a
          download="timetable.csv"
          href="data:text/csv,employee_id,subject_code,section,day,period,start,end,room%0A"
        >
          Download CSV template
        </a>
        <form onSubmit={(e) => save(e, "schedule")}>
          <label>
            Timetable CSV
            <input type="file" name="content" accept=".csv" required />
          </label>
          <button>Validate timetable</button>
        </form>
      </Card>
    </fieldset>
  );
}
