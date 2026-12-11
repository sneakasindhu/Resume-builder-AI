import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowDownToLine,
  Check,
  ChevronDown,
  Clipboard,
  FileCode2,
  FileJson2,
  FileText,
  GraduationCap,
  LayoutTemplate,
  LoaderCircle,
  Plus,
  Sparkles,
  Trash2,
  UserRound,
  WandSparkles,
  BriefcaseBusiness,
} from "lucide-react";
import { createResumeHtml } from "./resumeHtml.js";

const TABS = [
  { id: "profile", label: "Profile", icon: UserRound },
  { id: "resume", label: "Resume details", icon: FileText },
  { id: "match", label: "Job match", icon: Sparkles },
  { id: "json", label: "JSON data", icon: FileJson2 },
];

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status}).`);
  return payload;
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function SectionTitle({ children, count }) {
  return (
    <div className="editor-section-title">
      <h3>{children}</h3>
      {count != null && <span className="item-count">{count}</span>}
    </div>
  );
}

function Field({ label, value, onChange, placeholder, type = "text", help, autoComplete }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <input
        type={type}
        value={value ?? ""}
        placeholder={placeholder}
        autoComplete={autoComplete}
        onChange={(event) => onChange(event.target.value)}
      />
      {help && <span className="field-help">{help}</span>}
    </label>
  );
}

function TextAreaField({ label, value, onChange, placeholder, rows = 4, help }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <textarea
        value={value ?? ""}
        placeholder={placeholder}
        rows={rows}
        onChange={(event) => onChange(event.target.value)}
      />
      {help && <span className="field-help">{help}</span>}
    </label>
  );
}

function EditorCard({ title, onRemove, children }) {
  return (
    <article className="editor-card">
      <div className="editor-card-heading">
        <h4>{title}</h4>
        {onRemove && (
          <button type="button" className="icon-button danger" title={`Remove ${title}`} onClick={onRemove}>
            <Trash2 size={15} />
          </button>
        )}
      </div>
      {children}
    </article>
  );
}

function ResumePage({ resume }) {
  const candidate = resume.candidate;
  const contacts = [
    candidate.location,
    candidate.phone,
    candidate.email,
    candidate.linkedin ? `LinkedIn: ${candidate.linkedin}` : "",
    candidate.github ? `GitHub: ${candidate.github}` : "",
  ].filter(Boolean);
  const skills = resume.skills.filter((group) => group.items.length);
  const projects = resume.projects.filter((project) => project.name || project.summary);
  const internships = resume.internships.filter(
    (item) => item.company || item.role || item.duration || item.responsibilities,
  );
  const education = resume.education.filter(
    (item) => item.institution || item.degree || item.specialization,
  );

  return (
    <article className="resume-page" aria-label="Live resume preview">
      <header className="resume-header">
        <h1>{candidate.name || "Your Name"}</h1>
        {candidate.headline && <p className="resume-headline">{candidate.headline.toUpperCase()}</p>}
        {contacts.length > 0 && <p className="resume-contact">{contacts.join("  |  ")}</p>}
      </header>

      {resume.professional_summary && (
        <section className="resume-section">
          <h2>Professional Summary</h2>
          <p>{resume.professional_summary}</p>
        </section>
      )}
      {skills.length > 0 && (
        <section className="resume-section">
          <h2>Technical Skills</h2>
          {skills.map((group) => (
            <p className="resume-skill" key={group.id}>
              <strong>{group.category}: </strong>
              {group.items.join(", ")}
            </p>
          ))}
        </section>
      )}
      {projects.length > 0 && (
        <section className="resume-section">
          <h2>Projects</h2>
          {projects.map((project) => (
            <p className="resume-project" key={project.id}>
              <strong>{project.name}</strong>
              {project.name && project.summary ? " — " : ""}
              {project.summary}
            </p>
          ))}
        </section>
      )}
      {internships.length > 0 && (
        <section className="resume-section">
          <h2>Internship</h2>
          {internships.map((item) => (
            <p key={item.id}>
              <strong>{item.company}</strong>
              {item.company && item.role ? " | " : ""}
              {item.role}
              {item.duration ? ` | ${item.duration}` : ""}
              {item.responsibilities && <><br />{item.responsibilities}</>}
            </p>
          ))}
        </section>
      )}
      {education.length > 0 && (
        <section className="resume-section">
          <h2>Education</h2>
          {education.map((item) => {
            const qualification = [item.degree, item.specialization].filter(Boolean).join(" — ");
            const detail = [
              item.institution,
              item.score,
              item.expected_graduation_year ? `Expected Graduation: ${item.expected_graduation_year}` : "",
            ].filter(Boolean);
            return (
              <p key={item.id}>
                {qualification && <strong>{qualification}</strong>}
                {detail.length > 0 && <>{qualification && <br />}{detail.join(" | ")}</>}
              </p>
            );
          })}
        </section>
      )}
    </article>
  );
}

function ProfileEditor({ resume, updateCandidate }) {
  const candidate = resume.candidate;
  const set = (key) => (value) => updateCandidate(key, value);

  return (
    <div className="editor-body">
      <SectionTitle>Contact information</SectionTitle>
      <p className="section-description">These details appear at the top of your resume.</p>
      <div className="field-grid">
        <Field label="Full name" value={candidate.name} onChange={set("name")} autoComplete="name" />
        <Field label="Resume headline" value={candidate.headline} onChange={set("headline")} placeholder="ASPIRING PYTHON DEVELOPER" />
        <Field label="Target job title" value={candidate.target_job_title} onChange={set("target_job_title")} placeholder="Python Developer" />
        <Field label="Location" value={candidate.location} onChange={set("location")} placeholder="City, Country" autoComplete="address-level2" />
        <Field label="Phone" value={candidate.phone} onChange={set("phone")} type="tel" autoComplete="tel" />
        <Field label="Email" value={candidate.email} onChange={set("email")} type="email" autoComplete="email" />
        <Field label="LinkedIn URL" value={candidate.linkedin} onChange={set("linkedin")} placeholder="https://linkedin.com/in/..." />
        <Field label="GitHub URL" value={candidate.github} onChange={set("github")} placeholder="https://github.com/..." />
      </div>
      <div className="privacy-note">
        <Check size={16} />
        <span>Your resume stays on this device unless you choose to send it to an AI provider.</span>
      </div>
    </div>
  );
}

function ResumeEditor({ resume, setResume }) {
  const updateSummary = (value) => setResume((current) => ({ ...current, professional_summary: value }));
  const updateItem = (key, id, patch) =>
    setResume((current) => ({
      ...current,
      [key]: current[key].map((item) => (item.id === id ? { ...item, ...patch } : item)),
    }));
  const addItem = (key, fields) =>
    setResume((current) => ({
      ...current,
      [key]: [...current[key], { id: `${key}-${Date.now()}`, ...fields }],
    }));
  const removeItem = (key, id) =>
    setResume((current) => ({ ...current, [key]: current[key].filter((item) => item.id !== id) }));

  return (
    <div className="editor-body">
      <SectionTitle>Professional summary</SectionTitle>
      <TextAreaField
        label="Summary"
        value={resume.professional_summary}
        onChange={updateSummary}
        rows={5}
        placeholder="Write a concise summary using only experience and skills you can verify."
        help="Keep it factual. The preview updates as you type."
      />

      <SectionTitle count={resume.skills.length}>Technical skills</SectionTitle>
      {resume.skills.map((group) => (
        <div className="skill-group-row" key={group.id}>
          <Field
            label="Category"
            value={group.category}
            onChange={(value) =>
              setResume((current) => ({
                ...current,
                skills: current.skills.map((item) =>
                  item.id === group.id ? { ...item, category: value } : item,
                ),
              }))
            }
          />
          <Field
            label="Skills"
            value={group.items.join(", ")}
            onChange={(value) =>
              setResume((current) => ({
                ...current,
                skills: current.skills.map((item) =>
                  item.id === group.id
                    ? {
                        ...item,
                        items: value.split(",").map((skill) => skill.trim()).filter(Boolean),
                      }
                    : item,
                ),
              }))
            }
            placeholder="Separate skills with commas"
          />
          <button
            type="button"
            className="icon-button danger skill-remove"
            title={`Remove ${group.category || "skill category"}`}
            onClick={() =>
              setResume((current) => ({
                ...current,
                skills: current.skills.filter((item) => item.id !== group.id),
              }))
            }
          >
            <Trash2 size={15} />
          </button>
        </div>
      ))}
      <button
        type="button"
        className="text-button"
        onClick={() => addItem("skills", { category: "Additional Skills", items: [] })}
      >
        <Plus size={15} /> Add skill category
      </button>

      <div className="editor-divider" />
      <SectionTitle count={resume.projects.length}>Projects</SectionTitle>
      <div className="draft-warning">
        <AlertCircle size={16} />
        <span>Some supplied project descriptions are drafts. Verify or edit them before sharing.</span>
      </div>
      {resume.projects.map((project, index) => (
        <EditorCard
          key={project.id}
          title={project.name || `Project ${index + 1}`}
          onRemove={() => removeItem("projects", project.id)}
        >
          {project.draft && <span className="draft-tag">Draft — verify</span>}
          <Field
            label="Project name"
            value={project.name}
            onChange={(value) => updateItem("projects", project.id, { name: value })}
          />
          <TextAreaField
            label="Description"
            value={project.summary}
            onChange={(value) => updateItem("projects", project.id, { summary: value, draft: false })}
            rows={3}
            placeholder="Describe what you actually built and your contribution."
          />
        </EditorCard>
      ))}
      <button
        type="button"
        className="text-button"
        onClick={() => addItem("projects", { name: "", summary: "", draft: false })}
      >
        <Plus size={15} /> Add project
      </button>

      <div className="editor-divider" />
      <SectionTitle count={resume.internships.length}>Internship</SectionTitle>
      {resume.internships.map((item, index) => (
        <EditorCard
          key={item.id}
          title={item.company || `Experience ${index + 1}`}
          onRemove={() => removeItem("internships", item.id)}
        >
          <div className="field-grid">
            <Field label="Company" value={item.company} onChange={(value) => updateItem("internships", item.id, { company: value })} />
            <Field label="Role" value={item.role} onChange={(value) => updateItem("internships", item.id, { role: value })} />
            <Field label="Duration" value={item.duration} onChange={(value) => updateItem("internships", item.id, { duration: value })} placeholder="e.g. Jun 2025 – Aug 2025" />
          </div>
          <TextAreaField
            label="Responsibilities"
            value={item.responsibilities}
            onChange={(value) => updateItem("internships", item.id, { responsibilities: value })}
            rows={3}
            placeholder="Add verified responsibilities, or leave blank."
          />
        </EditorCard>
      ))}
      <button
        type="button"
        className="text-button"
        onClick={() => addItem("internships", { company: "", role: "", duration: "", responsibilities: "" })}
      >
        <Plus size={15} /> Add internship
      </button>

      <div className="editor-divider" />
      <SectionTitle count={resume.education.length}>Education</SectionTitle>
      {resume.education.map((item, index) => (
        <EditorCard
          key={item.id}
          title={item.institution || `Education ${index + 1}`}
          onRemove={() => removeItem("education", item.id)}
        >
          <div className="field-grid">
            <Field label="Institution" value={item.institution} onChange={(value) => updateItem("education", item.id, { institution: value })} />
            <Field label="Degree" value={item.degree} onChange={(value) => updateItem("education", item.id, { degree: value })} />
            <Field label="Specialization" value={item.specialization} onChange={(value) => updateItem("education", item.id, { specialization: value })} />
            <Field label="Score" value={item.score} onChange={(value) => updateItem("education", item.id, { score: value })} placeholder="Optional" />
            <Field label="Expected graduation" value={item.expected_graduation_year} onChange={(value) => updateItem("education", item.id, { expected_graduation_year: value })} placeholder="Year" />
          </div>
        </EditorCard>
      ))}
      <button
        type="button"
        className="text-button"
        onClick={() =>
          addItem("education", {
            institution: "",
            degree: "",
            specialization: "",
            score: "",
            expected_graduation_year: "",
          })
        }
      >
        <Plus size={15} /> Add education
      </button>
    </div>
  );
}

function MatchEditor({
  jobDescription,
  setJobDescription,
  analysis,
  suggestion,
  busy,
  error,
  onAnalyze,
  onTailor,
  onApplySummary,
  aiConfigured,
}) {
  return (
    <div className="editor-body">
      <SectionTitle>Job description</SectionTitle>
      <p className="section-description">
        Compare a role against the resume and find keywords to review. Only add experience you can verify.
      </p>
      <TextAreaField
        label="Paste job description"
        value={jobDescription}
        onChange={setJobDescription}
        rows={12}
        placeholder="Paste the full job description here…"
      />
      <div className="button-row match-buttons">
        <button className="button button-secondary" disabled={busy || !jobDescription.trim()} onClick={onAnalyze}>
          {busy ? <LoaderCircle className="spin" size={16} /> : <Sparkles size={16} />}
          Analyze job
        </button>
        <button className="button button-primary" disabled={busy || !jobDescription.trim()} onClick={onTailor}>
          {busy ? <LoaderCircle className="spin" size={16} /> : <WandSparkles size={16} />}
          Suggest summary
        </button>
      </div>
      {!aiConfigured && (
        <p className="field-help api-help">
          Local keyword matching works without a key. AI-written suggestions require an optional API key in <code>.env</code>.
        </p>
      )}
      {error && <div className="inline-error"><AlertCircle size={16} />{error}</div>}
      {analysis && (
        <div className="analysis-card">
          <div className="match-score">
            <span className="score-number">{analysis.match_percentage}%</span>
            <span className="score-label">keyword overlap</span>
          </div>
          <p className="analysis-note">{analysis.note}</p>
          <h4>Keywords found in your resume</h4>
          <div className="chip-list">
            {analysis.matched_keywords.length
              ? analysis.matched_keywords.map((keyword) => <span className="keyword-chip matched" key={keyword}>{keyword}</span>)
              : <span className="empty-note">No clear matches found yet.</span>}
          </div>
          <h4>Keywords to review</h4>
          <div className="chip-list">
            {analysis.missing_keywords.length
              ? analysis.missing_keywords.map((keyword) => <span className="keyword-chip" key={keyword}>{keyword}</span>)
              : <span className="empty-note">No additional keywords identified.</span>}
          </div>
          {analysis.ai_insight && (
            <div className="ai-insight">
              <h4>AI role insight</h4>
              <p>{analysis.ai_insight.role_focus}</p>
              {Array.isArray(analysis.ai_insight.suggestions) && (
                <ul>{analysis.ai_insight.suggestions.map((item, index) => <li key={index}>{item}</li>)}</ul>
              )}
            </div>
          )}
        </div>
      )}
      {suggestion && (
        <div className="suggestion-card">
          <div className="suggestion-heading"><Sparkles size={16} /><strong>Summary suggestion</strong></div>
          {suggestion.mode === "local" ? (
            <p>{suggestion.message}</p>
          ) : (
            <>
              <p>{suggestion.suggestion.professional_summary}</p>
              {suggestion.suggestion.cautions?.length > 0 && (
                <ul>{suggestion.suggestion.cautions.map((item, index) => <li key={index}>{item}</li>)}</ul>
              )}
              <button className="button button-secondary apply-button" onClick={() => onApplySummary(suggestion.suggestion.professional_summary)}>
                <Check size={15} /> Apply suggestion
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function JsonEditor({ resume, setResume, error, setError, onNotice }) {
  const [jsonText, setJsonText] = useState(() => JSON.stringify(resume, null, 2));
  const fileInput = useRef(null);
  useEffect(() => setJsonText(JSON.stringify(resume, null, 2)), [resume]);

  const applyJson = async (value = jsonText) => {
    try {
      const parsed = JSON.parse(value);
      const result = await postJson("/api/validate-resume", { resume: parsed });
      setResume(result.resume);
      setError("");
      onNotice("Valid resume JSON loaded.");
    } catch (issue) {
      setError(issue instanceof SyntaxError ? "Invalid JSON syntax. Check commas, quotes, and brackets." : issue.message);
    }
  };
  const importFile = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      setJsonText(text);
      await applyJson(text);
    } catch {
      setError("Could not read that file. Choose a valid JSON file.");
    } finally {
      event.target.value = "";
    }
  };

  return (
    <div className="editor-body">
      <SectionTitle>Structured resume data</SectionTitle>
      <p className="section-description">
        Edit the full resume as JSON, or import a JSON file. Your changes are validated before they update the preview.
      </p>
      <div className="json-actions">
        <button type="button" className="button button-secondary" onClick={() => fileInput.current?.click()}>
          <FileCode2 size={16} /> Import JSON
        </button>
        <input ref={fileInput} className="visually-hidden" type="file" accept=".json,application/json" onChange={importFile} />
        <button type="button" className="button button-primary" onClick={() => applyJson()}>
          <Check size={16} /> Validate & apply
        </button>
      </div>
      <label className="field json-field">
        <span className="field-label">Resume JSON</span>
        <textarea
          className="json-textarea"
          value={jsonText}
          spellCheck="false"
          onChange={(event) => setJsonText(event.target.value)}
          rows={24}
        />
      </label>
      {error && <div className="inline-error"><AlertCircle size={16} />{error}</div>}
      <p className="field-help">Your supplied profile is preloaded. JSON exports include every editable resume field.</p>
    </div>
  );
}

function App() {
  const [resume, setResume] = useState(null);
  const [activeTab, setActiveTab] = useState("profile");
  const [jobDescription, setJobDescription] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [suggestion, setSuggestion] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [aiConfigured, setAiConfigured] = useState(false);
  const [exporting, setExporting] = useState("");
  const previewArea = useRef(null);
  const [previewScale, setPreviewScale] = useState(1);

  useEffect(() => {
    let active = true;
    const loadResume = async () => {
      try {
        const [response, health] = await Promise.all([
          fetch("/api/resume"),
          fetch("/api/health").then((result) => result.json()),
        ]);
        if (!response.ok) throw new Error("Could not load the supplied resume data.");
        let initialResume = await response.json();
        const savedResume = window.localStorage.getItem("resume-studio-profile");
        if (savedResume) {
          try {
            const validated = await postJson("/api/validate-resume", { resume: JSON.parse(savedResume) });
            initialResume = validated.resume;
          } catch (issue) {
            if (active) setError(`Saved resume could not be loaded: ${issue.message} The supplied profile was restored.`);
          }
        }
        if (!active) return;
        setResume(initialResume);
        setAiConfigured(Boolean(health.ai_configured));
      } catch (issue) {
        if (active) setError(`${issue.message} Confirm the Flask API is running on port 5000.`);
      }
    };
    loadResume();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!resume) return;
    try {
      window.localStorage.setItem("resume-studio-profile", JSON.stringify(resume));
    } catch (issue) {
      setError(`Could not save your resume in this browser: ${issue.message}`);
    }
  }, [resume]);

  useEffect(() => {
    const element = previewArea.current;
    if (!element) return undefined;
    const updateScale = () => setPreviewScale(Math.min(1, Math.max(0.35, (element.clientWidth - 32) / 816)));
    updateScale();
    const observer = new ResizeObserver(updateScale);
    observer.observe(element);
    return () => observer.disconnect();
  }, [resume]);

  useEffect(() => {
    if (!notice) return undefined;
    const timeout = window.setTimeout(() => setNotice(""), 3200);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  const json = useMemo(() => (resume ? JSON.stringify(resume, null, 2) : ""), [resume]);
  const updateCandidate = (key, value) =>
    setResume((current) => ({ ...current, candidate: { ...current.candidate, [key]: value } }));

  const analyze = async () => {
    setBusy(true);
    setError("");
    try {
      const result = await postJson("/api/analyze-job", { job_description: jobDescription, resume });
      setAnalysis({ ...result.analysis, ai_insight: result.ai_insight });
      setSuggestion(null);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  };
  const tailor = async () => {
    setBusy(true);
    setError("");
    try {
      setSuggestion(await postJson("/api/tailor-resume", { job_description: jobDescription, resume }));
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  };
  const exportFile = async (format) => {
    setExporting(format);
    setError("");
    try {
      const response = await fetch(`/api/export/${format}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.error || `${format.toUpperCase()} export failed.`);
      }
      const blob = await response.blob();
      const base = (resume.candidate.name || "resume").trim().replace(/[^a-z0-9_-]+/gi, "-").replace(/^-|-$/g, "") || "resume";
      downloadBlob(blob, `${base}.${format}`);
      setNotice(`${format.toUpperCase()} downloaded.`);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setExporting("");
    }
  };
  const downloadJson = () => {
    downloadBlob(new Blob([json], { type: "application/json;charset=utf-8" }), "resume.json");
    setNotice("JSON downloaded.");
  };
  const downloadHtml = () => {
    downloadBlob(new Blob([createResumeHtml(resume)], { type: "text/html;charset=utf-8" }), "resume.html");
    setNotice("HTML downloaded.");
  };
  const copyJson = async () => {
    try {
      await navigator.clipboard.writeText(json);
      setNotice("Resume JSON copied.");
    } catch {
      setError("Clipboard access is unavailable in this browser.");
    }
  };

  if (!resume) {
    return (
      <main className="loading-screen">
        {error ? <AlertCircle size={22} /> : <LoaderCircle className="spin" size={22} />}
        <p>{error || "Loading your resume…"}</p>
        {error && <button className="button button-secondary" onClick={() => window.location.reload()}>Retry</button>}
      </main>
    );
  }

  const currentTab = TABS.find((tab) => tab.id === activeTab);
  const CurrentIcon = currentTab.icon;

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Resume Studio home">
          <span className="brand-mark"><LayoutTemplate size={20} /></span>
          <span>resume<span className="brand-accent">studio</span></span>
        </a>
        <div className="topbar-center"><span className="status-dot" />Saved locally</div>
        <div className="topbar-actions">
          <button className="button button-quiet" onClick={downloadJson}><FileJson2 size={16} /><span>Export JSON</span></button>
          <div className="export-menu">
            <button className="button button-primary download-button" onClick={() => exportFile("pdf")} disabled={Boolean(exporting)}>
              {exporting ? <LoaderCircle className="spin" size={16} /> : <ArrowDownToLine size={16} />}
              Download PDF
              <ChevronDown size={14} />
            </button>
            <div className="export-options">
              <button onClick={() => exportFile("pdf")}><FileText size={15} /> PDF</button>
              <button onClick={() => exportFile("docx")}><FileText size={15} /> Word DOCX</button>
              <button onClick={downloadHtml}><FileCode2 size={15} /> HTML</button>
              <button onClick={downloadJson}><FileJson2 size={15} /> JSON</button>
            </div>
          </div>
        </div>
      </header>

      <main className="workspace">
        <section className="editor-pane" aria-label="Resume editor">
          <div className="editor-heading">
            <div>
              <span className="eyebrow">YOUR WORKSPACE</span>
              <h1>Build your resume</h1>
              <p>Edit your details and watch the original layout update live.</p>
            </div>
            <span className="draft-pill">Draft</span>
          </div>
          <nav className="tab-list" aria-label="Editor sections">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button
                type="button"
                key={id}
                className={`tab-button ${activeTab === id ? "active" : ""}`}
                onClick={() => { setActiveTab(id); setError(""); }}
              >
                <Icon size={16} /><span>{label}</span>
              </button>
            ))}
          </nav>
          <div className="active-editor-heading">
            <span className="active-editor-icon"><CurrentIcon size={17} /></span>
            <div><h2>{currentTab.label}</h2><span>Changes appear in your preview instantly</span></div>
          </div>
          {activeTab === "profile" && <ProfileEditor resume={resume} updateCandidate={updateCandidate} />}
          {activeTab === "resume" && <ResumeEditor resume={resume} setResume={setResume} />}
          {activeTab === "match" && (
            <MatchEditor
              jobDescription={jobDescription}
              setJobDescription={(value) => { setJobDescription(value); setAnalysis(null); setSuggestion(null); }}
              analysis={analysis}
              suggestion={suggestion}
              busy={busy}
              error={error}
              onAnalyze={analyze}
              onTailor={tailor}
              onApplySummary={(value) => { setResume((current) => ({ ...current, professional_summary: value })); setNotice("Summary suggestion applied."); }}
              aiConfigured={aiConfigured}
            />
          )}
          {activeTab === "json" && (
            <JsonEditor
              resume={resume}
              setResume={setResume}
              error={error}
              setError={setError}
              onNotice={setNotice}
            />
          )}
          {activeTab !== "match" && activeTab !== "json" && error && (
            <div className="editor-error"><AlertCircle size={16} />{error}</div>
          )}
          {activeTab === "json" && <button className="copy-json-button" onClick={copyJson}><Clipboard size={14} /> Copy current JSON</button>}
          <div className="editor-footer">
            <span><span className="status-dot" />All changes update the preview</span>
            <span>{resume.candidate.name || "Untitled resume"}</span>
          </div>
        </section>

        <section className="preview-pane" aria-label="Resume preview">
          <div className="preview-topline">
            <div className="preview-title"><span className="preview-icon"><FileText size={17} /></span><div><h2>Live preview</h2><span>Original reference layout · US Letter</span></div></div>
            <button type="button" className="preview-download" onClick={() => exportFile("pdf")} disabled={Boolean(exporting)} title="Download PDF">
              <ArrowDownToLine size={17} />
            </button>
          </div>
          <div className="reference-note"><Check size={15} /><span>Single-column design matched to your reference resume</span></div>
          <div className="preview-scroll" ref={previewArea}>
            <div
              className="scaled-page-wrap"
              style={{ width: `${816 * previewScale}px`, height: `${1056 * previewScale}px` }}
            >
              <div className="scaled-page" style={{ transform: `scale(${previewScale})` }}>
                <ResumePage resume={resume} />
              </div>
            </div>
          </div>
          <div className="preview-meta">
            <span><BriefcaseBusiness size={14} />ATS-friendly, one-column format</span>
            <span><GraduationCap size={14} />Letter · 8.5 × 11 in</span>
          </div>
          <button className="preview-export-link" onClick={downloadHtml}><FileCode2 size={14} />Export a styled HTML copy</button>
        </section>
      </main>
      {notice && <div className="toast"><Check size={16} />{notice}</div>}
      <div className="sr-only" aria-live="polite">{notice || error}</div>
    </div>
  );
}

export default App;
