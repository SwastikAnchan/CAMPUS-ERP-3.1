import { useEffect, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { CalendarDays, ClipboardCheck, Clock, DoorOpen, GripVertical, MapPin, Pencil, Plus, Search, X } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "../context/AuthContext";
import api, { errorMessage } from "../services/api";
import PageContainer from "../components/layout/PageContainer";
import "./Labs.css";

const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const url = "/academic/labs";
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Kolkata" });
const plural = (number, noun) => `${number} ${noun}${number === 1 ? "" : "s"}`;

function Fields({ label, children, wide }) {
  return <label className={wide ? "labs-field labs-field-wide" : "labs-field"}><span>{label}</span>{children}</label>;
}

function LabDialog({ title, description, busy, onClose, children }) {
  return <Dialog.Root open onOpenChange={open => { if (!open && !busy) onClose(); }}>
    <Dialog.Portal>
      <Dialog.Overlay className="labs-overlay" />
      <Dialog.Content className="labs-dialog">
        <div className="labs-dialog-heading">
          <div>
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Description>{description}</Dialog.Description>
          </div>
          <Dialog.Close className="labs-button labs-icon" aria-label="Close dialog" disabled={busy}><X size={18} /></Dialog.Close>
        </div>
        {children}
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}

function Allocation({ data, edit, onClose, onSaved }) {
  const [day, setDay] = useState(edit.day || "Auto");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const courses = data.courses || [];
  const rooms = Object.entries(data.rooms || {}).sort(([left], [right]) => left.localeCompare(right, undefined, { numeric: true }));
  const staff = Object.entries(data.staff || {}).sort(([, left], [, right]) => left.localeCompare(right));

  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    const values = {
      slot: edit.id ? edit.slot : fields.slot,
      batch: edit.id ? edit.batch : fields.batch,
      room: fields.room,
      lead: fields.lead,
      assistant: fields.assistant,
      day: fields.day,
      start: fields.start || "09:00",
      period: fields.period || 1,
      ...(edit.id ? { id: edit.id } : {}),
    };
    if (values.lead === values.assistant) {
      setError("Choose two different instructors.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await api.post(url, values);
      toast.success(response.data.message || "Session saved");
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure, "Could not save this lab allocation."));
    } finally {
      setBusy(false);
    }
  }

  return <LabDialog title={edit.id ? "Edit lab session" : "Allocate a batch"}
    description="Choose a scheduled course, room, and two instructors for a two-hour session." busy={busy} onClose={onClose}>
    <form onSubmit={submit}>
      <div className="labs-dialog-body">
        <fieldset className="labs-fields" disabled={busy}>
          <Fields label="Scheduled course" wide>
            <select name="slot" required disabled={Boolean(edit.id)} defaultValue={edit.slot || ""}>
              <option value="">{edit.id ? edit.subject : "Select lab or IPCC course"}</option>
              {edit.id && !courses.some(course => course.id === edit.slot) && <option value={edit.slot}>{edit.subject}</option>}
              {courses.map(course => <option value={course.id} key={course.id}>{course.label}</option>)}
            </select>
          </Fields>
          <Fields label="Batch"><input name="batch" type="number" min="1" max="50" required disabled={Boolean(edit.id)} defaultValue={edit.batch || 1} /></Fields>
          <Fields label="Room"><select name="room" required defaultValue={edit.room || ""}>
            <option value="">Select a room</option>
            {rooms.map(([name, capacity]) => <option key={name} value={name}>{name} · {capacity} seats</option>)}
          </select></Fields>
          {["lead", "assistant"].map(key => <Fields label={key === "lead" ? "Lead instructor" : "Assistant instructor"} key={key}>
            <select name={key} required defaultValue={edit[key] || ""}><option value="">Select staff</option>
              {staff.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </Fields>)}
          <Fields label="Schedule day" wide><select name="day" value={day} onChange={event => setDay(event.target.value)}>
            <option value="Auto">First available slot (automatic)</option>
            {days.map(value => <option key={value}>{value}</option>)}
          </select></Fields>
          {day !== "Auto" && <>
            <Fields label="Start time"><input name="start" type="time" required defaultValue={edit.start || "09:00"} /></Fields>
            <Fields label="First period"><input name="period" type="number" min="1" max="15" required defaultValue={edit.period || 1} /></Fields>
          </>}
        </fieldset>
        {error && <p className="labs-error" role="alert">{error}</p>}
      </div>
      <div className="labs-dialog-footer">
        <Dialog.Close type="button" className="labs-button" disabled={busy}>Cancel</Dialog.Close>
        <button className="labs-button labs-primary" disabled={busy || !rooms.length || (!edit.id && !courses.length)}>{busy ? "Saving…" : "Check and save"}</button>
      </div>
    </form>
  </LabDialog>;
}

function RoomManager({ rooms, onSaved, onClose }) {
  const [name, setName] = useState("");
  const [capacity, setCapacity] = useState(40);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const list = Object.entries(rooms || {}).sort(([left], [right]) => left.localeCompare(right, undefined, { numeric: true }));

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/academic/rooms", { name: name.trim(), capacity });
      await onSaved();
      setName("");
      setCapacity(40);
      toast.success("Room saved");
    } catch (failure) {
      setError(errorMessage(failure, "Could not save this room."));
    } finally {
      setBusy(false);
    }
  }
  return <LabDialog title="Laboratory rooms" description="Register a room or select one below to change its seat capacity." busy={busy} onClose={onClose}>
    <div className="labs-dialog-body">
      <form onSubmit={submit} className="labs-room-form">
        <Fields label="Room name"><input name="name" required maxLength={80} value={name} onChange={event => setName(event.target.value)} /></Fields>
        <Fields label="Seats"><input name="capacity" type="number" min="1" max="500" required value={capacity} onChange={event => setCapacity(event.target.value)} /></Fields>
        <button className="labs-button labs-primary" disabled={busy || !name.trim()}>{busy ? "Saving…" : "Save room"}</button>
      </form>
      {error && <p className="labs-error" role="alert">{error}</p>}
      {list.length ? <ul className="labs-room-list">
        {list.map(([room, seats]) => <li key={room}>
          <span><strong>{room}</strong> <span className="labs-muted">· {seats} seats</span></span>
          <button type="button" className="labs-button" aria-label={`Edit ${room}`} disabled={busy} onClick={() => { setName(room); setCapacity(seats); }}>Edit</button>
        </li>)}
      </ul> : <p className="labs-muted">No rooms registered.</p>}
    </div>
  </LabDialog>;
}

function Attendance({ block, onClose }) {
  const [date, setDate] = useState("");
  const [roster, setRoster] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const marked = roster?.filter(student => student.status).length || 0;

  async function load(event) {
    event.preventDefault();
    setError("");
    setRoster(null);
    if (new Date(`${date}T12:00:00`).toLocaleDateString("en-US", { weekday: "long" }) !== block.day) {
      setError(`Choose a ${block.day} on or before today.`);
      return;
    }
    setBusy("load");
    try {
      setRoster((await api.get(`${url}/${block.id}`, { params: { day: date } })).data);
    } catch (failure) {
      setError(errorMessage(failure, "Could not load the batch roster."));
    } finally {
      setBusy("");
    }
  }

  async function save() {
    setError("");
    setBusy("save");
    try {
      const marks = Object.fromEntries(roster.map(student => [student.id, student.status]));
      const { data } = await api.post(`${url}/${block.id}`, { day: date, marks });
      toast.success(data.message || "Attendance saved");
      onClose();
    } catch (failure) {
      setError(errorMessage(failure, "Could not save attendance."));
    } finally {
      setBusy("");
    }
  }

  return <LabDialog title="Record attendance" description={`${block.subject} · Batch ${block.section}${block.batch} · ${block.day}`}
    busy={Boolean(busy)} onClose={onClose}>
    <div className="labs-dialog-body">
      <form onSubmit={load} className="labs-date-form">
        <Fields label="Session date"><input type="date" max={today()} required value={date} disabled={Boolean(busy)}
          onChange={event => { setDate(event.target.value); setRoster(null); setError(""); }} /></Fields>
        <button className="labs-button" disabled={Boolean(busy)}>{busy === "load" ? "Loading…" : "Load roster"}</button>
      </form>
      {error && <p role="alert" className="labs-error">{error}</p>}
      {roster?.length > 0 && <>
        <div className="labs-roster-bar">
          <strong aria-live="polite">{marked} of {roster.length} marked</strong>
          <button className="labs-button" type="button" disabled={Boolean(busy)}
            onClick={() => setRoster(students => students.map(student => ({ ...student, status: "PRESENT" })))}>Mark all present</button>
        </div>
        <ul className="labs-room-list">
          {roster.map(student => <li key={student.id}>
            <span><strong>{student.name}</strong><small>{student.usn}</small></span>
            <select aria-label={`Attendance for ${student.name}`} value={student.status || ""} disabled={Boolean(busy)}
              onChange={event => {
                const status = event.target.value;
                setRoster(students => students.map(person => person.id === student.id ? { ...person, status } : person));
              }}><option value="">Unmarked</option><option value="PRESENT">Present</option><option value="ABSENT">Absent</option></select>
          </li>)}
        </ul>
      </>}
      {roster?.length === 0 && <p className="labs-muted">This batch has no students.</p>}
    </div>
    <div className="labs-dialog-footer">
      <Dialog.Close className="labs-button" disabled={Boolean(busy)}>Close</Dialog.Close>
      <button className="labs-button labs-primary" disabled={Boolean(busy) || !roster?.length || marked !== roster.length} onClick={save}>
        {busy === "save" ? "Saving…" : "Save attendance (2 hours)"}
      </button>
    </div>
  </LabDialog>;
}

export default function Labs() {
  const { user } = useAuth();
  const office = user.office || user.role;
  const manager = ["ADMIN", "HOD"].includes(office);
  const teacher = office === "FACULTY";
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [day, setDay] = useState("all");
  const [search, setSearch] = useState("");
  const [modal, setModal] = useState(null);

  async function load() {
    setError("");
    try {
      setData((await api.get(url)).data);
    } catch (failure) {
      setError(errorMessage(failure, "Could not load the lab timetable."));
    }
  }

  useEffect(() => {
    setData(null);
    void load();
  }, [user.id, office]);

  const blocks = data?.blocks || [];
  const query = search.trim().toLowerCase();
  const filtered = blocks.filter(block =>
    [block.subject, block.code, block.room, `${block.section}${block.batch}`, ...block.instructors]
      .some(value => String(value ?? "").toLowerCase().includes(query))
  );
  const agenda = (day === "all" ? days : [day]).map(value => ({
    day: value,
    sessions: filtered.filter(block => block.day === value).sort((left, right) =>
      left.start.localeCompare(right.start) || left.subject.localeCompare(right.subject)),
  }));
  const count = agenda.reduce((total, item) => total + item.sessions.length, 0);

  function drop(event, destination) {
    const id = Number(event.dataTransfer.getData("application/campuserp-lab"));
    const block = blocks.find(item => item.id === id);
    if (manager && block && destination !== "all" && block.day !== destination) {
      event.preventDefault();
      setModal({ type: "allocate", block: { ...block, day: destination } });
    }
  }

  const close = () => setModal(null);
  return <PageContainer className="labs-page">
    <div className="labs-hero">
      <div><h1>Laboratory timetable</h1><p>View practical sessions by day, room and batch.</p></div>
      {manager && data && <div className="labs-actions">
        {office === "ADMIN" && <button className="labs-button" onClick={() => setModal({ type: "rooms" })}><DoorOpen size={16} /> Manage rooms</button>}
        <button className="labs-button labs-primary" onClick={() => setModal({ type: "allocate", block: {} })}><Plus size={17} /> Allocate batch</button>
      </div>}
    </div>
    {error && <div role="alert" className="labs-error labs-load-error"><span>{error}</span><button className="labs-button" onClick={load}>Try again</button></div>}
    {!data && !error && <p role="status" className="labs-panel labs-empty">Loading laboratory timetable…</p>}
    {data && <>
      <div className="labs-toolbar labs-panel">
        <div className="labs-days" role="group" aria-label="Filter sessions by day">
          {["all", ...days].map(value => <button key={value} type="button" aria-pressed={day === value} onClick={() => setDay(value)}
            className="labs-day" aria-label={value === "all" ? "All days" : value}
            onDragOver={event => { if (manager && value !== "all" && event.dataTransfer.types.includes("application/campuserp-lab")) event.preventDefault(); }}
            onDrop={event => drop(event, value)}>{value === "all" ? "All days" : value.slice(0, 3)}</button>)}
        </div>
        <label className="labs-search"><Search size={17} aria-hidden="true" />
          <input type="search" aria-label="Search sessions" placeholder="Search subject, room or batch" value={search} onChange={event => setSearch(event.target.value)} />
        </label>
      </div>

      {count > 0 ? <div className="labs-agenda">
        {agenda.filter(item => item.sessions.length).map(item => <section className="labs-panel" key={item.day} aria-label={item.day}
          onDragOver={event => { if (manager && event.dataTransfer.types.includes("application/campuserp-lab")) event.preventDefault(); }}
          onDrop={event => drop(event, item.day)}>
          <div className="labs-agenda-title"><h2>{item.day}</h2><span>{plural(item.sessions.length, "session")}</span></div>
          {item.sessions.map(block => <article key={block.id} className="labs-session"
            draggable={manager} onDragStart={event => { event.dataTransfer.setData("application/campuserp-lab", String(block.id)); event.dataTransfer.effectAllowed = "move"; }}>
            <div className="labs-time"><Clock size={16} aria-hidden="true" /><strong>{block.start}–{block.end}</strong></div>
            <div className="labs-subject"><h3>{block.subject}</h3><p>{[block.code, ...block.instructors.filter(Boolean)].filter(Boolean).join(" · ")}</p></div>
            <div className="labs-location"><span><MapPin size={16} aria-hidden="true" /> {block.room}</span>
              <small>Sem {block.semester} · Batch {block.section}{block.batch} · {plural(block.size, "student")}</small>
            </div>
            {manager && <div className="labs-row-action"><GripVertical size={17} aria-hidden="true" className="labs-grip" />
              <button className="labs-button" onClick={() => setModal({ type: "allocate", block })}><Pencil size={14} /> Edit</button></div>}
            {teacher && <button className="labs-button" onClick={() => setModal({ type: "attendance", block })}><ClipboardCheck size={16} /> Attendance</button>}
          </article>)}
        </section>)}
      </div> : <section className="labs-panel labs-empty">
        <CalendarDays size={26} aria-hidden="true" />
        <h2>{blocks.length ? "No matching sessions" : "No laboratory sessions scheduled"}</h2>
        {blocks.length > 0 && <button className="labs-button" onClick={() => { setDay("all"); setSearch(""); }}>Clear filters</button>}
      </section>}
    </>}
    {modal?.type === "allocate" && <Allocation data={data} edit={modal.block} onClose={close} onSaved={() => { close(); void load(); }} />}
    {modal?.type === "rooms" && <RoomManager rooms={data.rooms} onClose={close} onSaved={load} />}
    {modal?.type === "attendance" && <Attendance block={modal.block} onClose={close} />}
  </PageContainer>;
}
