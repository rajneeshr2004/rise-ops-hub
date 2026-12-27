import { useState } from 'react';
import './PublicHome.css';

const LEAD_WEBHOOK_URL = (
  import.meta.env.VITE_N8N_WEBHOOK_URL ||
  'http://localhost:5678/webhook/rise-lead-capture'
).trim();

const INITIAL_FORM = {
  parent_name: '',
  student_name: '',
  email: '',
  phone: '',
  student_grade: '',
  research_interest: '',
};

export default function PublicHome() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  function updateField(event) {
    const { name, value } = event.target;
    setForm(current => ({ ...current, [name]: value }));
  }

  async function submitEnquiry(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      const payload = {
        ...form,
        source: 'n8n_website',
      };

      const requestBody = new URLSearchParams();
      Object.entries(payload).forEach(([key, value]) => {
        requestBody.set(key, String(value ?? ''));
      });

      const response = await fetch(LEAD_WEBHOOK_URL, {
        method: 'POST',
        body: requestBody,
      });

      const result = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          result.detail ||
          result.message ||
          `Enquiry submission failed (${response.status}).`
        );
      }

      const leadId = Number(result.id);

      if (!Number.isInteger(leadId) || leadId <= 0) {
        throw new Error(
          'Your enquiry may have been recorded, but the application link could not be generated. Please contact the operations team rather than submitting again.'
        );
      }

      window.location.assign(`/apply?lead_id=${leadId}`);
    } catch (requestError) {
      setError(requestError.message || 'Unable to submit your enquiry. Please try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="public-home">
      <header className="public-header">
        <a className="public-brand" href="/">
          <span className="public-brand-mark">r<span>.</span></span>
          <span>
            <strong>rise / research</strong>
            <small>STUDENT?MENTOR HUB</small>
          </span>
        </a>
        <a className="public-admin-link" href="/admin">
          Administrator
        </a>
      </header>

      <section className="public-hero">
        <div>
          <span className="public-eyebrow">RESEARCH MENTORSHIP ? STUDENT INTAKE</span>
          <h1>Start with a question.<br />Grow into a researcher.</h1>
          <p>
            Explore your interests, develop a research idea and connect
            with a mentor who can guide your learning journey.
          </p>
          <div className="public-hero-points">
            <span>01 ? Share your interests</span>
            <span>02 ? Develop your idea</span>
            <span>03 ? Explore mentorship</span>
          </div>
        </div>
        <div className="public-hero-art" aria-hidden="true">
          <div className="public-orbit">
            <span>01</span><span>02</span><span>03</span>
            <div className="public-orbit-core">r.</div>
          </div>
        </div>
      </section>

      <section className="public-content">
        <div className="public-intro">
          <span className="public-eyebrow">YOUR RESEARCH JOURNEY STARTS HERE</span>
          <h2>Tell us a little about yourself.</h2>
          <p>
            Complete this short enquiry. You will proceed directly to
            the detailed research application after submission.
          </p>
        </div>

        <form className="public-form" onSubmit={submitEnquiry}>
          <div className="public-form-grid">
            <label>
              Parent / Guardian name *
              <input
                name="parent_name"
                value={form.parent_name}
                onChange={updateField}
                minLength={2}
                maxLength={120}
                required
                placeholder="Enter parent or guardian name"
              />
            </label>

            <label>
              Student name *
              <input
                name="student_name"
                value={form.student_name}
                onChange={updateField}
                minLength={2}
                maxLength={120}
                required
                placeholder="Enter student name"
              />
            </label>

            <label>
              Email address *
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={updateField}
                required
                placeholder="name@example.com"
              />
            </label>

            <label>
              Phone number
              <input
                type="tel"
                name="phone"
                value={form.phone}
                onChange={updateField}
                placeholder="Contact number"
              />
            </label>

            <label>
              Current class / grade *
              <input
                name="student_grade"
                value={form.student_grade}
                onChange={updateField}
                required
                placeholder="e.g. Class 11, Class 12"
              />
            </label>

            <label>
              Research interest *
              <input
                name="research_interest"
                value={form.research_interest}
                onChange={updateField}
                required
                placeholder="e.g. JEE, AI, Physics, Biology"
              />
            </label>
          </div>

          {error && (
            <div className="public-error" role="alert">{error}</div>
          )}

          <button className="public-submit" type="submit" disabled={submitting}>
            {submitting ? 'Submitting enquiry?' : 'Continue to research application'}
            <span>?</span>
          </button>

          <p className="public-form-note">
            Your enquiry will be recorded before you proceed to the
            detailed research application.
          </p>
        </form>
      </section>

      <footer className="public-footer">
        RISE Student?Mentor Operations Hub
        <span>Independent portfolio prototype ? Demo platform</span>
      </footer>
    </main>
  );
}
