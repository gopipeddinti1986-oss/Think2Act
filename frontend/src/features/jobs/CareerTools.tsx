import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { apiClient as api } from '@/services/api/client';
import { Link } from 'react-router-dom';

type Filters = {
  role: string;
  location: string;
  salary: string;
  experience: string;
  boards: string[];
  discover: boolean;
};
type Summary = { preferences: Filters; demand: [string, number][]; stages: Record<string, number> };

export function JobDiscovery() {
  const cache = useQueryClient();
  const summary = useQuery({
    queryKey: ['careerSummary'],
    queryFn: () => api.get<Summary>('/career/summary'),
  });
  const save = useMutation({
    mutationFn: async (form: FormData) => {
      await api.put('/career/preferences', {
        ...Object.fromEntries(form),
        boards: String(form.get('boards'))
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        discover: form.has('discover'),
      });
      if (form.get('run')) return api.post<{ added: number; failed: string[] }>('/career/discover');
    },
    onSuccess: () => cache.invalidateQueries(),
  });
  const prefs = summary.data?.preferences;
  if (!prefs) return <p>{summary.error?.message || 'Loading job preferences…'}</p>;
  return (
    <details className="panel">
      <summary>Job preferences, discovery and outcomes</summary>
      <form
        className="grid gap-3 mt-3"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate(new FormData(e.currentTarget, (e.nativeEvent as SubmitEvent).submitter));
        }}
      >
        <p>
          Rank by skill match (70%) and the share of preference keywords found (30%). Empty preferences
          use skill match alone. Discovery filters by title and location.
        </p>
        <div className="pair">
          {(['role', 'location', 'salary', 'experience'] as const).map((k) => (
            <label key={k}>
              {k} keyword
              <input name={k} defaultValue={prefs[k]} />
            </label>
          ))}
        </div>
        <label>
          Greenhouse board tokens (up to four, comma separated)
          <input name="boards" defaultValue={prefs.boards.join(', ')} />
        </label>
        <label>
          <input type="checkbox" name="discover" defaultChecked={prefs.discover} /> Save up to 25 new
          matching jobs daily when the worker runs
        </label>
        <div className="flex gap-4">
          <button disabled={save.isPending}>Save preferences</button>
          <button disabled={save.isPending} name="run" value="yes">
            Save and discover now
          </button>
        </div>
        {save.error && <p role="alert">{save.error.message}</p>}
        {save.isSuccess && (
          <p role="status">
            {save.data
              ? save.data.added +
                ' added. ' +
                (save.data.failed.length ? 'Unavailable boards: ' + save.data.failed.join(', ') : '')
              : 'Preferences saved'}
          </p>
        )}
      </form>
      <h2>Skills mentioned in saved listings</h2>
      {summary.data?.demand.map(([name, n]) => (
        <p key={name}>
          {name} · {n} listings
        </p>
      ))}
      <h2>Application outcomes</h2>
      <p>
        {Object.entries(summary.data!.stages)
          .map(([k, n]) => k + ' ' + n)
          .join(' · ') || 'No applications tracked yet.'}
      </p>
    </details>
  );
}

export function Practice({ kind, id }: { kind: 'job' | 'answer'; id: string }) {
  const cache = useQueryClient();
  const add = useMutation({
    mutationFn: () => api.post<string[]>('/career/practice/' + kind + '/' + id),
    onSuccess: () => cache.invalidateQueries(),
  });
  const feedback = useMutation({
    mutationFn: () => api.post<{ mode: string; feedback: string }>('/career/feedback/' + id),
  });
  return (
    <div className="grid gap-2">
      {add.isSuccess ? (
        <Link to="/tasks">{add.data.length} practice tasks added</Link>
      ) : (
        <button disabled={add.isPending} onClick={() => add.mutate()}>
          {kind === 'job' ? 'Create tasks for missing skills' : 'Practice this answer'}
        </button>
      )}
      {kind === 'answer' && (
        <details>
          <summary>Optional coach feedback</summary>
          <small>
            With a remote coach, this shares the prompt, answer and normal coach context. Local mode uses
            the existing rubric.
          </small>
          <button disabled={feedback.isPending} onClick={() => feedback.mutate()}>
            Review with coach
          </button>
          {feedback.data && (
            <p>
              {feedback.data.mode} · {feedback.data.feedback}
            </p>
          )}
        </details>
      )}
      {(add.error || feedback.error) && <p role="alert">{(add.error || feedback.error)?.message}</p>}
    </div>
  );
}

export function Formats({ id, text }: { id: string; text: string }) {
  const [style, set] = useState('classic');
  const alignment = useQuery({
    queryKey: ['alignment', id],
    queryFn: () =>
      api.get<{ name: string; mentioned: boolean; evidence?: string }[]>('/career/alignment/' + id),
  });
  const download = useMutation({
    mutationFn: async () => {
      const { content } = await api.get<{ content: string }>(
        '/career/document/' + id + '?style=' + style,
      );
      const a = document.createElement('a');
      a.href =
        'data:application/vnd.openxmlformats-officedocument.wordprocessingml.document;base64,' + content;
      a.download = 'resume.docx';
      a.click();
    },
  });
  return (
    <div className="grid gap-3">
      <h2>Target skills and supporting work</h2>
      {alignment.data?.map((row) => (
        <div className="pair" key={row.name}>
          <strong>
            {row.name} / {row.mentioned ? 'Mentioned' : 'Missing'}
          </strong>
          <p>{row.evidence || 'No evidence logged yet'}</p>
        </div>
      ))}
      {alignment.error && <p role="alert">{alignment.error.message}</p>}
      <small>
        Verify each example before adding it. Practice scores alone do not establish work experience.
      </small>
      <label>
        Document style
        <select value={style} onChange={(e) => set(e.target.value)}>
          <option value="classic">Classic</option>
          <option value="modern">Modern</option>
        </select>
      </label>
      <div className="flex gap-4">
        <button disabled={download.isPending} onClick={() => download.mutate()}>
          Download DOCX
        </button>
        <button onClick={() => window.print()}>Print or save PDF</button>
      </div>
      {download.error && <p role="alert">{download.error.message}</p>}
      <article
        id="print-resume"
        className={'hidden whitespace-pre-wrap ' + (style === 'classic' ? 'font-serif' : 'font-sans')}
      >
        {text}
      </article>
    </div>
  );
}
