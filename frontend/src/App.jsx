import { useEffect, useState } from "react";

const API_BASE = "http://127.0.0.1:8001/api";
const THEME_STORAGE_KEY = "dtr-theme";
const DEFAULT_FORM = {
  work_date: "",
  time_in: "08:00",
  time_out: "17:00",
  accredited_hours: "2",
  notes: "",
};

function formatHours(value) {
  const number = Number(value || 0);
  return number.toFixed(2);
}

function SummaryCard({ label, value, helper, accent }) {
  return (
    <div className={`summary-card ${accent ? `summary-card--${accent}` : ""}`}>
      <p>{label}</p>
      <strong>{value}</strong>
      <span>{helper}</span>
    </div>
  );
}

function ResultsView({ entries, weekly, totals, onBack }) {
  return (
    <div className="page-shell">
      <section className="results-hero panel">
        <div>
          <span className="eyebrow">Calculation Results</span>
          <h1>Imported records and computed totals.</h1>
          <p>
            Review the credited hours, weekly totals, and per-day variance after import.
          </p>
        </div>
        <button className="primary-button" onClick={onBack} type="button">
          Back To Entry Page
        </button>
      </section>

      <section className="summary-grid">
        <SummaryCard
          label="Days Logged"
          value={totals.days}
          helper="Imported or saved records"
        />
        <SummaryCard
          label="Worked Hours"
          value={formatHours(totals.worked_hours)}
          helper="Actual rendered hours"
        />
        <SummaryCard
          label="Credited Hours"
          value={formatHours(totals.credited_hours)}
          helper="Capped to 10 hours per day"
          accent="good"
        />
        <SummaryCard
          label="Variance"
          value={formatHours(totals.variance_hours)}
          helper={`Against target ${formatHours(totals.target_hours)} hrs`}
          accent={totals.variance_hours < 0 ? "warn" : "good"}
        />
      </section>

      <section className="results-grid">
        <section className="panel">
          <div className="panel-heading">
            <h2>Weekly Summary</h2>
          </div>
          <div className="weekly-list">
            {weekly.length === 0 ? (
              <p className="empty-copy">No weekly totals yet.</p>
            ) : (
              weekly.map((item) => (
                <div key={item.week} className="weekly-card">
                  <strong>{item.week}</strong>
                  <span>{item.days} day(s)</span>
                  <p>
                    Credited {formatHours(item.credited_hours)} / Target{" "}
                    {formatHours(item.target_hours)}
                  </p>
                  <small>Variance {formatHours(item.variance_hours)} hours</small>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <h2>Daily Results</h2>
          </div>
          {entries.length === 0 ? (
            <p className="empty-copy">No DTR entries yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Time In</th>
                    <th>Time Out</th>
                    <th>Worked</th>
                    <th>Accredited</th>
                    <th>Credited</th>
                    <th>Target</th>
                    <th>Variance</th>
                    <th>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((entry) => (
                    <tr key={entry.id}>
                      <td>{entry.work_date}</td>
                      <td>{entry.time_in}</td>
                      <td>{entry.time_out}</td>
                      <td>{formatHours(entry.worked_hours)}</td>
                      <td>{formatHours(entry.accredited_hours)}</td>
                      <td>{formatHours(entry.credited_hours)}</td>
                      <td>{formatHours(entry.target_hours)}</td>
                      <td>{formatHours(entry.variance_hours)}</td>
                      <td>{entry.notes || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </section>
    </div>
  );
}

function App() {
  const [entries, setEntries] = useState([]);
  const [weekly, setWeekly] = useState([]);
  const [totals, setTotals] = useState({
    days: 0,
    worked_hours: 0,
    credited_hours: 0,
    target_hours: 0,
    variance_hours: 0,
  });
  const [form, setForm] = useState(DEFAULT_FORM);
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const [defaultImportAccredited, setDefaultImportAccredited] = useState("2");
  const [importMessage, setImportMessage] = useState("");
  const [currentView, setCurrentView] = useState("workspace");
  const [theme, setTheme] = useState(() => {
    return window.localStorage.getItem(THEME_STORAGE_KEY) || "light";
  });

  async function loadEntries() {
    setLoading(true);
    setError("");

    try {
      const response = await fetch(`${API_BASE}/entries/`);
      if (!response.ok) {
        throw new Error("Unable to load DTR records.");
      }

      const data = await response.json();
      setEntries(data.entries);
      setWeekly(data.weekly);
      setTotals(data.totals);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadEntries();
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function resetForm() {
    setForm(DEFAULT_FORM);
    setEditingId(null);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setImportMessage("");

    const method = editingId ? "PUT" : "POST";
    const url = editingId
      ? `${API_BASE}/entries/${editingId}/`
      : `${API_BASE}/entries/`;

    try {
      const response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          accredited_hours: Number(form.accredited_hours),
        }),
      });

      if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || "Unable to save the record.");
      }

      resetForm();
      await loadEntries();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  function handleEdit(entry) {
    setEditingId(entry.id);
    setForm({
      work_date: entry.work_date,
      time_in: entry.time_in,
      time_out: entry.time_out,
      accredited_hours: String(entry.accredited_hours),
      notes: entry.notes || "",
    });
  }

  async function handleDelete(entryId) {
    const confirmed = window.confirm("Delete this DTR record?");
    if (!confirmed) {
      return;
    }

    try {
      const response = await fetch(`${API_BASE}/entries/${entryId}/`, {
        method: "DELETE",
      });
      if (!response.ok) {
        throw new Error("Unable to delete the record.");
      }
      await loadEntries();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleImport(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const formData = new FormData(formElement);
    const selectedFile = formData.get("file");

    if (!(selectedFile instanceof File) || selectedFile.size === 0) {
      setError("Choose a file to import.");
      return;
    }

    setImporting(true);
    setError("");
    setImportMessage("");

    try {
      formData.set("default_accredited_hours", defaultImportAccredited);

      const response = await fetch(`${API_BASE}/import/`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || "Unable to import the file.");
      }

      const data = await response.json();
      setEntries(data.entries);
      setWeekly(data.weekly);
      setTotals(data.totals);
      formElement.reset();
      setCurrentView("results");

      const summary = [`Imported ${data.imported_count} row(s).`];
      if (data.error_count > 0) {
        summary.push(`${data.error_count} row(s) had errors.`);
      }
      if (data.errors.length > 0) {
        summary.push(data.errors.join(" "));
      }
      setImportMessage(summary.join(" "));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setImporting(false);
    }
  }

  if (currentView === "results") {
    return (
      <ResultsView
        entries={entries}
        weekly={weekly}
        totals={totals}
        onBack={() => setCurrentView("workspace")}
      />
    );
  }

  return (
    <div className="page-shell">
      <section className="hero">
        <div>
          <span className="eyebrow">Government DTR Calculator</span>
          <h1>Track time in, time out, accredited hours, and weekly totals.</h1>
          <p>
            Standard work is 8 hours per day. Accredited time is configurable
            per entry, so you can record a normal 10-hour credit day or reduce
            it when a late day should only count as rendered hours.
          </p>
        </div>
        <div className="hero-rule">
          <button
            className="theme-toggle"
            onClick={() => setTheme((current) => (current === "light" ? "dark" : "light"))}
            type="button"
          >
            {theme === "light" ? "Switch To Dark" : "Switch To Light"}
          </button>
          <button
            className="theme-toggle secondary-toggle"
            onClick={() => setCurrentView("results")}
            type="button"
          >
            View Results
          </button>
          <p>Default setup</p>
          <strong>8 regular + 2 accredited = 10/day</strong>
          <span>4 work days x 10 hours = 40 credited hours per week</span>
        </div>
      </section>

      <section className="summary-grid">
        <SummaryCard
          label="Days Logged"
          value={totals.days}
          helper="Recorded work dates"
        />
        <SummaryCard
          label="Worked Hours"
          value={formatHours(totals.worked_hours)}
          helper="Actual rendered hours"
        />
        <SummaryCard
          label="Credited Hours"
          value={formatHours(totals.credited_hours)}
          helper="Worked + accredited"
          accent="good"
        />
        <SummaryCard
          label="Variance"
          value={formatHours(totals.variance_hours)}
          helper={`Against target ${formatHours(totals.target_hours)} hrs`}
          accent={totals.variance_hours < 0 ? "warn" : "good"}
        />
      </section>

      <section className="content-grid">
        <div className="panel">
          <div className="panel-heading">
            <h2>{editingId ? "Edit Record" : "New Record"}</h2>
            {editingId ? (
              <button className="ghost-button" onClick={resetForm} type="button">
                Cancel Edit
              </button>
            ) : null}
          </div>

          <form className="entry-form" onSubmit={handleSubmit}>
            <label>
              Date
              <input
                name="work_date"
                type="date"
                value={form.work_date}
                onChange={handleChange}
                required
              />
            </label>

            <div className="time-grid">
              <label>
                Time In
                <input
                  name="time_in"
                  type="time"
                  value={form.time_in}
                  onChange={handleChange}
                  required
                />
              </label>
              <label>
                Time Out
                <input
                  name="time_out"
                  type="time"
                  value={form.time_out}
                  onChange={handleChange}
                  required
                />
              </label>
            </div>

            <label>
              Accredited Hours
              <input
                name="accredited_hours"
                type="number"
                min="0"
                step="0.25"
                value={form.accredited_hours}
                onChange={handleChange}
                required
              />
            </label>

            <label>
              Notes
              <textarea
                name="notes"
                rows="3"
                value={form.notes}
                onChange={handleChange}
                placeholder="Optional remarks for late days or adjustments"
              />
            </label>

            <button className="primary-button" disabled={saving} type="submit">
              {saving ? "Saving..." : editingId ? "Update Record" : "Save Record"}
            </button>
          </form>

          {error ? <p className="error-box">{error}</p> : null}
        </div>

        <div className="panel">
          <div className="panel-heading">
            <h2>Import File</h2>
          </div>

          <form className="entry-form" onSubmit={handleImport}>
            <label>
              Upload DTR File
              <input accept=".xlsx,.csv,.txt" name="file" type="file" />
            </label>

            <label>
              Default Accredited Hours for Imported Rows
              <input
                min="0"
                onChange={(event) => setDefaultImportAccredited(event.target.value)}
                step="0.25"
                type="number"
                value={defaultImportAccredited}
              />
            </label>

            <div className="import-help">
              <strong>Accepted columns</strong>
              <span>
                Use headers like <code>date</code>, <code>time_in</code>, <code>time_out</code>,{" "}
                <code>accredited_hours</code>, and <code>notes</code>.
              </span>
              <span>
                Plain text can be comma-separated or tab-separated. Existing dates are updated
                automatically.
              </span>
            </div>

            <button className="primary-button" disabled={importing} type="submit">
              {importing ? "Importing..." : "Import and Calculate"}
            </button>
          </form>

          {importMessage ? <p className="success-box">{importMessage}</p> : null}
        </div>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>Weekly Summary</h2>
        </div>
        <div className="weekly-list">
          {weekly.length === 0 ? (
            <p className="empty-copy">No weekly totals yet.</p>
          ) : (
            weekly.map((item) => (
              <div key={item.week} className="weekly-card">
                <strong>{item.week}</strong>
                <span>{item.days} day(s)</span>
                <p>
                  Credited {formatHours(item.credited_hours)} / Target{" "}
                  {formatHours(item.target_hours)}
                </p>
                <small>Variance {formatHours(item.variance_hours)} hours</small>
              </div>
            ))
          )}
        </div>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>History</h2>
        </div>
        {loading ? (
          <p className="empty-copy">Loading records...</p>
        ) : entries.length === 0 ? (
          <p className="empty-copy">No DTR entries yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Time In</th>
                  <th>Time Out</th>
                  <th>Worked</th>
                  <th>Accredited</th>
                  <th>Credited</th>
                  <th>Target</th>
                  <th>Variance</th>
                  <th>Notes</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.id}>
                    <td>{entry.work_date}</td>
                    <td>{entry.time_in}</td>
                    <td>{entry.time_out}</td>
                    <td>{formatHours(entry.worked_hours)}</td>
                    <td>{formatHours(entry.accredited_hours)}</td>
                    <td>{formatHours(entry.credited_hours)}</td>
                    <td>{formatHours(entry.target_hours)}</td>
                    <td>{formatHours(entry.variance_hours)}</td>
                    <td>{entry.notes || "-"}</td>
                    <td className="actions">
                      <button
                        className="ghost-button"
                        onClick={() => handleEdit(entry)}
                        type="button"
                      >
                        Edit
                      </button>
                      <button
                        className="danger-button"
                        onClick={() => handleDelete(entry.id)}
                        type="button"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default App;
