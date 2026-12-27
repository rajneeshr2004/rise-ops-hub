import { useEffect, useMemo, useState } from 'react';
import './StudentApplication.css';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

const EMPTY_TAXONOMY = {
  subject_areas: [],
  subfields: [],
  methodologies: [],
  student_skills: [],
  readiness_levels: [],
  mentoring_styles: [],
  utc_time_slots: [],
};

const INITIAL_FORM = {
  parent_email: '',
  research_interest: '',
  school: '',
  timezone: 'Asia/Kolkata',
  subject_area: '',
  subfield: '',
  proposed_topic: '',
  methodology_preferences: [],
  readiness_level: '',
  student_skills: [],
  preferred_utc_slots: [],
  mentoring_style_preferences: [],
};

function labelFor(value = '') {
  const timeSlot = String(value).match(/^(mon|tue|wed|thu|fri|sat|sun)_(\d{2})_(\d{2})_utc$/i);
  if (timeSlot) {
    const day = timeSlot[1][0].toUpperCase() + timeSlot[1].slice(1);
    return `${day} · ${timeSlot[2]}:00–${timeSlot[3]}:00 UTC`;
  }
  return String(value)
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

async function readResponse(response) {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === 'string'
      ? body.detail
      : Array.isArray(body.detail)
        ? body.detail.map((item) => item.msg).join('; ')
        : body.message;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return body;
}

function ChoiceGrid({ title, description, field, values, selected, onToggle, required = false }) {
  return (
    <fieldset className="student-choice-fieldset">
      <legend>{title}{required ? <span className="student-required"> *</span> : null}</legend>
      {description ? <p className="student-field-help">{description}</p> : null}
      <div className="student-choice-grid">
        {values.map((value) => (
          <label className={`student-choice ${selected.includes(value) ? 'selected' : ''}`} key={`${field}-${value}`}>
            <input
              type="checkbox"
              checked={selected.includes(value)}
              onChange={() => onToggle(field, value)}
            />
            <span className="student-choice-check">✓</span>
            <span>{labelFor(value)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function PortalHeader() {
  return (
    <header className="student-portal-header">
      <a className="student-brand" href="/" aria-label="RISE Operations Hub home">
        <span className="student-brand-mark">r<span>.</span></span>
        <span><strong>rise / research</strong><small>STUDENT APPLICATION PORTAL</small></span>
      </a>
      <div className="student-header-note"><span className="student-secure-dot" /> Application intake</div>
    </header>
  );
}

export default function StudentApplication() {
  const leadId = useMemo(() => {
    const raw = new URLSearchParams(window.location.search).get('lead_id');
    const parsed = Number(raw);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  }, []);

  const [taxonomy, setTaxonomy] = useState(EMPTY_TAXONOMY);
  const [taxonomyLoading, setTaxonomyLoading] = useState(true);
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [application, setApplication] = useState(null);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/matching/taxonomy`)
      .then(readResponse)
      .then((result) => {
        if (active) setTaxonomy({ ...EMPTY_TAXONOMY, ...result });
      })
      .catch((requestError) => {
        if (active) setError(`Could not load application options: ${requestError.message}`);
      })
      .finally(() => {
        if (active) setTaxonomyLoading(false);
      });
    return () => { active = false; };
  }, []);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function toggleChoice(field, value) {
    setForm((current) => {
      const currentValues = current[field];
      const nextValues = currentValues.includes(value)
        ? currentValues.filter((item) => item !== value)
        : [...currentValues, value];
      return { ...current, [field]: nextValues };
    });
  }

  async function submitApplication(event) {
    event.preventDefault();
    setError('');

    if (!leadId) {
      setError('This application link is incomplete. Please use the link shared after your enquiry.');
      return;
    }
    if (!form.methodology_preferences.length || !form.preferred_utc_slots.length || !form.mentoring_style_preferences.length) {
      setError('Select at least one research methodology, availability slot and mentoring preference.');
      return;
    }

    const payload = {
      lead_id: leadId,
      parent_email: form.parent_email.trim(),
      research_interest: form.research_interest.trim(),
      school: form.school.trim() || null,
      timezone: form.timezone,
      matching_profile: {
        subject_area: form.subject_area,
        subfield: form.subfield,
        proposed_topic: form.proposed_topic.trim(),
        methodology_preferences: form.methodology_preferences,
        readiness_level: form.readiness_level,
        student_skills: form.student_skills,
        preferred_utc_slots: form.preferred_utc_slots,
        mentoring_style_preferences: form.mentoring_style_preferences,
      },
    };

    setSubmitting(true);
    try {
      const response = await fetch(`${API_BASE}/api/applications/public`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const result = await readResponse(response);
      setApplication(result);
    } catch (requestError) {
      setError(requestError.message || 'Your application could not be submitted. Please try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="student-portal-shell">
      <PortalHeader />
      <main className="student-portal-main">
        <section className="student-portal-hero">
          <div className="student-hero-copy">
            <span className="student-eyebrow">RESEARCH MENTORSHIP · APPLICATION</span>
            <h1>Turn your curiosity into a research journey.</h1>
            <p>Tell us what you want to explore, what you already know and how you prefer to learn. Our team will review your application before any mentor is assigned.</p>
            <div className="student-hero-points"><span>01 · Your interests</span><span>02 · Your research idea</span><span>03 · Your preferences</span></div>
          </div>
          <div className="student-hero-art" aria-hidden="true"><div className="student-orbit orbit-a"/><div className="student-orbit orbit-b"/><div className="student-orbit-core">r<span>.</span></div><div className="student-orbit-node node-a">01</div><div className="student-orbit-node node-b">02</div><div className="student-orbit-node node-c">03</div></div>
        </section>

        {application ? (
          <section className="student-success-card">
            <div className="student-success-icon">✓</div>
            <span className="student-eyebrow">APPLICATION RECEIVED</span>
            <h2>Thank you, {application.student?.student_name || 'researcher'}.</h2>
            <p>Your research application has been recorded and is now in the admissions review queue.</p>
            <div className="student-success-reference"><span>APPLICATION REFERENCE</span><strong>APP-{String(application.id).padStart(4, '0')}</strong><small>Status: {labelFor(application.status)}</small></div>
            <a className="student-submit-button student-back-button" href="/admin">Return to workspace</a>
          </section>
        ) : !leadId ? (
          <section className="student-error-card"><h2>Application link not recognised</h2><p>Please use the application link supplied after your enquiry. The link must include a valid lead reference.</p></section>
        ) : (
          <form className="student-application-card" onSubmit={submitApplication}>
            <div className="student-form-heading"><div><span className="student-eyebrow">APPLICATION FORM · LEAD #{leadId}</span><h2>Student research application</h2><p>Complete each section. Required fields are marked with an asterisk.</p></div><div className="student-step-tag">RESEARCH INTAKE</div></div>

            {error ? <div className="student-form-error" role="alert">{error}</div> : null}

            <section className="student-form-section">
              <div className="student-section-number">01</div>
              <div className="student-section-content">
                <h3>Enquiry verification</h3>
                <p className="student-section-intro">Use the parent or guardian email address provided with the original enquiry.</p>
                <div className="student-form-grid">
                  <label className="student-form-field"><span>Parent / guardian email <b>*</b></span><input name="parent_email" type="email" autoComplete="email" required value={form.parent_email} onChange={updateField} placeholder="Email used for the original enquiry" /></label>
                  <label className="student-form-field"><span>Research interest <b>*</b></span><input name="research_interest" required minLength={3} maxLength={200} value={form.research_interest} onChange={updateField} placeholder="e.g. Artificial Intelligence in healthcare" /></label>
                  <label className="student-form-field"><span>School / institution</span><input name="school" maxLength={150} value={form.school} onChange={updateField} placeholder="Your school or institution" /></label>
                  <label className="student-form-field"><span>Preferred timezone <b>*</b></span><select name="timezone" required value={form.timezone} onChange={updateField}><option value="Asia/Kolkata">India Standard Time (Asia/Kolkata)</option><option value="Asia/Dubai">Gulf Standard Time (Asia/Dubai)</option><option value="Europe/London">UK time (Europe/London)</option><option value="America/New_York">US Eastern time (America/New_York)</option><option value="Asia/Singapore">Singapore time (Asia/Singapore)</option></select></label>
                </div>
              </div>
            </section>

            <section className="student-form-section">
              <div className="student-section-number">02</div>
              <div className="student-section-content">
                <h3>Your research idea</h3>
                <p className="student-section-intro">Choose the closest research area and describe a question or problem you would like to explore.</p>
                <div className="student-form-grid">
                  <label className="student-form-field"><span>Subject area <b>*</b></span><select name="subject_area" required value={form.subject_area} onChange={updateField} disabled={taxonomyLoading}><option value="">Select a subject area</option>{taxonomy.subject_areas.map((item) => <option key={item} value={item}>{labelFor(item)}</option>)}</select></label>
                  <label className="student-form-field"><span>Research subfield <b>*</b></span><select name="subfield" required value={form.subfield} onChange={updateField} disabled={taxonomyLoading}><option value="">Select a subfield</option>{taxonomy.subfields.map((item) => <option key={item} value={item}>{labelFor(item)}</option>)}</select></label>
                  <label className="student-form-field student-field-full"><span>Proposed research topic <b>*</b></span><textarea name="proposed_topic" required minLength={10} maxLength={1000} rows={4} value={form.proposed_topic} onChange={updateField} placeholder="Describe the question, problem or idea you are curious about. You do not need a fully formed research proposal yet." /><small>{form.proposed_topic.length}/1000 characters · Minimum 10</small></label>
                </div>
              </div>
            </section>

            <section className="student-form-section">
              <div className="student-section-number">03</div>
              <div className="student-section-content">
                <h3>Research approach and readiness</h3>
                <p className="student-section-intro">These details help the matching engine understand the kind of guidance you may need.</p>
                {taxonomyLoading ? <p className="student-loading-copy">Loading research options…</p> : <>
                  <ChoiceGrid title="Preferred research methodologies" description="Select one or more approaches that interest you." field="methodology_preferences" values={taxonomy.methodologies} selected={form.methodology_preferences} onToggle={toggleChoice} required />
                  <div className="student-form-grid student-readiness-grid">
                    <label className="student-form-field"><span>Current research readiness <b>*</b></span><select name="readiness_level" required value={form.readiness_level} onChange={updateField}><option value="">Select your level</option>{taxonomy.readiness_levels.map((item) => <option key={item} value={item}>{labelFor(item)}</option>)}</select></label>
                  </div>
                  <ChoiceGrid title="Skills you currently have" description="Optional. Select any skills you have used before." field="student_skills" values={taxonomy.student_skills} selected={form.student_skills} onToggle={toggleChoice} />
                </>}
              </div>
            </section>

            <section className="student-form-section">
              <div className="student-section-number">04</div>
              <div className="student-section-content">
                <h3>Mentoring preferences</h3>
                <p className="student-section-intro">Share when you are usually available and how you prefer to receive guidance.</p>
                {taxonomyLoading ? <p className="student-loading-copy">Loading availability options…</p> : <>
                  <ChoiceGrid title="Preferred meeting availability (UTC)" description="Select at least one four-hour window. Your timezone is recorded above." field="preferred_utc_slots" values={taxonomy.utc_time_slots} selected={form.preferred_utc_slots} onToggle={toggleChoice} required />
                  <ChoiceGrid title="Preferred mentoring style" description="Choose the styles that would help you learn best." field="mentoring_style_preferences" values={taxonomy.mentoring_styles} selected={form.mentoring_style_preferences} onToggle={toggleChoice} required />
                </>}
              </div>
            </section>

            <div className="student-form-footer"><p>Submitting this form creates an application for review. It does not automatically assign a mentor.</p><button className="student-submit-button" type="submit" disabled={submitting || taxonomyLoading}>{submitting ? 'Submitting application…' : 'Submit research application'}<span>→</span></button></div>
          </form>
        )}
        <footer className="student-portal-footer"><span>RISE Student–Mentor Operations Hub</span><span>Independent portfolio prototype · Synthetic demo data</span></footer>
      </main>
    </div>
  );
}
