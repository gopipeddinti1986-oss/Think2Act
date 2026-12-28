import {Practice} from '../../jobs/CareerTools'
import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';
import { learningApi } from '@/services/api/learning';
import { Link } from 'react-router-dom';

type Session = {
  id: string;
  role_title: string;
  session_type: string;
  overall_score: number;
  status: string;
  summary_feedback: string;
  questions: {
    id: string;
    difficulty: string;
    question_text: string;
    user_answer: string;
    score: number;
    ai_feedback: string;
    ideal_answer: string;
    rubric_scores: Record<string, number>;
  }[];
};

export function InterviewsPage() {
  const job=new URLSearchParams(location.search).get('job')
  const cache = useQueryClient();
  const roles = useQuery({ queryKey: ['roles'], queryFn: learningApi.getRoles });
  const history = useQuery({ queryKey: ['practice'], queryFn: () => api.get<Session[]>('/interviews') });
  const [id, select] = useState(new URLSearchParams(location.search).get('item')||'');
  const active = history.data?.find((s) => s.id === id) || history.data?.[0];
  const start = useMutation({
    mutationFn: (data: FormData) => api.post<Session>('/interviews', {...Object.fromEntries(data),job_id:job}),
    onSuccess: async (s) => {
      await history.refetch();
      select(s.id);
    },
  });
  const answer = useMutation({
    mutationFn: (data: { question_id: string; answer: string }) =>
      api.post('/interviews/' + active?.id + '/answer', data),
    onSuccess: () => cache.invalidateQueries(),
  });
  const error = start.error || answer.error || history.error || roles.error;
  return (
    <section className="execution career">
      <header>
        <h1>Interview practice</h1>
        <p>
          Answer two prompts and a follow-up. Local scores estimate key term coverage, detail and
          reasoning. They cannot verify technical accuracy.
        </p>
      </header>
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          start.mutate(new FormData(e.currentTarget));
        }}
      >
        <label>
          {job?'Selected job requirements first, then fallback role':'Practice role'}
          <select name="role_title" required>
            {roles.data?.map((r) => <option key={r.id}>{r.name}</option>)}
          </select>
        </label>
        <div className="pair">
          <label>
            Format
            <select name="session_type">
              <option>TECHNICAL</option>
              <option>BEHAVIORAL</option>
              <option>SYSTEM_DESIGN</option>
            </select>
          </label>
          <label>
            Difficulty
            <select name="difficulty" defaultValue="MEDIUM">
              <option>EASY</option>
              <option>MEDIUM</option>
              <option>HARD</option>
            </select>
          </label>
        </div>
        <button disabled={start.isPending || !roles.data} className="primary">
          Start interview
        </button>
      </form>
      {error && <p role="alert">{error.message}</p>}
      {active && (
        <>
          <label>
            Practice history
            <select value={active.id} onChange={(e) => select(e.target.value)}>
              {history.data?.map((s, i) => (
                <option key={s.id} value={s.id}>
                  {i + 1}. {s.role_title} · {s.session_type} · {s.status}
                </option>
              ))}
            </select>
          </label>
          {active.summary_feedback && (
            <div className="panel" role="status">
              <h2>Practice report · {active.overall_score}/100</h2>
              <p>{active.summary_feedback}</p>
              <Link to="/learning">Plan your next practice</Link>
            </div>
          )}
          {active.questions.map((q) => (
            <div key={q.id} className="panel">
              <small>{q.difficulty}</small>
              <h2>{q.question_text}</h2>
              {q.user_answer ? (
                <>
                  <p>{q.user_answer}</p>
                  <b>
                    {q.score}/100 ·{' '}
                    {Object.entries(q.rubric_scores)
                      .map(([k, v]) => k + ' ' + v)
                      .join(' · ')}
                  </b>
                  <p>{q.ai_feedback}</p><Practice kind="answer" id={q.id}/>
                  <details>
                    <summary>Reference points</summary>
                    <p>{q.ideal_answer}</p>
                  </details>
                </>
              ) : (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    answer.mutate({
                      question_id: q.id,
                      answer: String(new FormData(e.currentTarget).get('answer')),
                    });
                  }}
                >
                  <label>
                    Your answer
                    <textarea rows={4} maxLength={8000} name="answer" required />
                  </label>
                  <button disabled={answer.isPending}>Submit answer</button>
                </form>
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}
