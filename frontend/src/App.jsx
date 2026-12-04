import { useEffect, useState } from "react";
import "./styles.css";

const sentiments = ["positive", "negative", "neutral"];

function summarize(rows, field) {
  const groups = new Map();
  for (const row of rows) {
    const name = row[field];
    const group = groups.get(name) ?? { name, total: 0, positive: 0, negative: 0, neutral: 0 };
    group.total += row.count;
    group[row.sentiment] += row.count;
    groups.set(name, group);
  }
  return [...groups.values()].sort((a, b) => b.total - a.total || a.name.localeCompare(b.name));
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("The review service is unavailable. Try again shortly.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? "The request failed.");
  return data;
}

function Counts({ group }) {
  return (
    <div className="counts">
      <strong>{group.total} reviews</strong>
      <div className="split" aria-hidden="true">
        {sentiments.map((sentiment) => (
          <span key={sentiment} className={sentiment} style={{ flexGrow: group[sentiment] }} />
        ))}
      </div>
      <div className="legend">
        {sentiments.map((key) => <span key={key}>{group[key]} {key}</span>)}
      </div>
    </div>
  );
}

export default function App() {
  const [city, setCity] = useState("");
  const [theme, setTheme] = useState("");
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [uploadMessage, setUploadMessage] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function load() {
      try {
        const params = new URLSearchParams({ city, theme });
        const result = await api(`/api/dashboard?${params}`, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setData(result);
        setLoadError("");
        if (result.statuses.some((status) => ["pending", "processing"].includes(status))) {
          timer = setTimeout(load, 2500);
        }
      } catch (error) {
        if (!controller.signal.aborted) setLoadError(error.message);
      }
    }
    setData(null);
    setLoadError("");
    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [city, theme, refresh]);

  async function upload(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setUploading(true);
    setUploadMessage(null);
    try {
      const result = await api("/api/import", { method: "POST", body: new FormData(form) });
      setUploadMessage({ text: `Imported ${result.imported} reviews.` });
      form.reset();
      setRefresh((value) => value + 1);
    } catch (error) {
      setUploadMessage({ text: error.message, error: true });
    } finally {
      setUploading(false);
    }
  }

  const themes = summarize(data?.counts ?? [], "theme");
  const children = summarize(data?.counts.filter((row) => row.theme === theme) ?? [], "sub_theme");
  const processing = data?.statuses.some((status) => ["pending", "processing"].includes(status));
  const peak = Math.max(1, ...(data?.trend.map((month) => month.count) ?? []));

  return (
    <main>
      <header>
        <div className="brand">Zesto</div>
        <h1>Review insights</h1>
        <p>See what customers are talking about and read the reviews behind each theme.</p>
      </header>
      <section className="panel toolbar" aria-label="Import and filter">
        <form onSubmit={upload}>
          <label htmlFor="review-file">Review CSV</label>
          <div className="controls">
            <input id="review-file" name="file" type="file" accept=".csv,text/csv" required />
            <button disabled={uploading}>{uploading ? "Uploading…" : "Import CSV"}</button>
          </div>
        </form>
        <label>City
          <select value={city} onChange={(event) => { setCity(event.target.value); setTheme(""); }}>
            <option value="">All cities</option>
            {[...new Set([...(data?.cities ?? []), ...(city ? [city] : [])])].map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
      </section>

      {uploadMessage && <p className={uploadMessage.error ? "notice error" : "notice"} role="status">{uploadMessage.text}</p>}
      {loadError && <p className="notice error" role="alert">
        {loadError} <button onClick={() => setRefresh((value) => value + 1)}>Retry</button>
      </p>}
      {!data && !loadError && <p className="notice" role="status">Loading review insights…</p>}
      {data && !data.llm_configured && <p className="notice" role="status">
        No LLM key configured. Add OPENAI_API_KEY to .env and recreate the Compose services to analyze uploaded reviews.
      </p>}
      {processing && <p className="notice" role="status">Analyzing uploaded reviews…</p>}
      {data?.statuses.includes("failed") && <p className="notice error" role="alert">
        Analysis failed for an upload. Check the worker logs and your provider settings.
      </p>}
      {data && <div className="dashboard">
        <section className="panel">
          <h2>Themes</h2>
          <p className="muted">{data.total} analyzed reviews{city && ` in ${city}`}. A review can appear in multiple themes.</p>
          {!themes.length && <p className="muted">{data.total ? "No substantive themes in these reviews." : "No analyzed reviews yet."}</p>}
          <div className="themes">
            {themes.map((group) => (
              <button className="theme" key={group.name} aria-pressed={group.name === theme}
                onClick={() => setTheme(group.name === theme ? "" : group.name)}>
                <span className="theme-name">{group.name}</span>
                <Counts group={group} />
              </button>
            ))}
          </div>
          {theme && <section aria-label="Sub-themes">
            <h3>Sub-themes</h3>
            {children.map((group) => <div className="sub-theme" key={group.name}>
              <strong>{group.name}</strong><Counts group={group} />
            </div>)}
          </section>}
        </section>
        <div className="details">
          <section className="panel">
            <h2>Monthly complaints</h2>
            <p className="muted">Reviews with at least one negative label{theme ? ` in ${theme}` : ""}. Months with no complaints are omitted.</p>
            {data.trend.length === 0 && <p className="muted">No complaints to chart.</p>}
            {data.trend.map(({ month, count }) => <div className="month" key={month}>
              <span>{new Date(`${month}T00:00:00`).toLocaleDateString("en", { month: "short", year: "numeric" })}</span>
              <div className="track"><div style={{ width: `${100 * count / peak}%` }} /></div>
              <strong>{count}</strong>
            </div>)}
          </section>
          <section className="panel">
            <h2>{theme ? `${theme} reviews` : "Review details"}</h2>
            {!theme && <p className="muted">Select a theme to read its reviews and see its sub-themes.</p>}
            {theme && !data.evidence.length && <p className="muted">No matching reviews.</p>}
            {data.evidence.map((review) => <article key={review.review__review_id}>
              <div className="review-meta">
                <span>{review.review__city} · {review.review__date} · {review.review__rating}/5</span>
                <span className={`pill ${review.sentiment}`}>{review.sentiment}</span>
              </div>
              <p>{review.review__review_text}</p>
              <small>{review.sub_theme} · {review.review__review_id}</small>
            </article>)}
          </section>
        </div>
      </div>}
    </main>
  );
}
