import {Formats} from '../../jobs/CareerTools'
import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';
import { learningApi } from '@/services/api/learning';
import type { Job } from '../../jobs/pages/JobsPage';

type Version = {
  job_id?:string;
  id: string;
  title: string;
  target_role: string;
  raw_text: string;
  ats_score: number;
  created_at: string;
  parsed_sections: Record<string, string[] | string>;
  suggestions: { id: string; recommended_text: string; impact_reason: string; is_applied: boolean }[];
};

export function ResumePage() {
  const versions = useQuery({ queryKey: ['versions'], queryFn: () => api.get<Version[]>('/resume') });
  const jobs = useQuery({ queryKey: ['privateJobs'], queryFn: () => api.get<Job[]>('/jobs') });
  const roles = useQuery({ queryKey: ['roles'], queryFn: learningApi.getRoles });
  const [job, pick] = useState(new URLSearchParams(location.search).get('job') || '');
  const [role, target] = useState('Backend Software Engineer');
  const [title, name] = useState('My résumé');
  const [text, edit] = useState('');
  const [id, select] = useState(new URLSearchParams(location.search).get('item')||'');
  const current = versions.data?.find((v) => v.id === id);
  const parse = useMutation({
    mutationFn: async (file: File) => {
      if (file.size > 3000000) throw Error('Choose a file up to 3 MB');
      const body = new FormData();
      body.append('file', file);
      edit((await api<{ text: string }>('/resume/parse', { method: 'POST', body })).text);
    },
  });
  const save = useMutation({
    mutationFn: async () => {
      const listing = jobs.data?.find((j) => j.id === job);
      const version = await api.post<Version>('/resume', {
        title,
        target_role: listing ? (listing.title + ' at ' + listing.company).slice(0, 255) : role,
        job_id: job || null,
        raw_text: text,
      });
      await versions.refetch();
      select(version.id);
    },
  });
  const review = useMutation({
    mutationFn: async (tip: string) => {
      await api.post('/resume/' + id + '/suggestions/' + tip + '/apply', {});
      await versions.refetch();
    },
  });
  const error = parse.error || save.error || versions.error || review.error || jobs.error;
  return (
    <section className="execution career">
      <header>
        <h1>Résumé studio</h1>
        <p>Import or paste a draft. Check the extracted text before saving a private version.</p>
      </header>
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <label>
          Import PDF or DOCX (3 MB max)
          <input
            type="file"
            accept=".pdf,.docx"
            disabled={parse.isPending}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) parse.mutate(f);
            }}
          />
        </label>
        <div className="pair">
          <label>
            Version title
            <input required value={title} onChange={(e) => name(e.target.value)} />
          </label>
          <label>
            Target job
            <select value={job} onChange={(e) => pick(e.target.value)}>
              <option value="">Use a role benchmark</option>
              {jobs.data?.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title} · {j.company}
                </option>
              ))}
            </select>
          </label>
        </div>
        {!job && (
          <label>
            Role benchmark
            <select value={role} onChange={(e) => target(e.target.value)}>
              {roles.data?.map((r) => <option key={r.id}>{r.name}</option>)}
            </select>
          </label>
        )}
        <label>
          Résumé text
          <textarea
            required
            rows={12}
            maxLength={60000}
            placeholder="Use headings such as Skills, Experience, Projects and Education on separate lines."
            value={text}
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        <button className="primary" disabled={save.isPending || parse.isPending}>
          Save and score version
        </button>
      </form>
      {error && <p role="alert">{error.message}</p>}
      <div className="panel">
        <h2>Saved versions</h2>
        {versions.data?.map((v) => (
          <button
            className="chip"
            aria-pressed={id === v.id}
            key={v.id}
            onClick={() => {
              select(v.id);
              edit(v.raw_text || '');
              name(v.title);
              target(roles.data?.find((r) => r.name === v.target_role)?.name || role);
              pick(v.job_id || '');
            }}
          >
            {v.title} · {new Date(v.created_at).toLocaleString()}
          </button>
        ))}
        {current && (
          <>
            <h2>
              {current.ats_score}/100 · {current.target_role}
            </h2>
            <p>
              Draft checklist only. Target skills contribute 40 points, sections 30, actions and results
              30. A target without recognized skills earns no coverage points.
            </p>
            <a
              download="resume.txt"
              href={'data:text/plain;charset=utf-8,' + encodeURIComponent(current.raw_text || '')}
            >
              Download saved text
            </a>
              <Formats id={current.id} text={current.raw_text||""}/>
            {Object.entries(current.parsed_sections).map(([section, lines]) => (
              <details key={section}>
                <summary className="capitalize">{section}</summary>
                <p className="whitespace-pre-line">{Array.isArray(lines) ? lines.join('\n') : lines}</p>
              </details>
            ))}
            {current.suggestions.map((s) => (
              <div key={s.id}>
                <b>{s.recommended_text}</b>
                <p>{s.impact_reason}</p>
                <button disabled={s.is_applied || review.isPending} onClick={() => review.mutate(s.id)}>
                  {s.is_applied ? 'Reviewed' : 'Mark reviewed'}
                </button>
              </div>
            ))}
            <small>Edit the draft and save another version to recalculate the score.</small>
          </>
        )}
      </div>
    </section>
  );
}
