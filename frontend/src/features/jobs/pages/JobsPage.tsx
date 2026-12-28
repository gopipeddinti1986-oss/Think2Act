import {JobDiscovery,Practice} from '../CareerTools'
import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';
import { Link } from 'react-router-dom';

const blank = {
  title: '',
  company: '',
  location: '',
  description: '',
  source_url: '',
  salary_range: '',
  required_level: 60,
};
export type Job = typeof blank & {
  id: string;
  fit_score:number; preference_matches:string[];
  match_percentage: number;
  missing_skills: string[];
  required_skills: { name: string; required_level: number }[];
};
type Application = {
  id: string;
  job_id: string;
  status: string;
  notes: string;
  follow_up_at: string;
  events: { id: string; title: string; notes: string; event_date: string }[];
};

export function JobsPage() {
  const cache = useQueryClient();
  const jobs = useQuery({ queryKey: ['privateJobs'], queryFn: () => api.get<Job[]>('/jobs') });
  const apps = useQuery({
    queryKey: ['applications'],
    queryFn: () => api.get<Application[]>('/jobs/applications'),
  });
  const [draft, set] = useState(blank);
  const [board, token] = useState('');
  const preview = useMutation({
    mutationFn: () => api.get<(typeof blank)[]>('/jobs/board/' + encodeURIComponent(board.trim())),
  });
  const save = useMutation({
    mutationFn: (action: () => Promise<unknown>) => action(),
    onSuccess: () => cache.invalidateQueries(),
  });
  const error = save.error || preview.error || jobs.error || apps.error;
  const today = new Date().toLocaleDateString('sv-SE');
  return (
    <section className="execution career">
      <header>
        <h1>Job tracker</h1>
        <p>
          Compare listings with your skills and plan the next conversation. Tracking here never sends an
          application.
        </p>
      </header>
      <JobDiscovery/>
      <div className="panel">
        <h2>Import a listing</h2>
        <form
          className="flex flex-wrap gap-3 items-end"
          onSubmit={(e) => {
            e.preventDefault();
            preview.mutate();
          }}
        >
          <label className="flex-1">
            Greenhouse board token
            <input
              placeholder="Company board name"
              pattern="[a-zA-Z0-9_\-]+"
              required
              value={board}
              onChange={(e) => token(e.target.value)}
            />
          </label>
          <button disabled={preview.isPending}>Find openings</button>
        </form>
        {preview.data &&
          (preview.data.length ? (
            <label>
              Preview up to 100 openings
              <select
                defaultValue=""
                onChange={(e) => set({ ...blank, ...preview.data[+e.target.value], salary_range: '' })}
              >
                <option disabled value="">
                  Select a listing
                </option>
                {preview.data.map((j, i) => (
                  <option key={i} value={i}>
                    {j.title} / {j.location}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <p>No listings found. Paste a description below.</p>
          ))}
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(async () => {
              await api.post('/jobs', { ...draft, source_url: draft.source_url || null });
              set(blank);
            });
          }}
        >
          <div className="pair">
            {(['title', 'company', 'location', 'salary_range', 'source_url'] as const).map((key, i) => (
              <label key={key}>
                {['Job title', 'Company', 'Location', 'Salary range', 'Posting URL (HTTPS)'][i]}
                <input
                  required={i < 2}
                  type={i === 4 ? 'url' : 'text'}
                  value={draft[key]}
                  onChange={(e) => set({ ...draft, [key]: e.target.value })}
                />
              </label>
            ))}
            <label>
              Target per skill (1–100)
              <input
                type="number"
                min="1"
                max="100"
                required
                value={draft.required_level}
                onChange={(e) => set({ ...draft, required_level: +e.target.value })}
              />
            </label>
          </div>
          <label>
            Job description
            <textarea
              rows={4}
              required
              maxLength={30000}
              value={draft.description}
              onChange={(e) => set({ ...draft, description: e.target.value })}
            />
          </label>
          <button className="primary" disabled={save.isPending}>
            Save listing
          </button>
        </form>
      </div>
      {error && <p role="alert">{error.message}</p>}
      <p role="status">
        {jobs.data?.length || 0} saved ·{' '}
        {apps.data?.filter((a) => a.follow_up_at && a.follow_up_at <= today).length || 0} follow-ups due
      </p>
      {jobs.data?.map((j) => {
        const a = apps.data?.find((x) => x.job_id === j.id);
        const path = '/jobs/applications/' + a?.id;
        return (
          <article key={j.id} id={j.id} className="panel">
            <h2>
              {j.title} · {j.company}
            </h2>
            <p>{[j.location, j.salary_range].filter(Boolean).join(' · ')}</p>
            {j.required_skills.length ? (
              <>
                <b>{j.match_percentage}% skill match / {j.fit_score}% fit</b><p>{j.preference_matches.join(', ')}</p>
                <p>
                  Average progress toward {j.required_skills[0].required_level}/100 for{' '}
                  {j.required_skills.map((s) => s.name).join(', ')}. Below target:{' '}
                  {j.missing_skills.join(', ') || 'none'}.
                </p>
              </>
            ) : (
              <p>No catalog skills detected.</p>
            )}
            <details>
              <summary>Job description</summary>
              <p className="whitespace-pre-wrap">{j.description}</p>
            </details>
            <div className="flex flex-wrap gap-4">
              {j.source_url && (
                <a href={j.source_url} target="_blank" rel="noreferrer">
                  View posting
                </a>
              )}
              <Link to={'/interviews?job='+j.id}>Practice interview</Link>
              {!!j.missing_skills.length&&<Practice kind="job" id={j.id}/>}
              <Link to={'/resume?job=' + j.id}>Tailor résumé</Link>
            </div>
            {!a ? (
              <button
                disabled={save.isPending || !apps.data}
                onClick={() => save.mutate(() => api.post('/jobs/applications', { job_id: j.id }))}
              >
                Track application
              </button>
            ) : (
              <>
                <label>
                  Application stage
                  <select
                    disabled={save.isPending}
                    value={a.status}
                    onChange={(e) => {
                      const status = e.target.value;
                      save.mutate(() => api.patch(path + '/status', { status }));
                    }}
                  >
                    {['SAVED', 'APPLIED', 'OA', 'INTERVIEW', 'OFFER', 'REJECTED', 'WITHDRAWN'].map(
                      (s) => (
                        <option key={s}>{s}</option>
                      ),
                    )}
                  </select>
                </label>
                <form
                  className="grid gap-3"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    save.mutate(() =>
                      api.patch(path, { notes: f.get('notes'), follow_up_at: f.get('date') || null }),
                    );
                  }}
                >
                  <label>
                    Notes
                    <textarea name="notes" maxLength={4000} defaultValue={a.notes || ''} />
                  </label>
                  <label>
                    Follow-up date
                    <input name="date" type="date" defaultValue={a.follow_up_at || ''} />
                  </label>
                  {a.follow_up_at && a.follow_up_at <= today && (
                    <b className="text-amber-300">Follow-up due</b>
                  )}
                  <button disabled={save.isPending}>Save follow-up</button>
                </form>
                <details>
                  <summary>History ({a.events.length})</summary>
                  {a.events.map((v) => (
                    <p key={v.id}>
                      {v.event_date.slice(0, 10)} · {v.title} {v.notes}
                    </p>
                  ))}
                </details>
              </>
            )}
          </article>
        );
      })}
    </section>
  );
}
