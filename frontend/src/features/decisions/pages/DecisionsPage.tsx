import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';
import { learningApi, Role } from '@/services/api/learning';
import { decisionsApi } from '@/services/api/decisions';
import { Link } from 'react-router-dom';

function Scenario({ roles, index, hours }: { roles: Role[]; index: number; hours: number }) {
  const [selected, choose] = useState(roles[index]?.id || roles[0].id);
  const report = useQuery({
    queryKey: ['scenario', selected],
    queryFn: () => learningApi.getSkillGaps(selected),
  });
  const data = report.data;
  const [weeks,project]=useState(4)
  const work = data?.gaps.reduce((sum, g) => sum + Math.ceil(g.gap / 10) * 2, 0) || 0;
  const [goal, created] = useState('');
  const plan = useMutation({
    mutationFn: async () => {
      const goal_id =
        goal ||
        (
          await api.post<{ id: string }>('/goals', {
            title: 'Prepare for ' + data?.role_name,
            category: 'CAREER',
          })
        ).id;
      created(goal_id);
      return learningApi.generateRoadmap({ role_id: selected, goal_id });
    },
  });
  return (
    <article className="panel">
      <label>
        Career path {index + 1}
        <select
          disabled={plan.isPending}
          value={selected}
          onChange={(e) => {
            choose(e.target.value);
            created('');
            plan.reset();
          }}
        >
          {roles.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
      </label>
      {data && (
        <>
          <label>Projection in weeks<input type="number" min="1" max="104" value={weeks} onChange={e=>project(Math.max(1,Math.min(104,+e.target.value)))}/></label>
          <p>With {hours*weeks} practice hours, distributing time in proportion to gaps covers {Math.min(100,Math.round(100*weeks*hours/Math.max(1,work)))}% of this plan. Actual skill growth depends on evidence.</p>
          <details><summary>Skill map and projected levels</summary>
          {data.gaps.map(g=><div className="py-2" key={g.skill_id}><strong>{g.skill_name}</strong><p>{g.current_level} to {Math.round(g.current_level+g.gap*Math.min(1,weeks*hours/Math.max(1,work)))} / target {g.required_level}</p><progress aria-label={g.skill_name} value={g.current_level} max={g.required_level}/></div>)}</details>
          <h2>
            {data.overall_readiness}% readiness · {Math.ceil(work / Math.max(1, hours))} weeks
          </h2>
          <p>
            {work} practice hours across {data.total_gaps} gaps
          </p>
          {data.gaps.slice(0, 3).map((g) => (
            <div key={g.skill_id}>
              <b>
                {g.skill_name} · {g.current_level}/{g.required_level}
              </b>
              <p>{g.recommended_action}</p>
            </div>
          ))}
          {plan.isSuccess ? (
            <Link to="/learning">View roadmap</Link>
          ) : (
            <button className="primary" disabled={plan.isPending} onClick={() => plan.mutate()}>
              {goal ? 'Retry roadmap' : 'Create goal and roadmap'}
            </button>
          )}
        </>
      )}
      {(report.error || plan.error) && <p role="alert">{(report.error || plan.error)?.message}</p>}
    </article>
  );
}

export function DecisionsPage() {
  const cache = useQueryClient();
  const roles = useQuery({ queryKey: ['roles'], queryFn: learningApi.getRoles });
  const decisions = useQuery({ queryKey: ['decisions'], queryFn: decisionsApi.list });
  const [id, pick] = useState(new URLSearchParams(location.search).get('item') || '');
  const active = decisions.data?.find((d) => d.id === id) || decisions.data?.[0];
  const [criteria, count] = useState(3);
  const [hours, set] = useState(5);
  const change = useMutation({
    mutationFn: (act: () => Promise<unknown>) => act(),
    onSuccess: () => cache.invalidateQueries(),
  });
  const goal = useMutation({
    mutationFn: (title: string) =>
      api.post('/goals', { title, description: active?.title, category: 'CAREER' }),
    onSuccess: () => cache.invalidateQueries(),
  });
  const error = roles.error || decisions.error || change.error || goal.error;
  return (
    <section className="execution career">
      <header>
        <h1>Compare career paths</h1>
        <p>
          Explore a practice schedule using your skill gaps. Each block of up to ten missing points gets
          two hours. This is a planning assumption.
        </p>
      </header>
      <label>
        Hours per week
        <input
          type="number"
          min="1"
          max="80"
          value={hours}
          onChange={(e) => set(Math.max(1, Math.min(80, +e.target.value)))}
        />
      </label>
      {!!roles.data?.length && (
        <div className="pair">
          {[0, 1].map((i) => (
            <Scenario key={i} roles={roles.data} index={i} hours={hours} />
          ))}
        </div>
      )}
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          change.mutate(async () => {
            const d = await decisionsApi.create({
              title: String(data.get('title')),
              options: data.getAll('option').map(String),
              criteria: data
                .getAll('criterion')
                .map((name, i) => ({ name: String(name), weight: Number(data.getAll('weight')[i]) })),
            });
            pick(d.id);
          });
        }}
      >
        <h2>Weigh a decision</h2>
        <label>
          Decision title
          <input name="title" required maxLength={255} />
        </label>
        <div className="pair">
          {['A', 'B'].map((k) => (
            <label key={k}>
              Option {k}
              <input name="option" required maxLength={150} />
            </label>
          ))}
        </div>
        <p>Choose weights from 1 to 5. Ratings start at 5 out of 10. The total is a weighted average.</p>
        <div className="pair">
          {Array.from({ length: criteria }, (_, i) => (
            <div className="pair" key={i}>
              <label>
                Criterion {i + 1}
                <input
                  required
                  name="criterion"
                  maxLength={100}
                  defaultValue={['Growth', 'Schedule fit', 'Interest'][i] || ''}
                />
              </label>
              <label>
                Weight {i + 1}
                <input name="weight" type="number" min={1} max={5} defaultValue={3} required />
              </label>
            </div>
          ))}
        </div>
        <div className="flex gap-4">
          <button type="button" disabled={criteria >= 12} onClick={() => count(criteria + 1)}>
            Add criterion
          </button>
          <button type="button" disabled={criteria === 1} onClick={() => count(criteria - 1)}>
            Remove last criterion
          </button>
        </div>
        <button disabled={change.isPending}>Save comparison</button>
      </form>
      {error && <p role="alert">{error.message}</p>}
      {active && (
        <>
          <label>
            Saved decisions
            <select value={active.id} onChange={(e) => pick(e.target.value)}>
              {decisions.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </select>
          </label>
          <p role="status">
            {active.recommended_option_id
              ? 'Highest weighted score: ' +
                active.options.find((o) => o.id === active.recommended_option_id)?.name
              : 'Equal scores. Adjust the ratings to compare your options.'}{' '}
            Higher ratings mean a better fit.
          </p>
          <div className="pair">
            {active.options.map((o) => (
              <article key={o.id} className="panel">
                <h2>
                  {o.name} · {o.total_score}/10
                </h2>
                {active.criteria.map((c) => (
                  <label key={c.id}>
                    {c.name} (weight {c.weight})
                    <select
                      disabled={change.isPending}
                      value={o.scores.find((s) => s.criterion_id === c.id)?.score ?? 5}
                      onChange={(e) => {
                        const score = +e.target.value;
                        change.mutate(() =>
                          decisionsApi.updateScore(active.id, {
                            option_id: o.id,
                            criterion_id: c.id,
                            score,
                          }),
                        );
                      }}
                    >
                      {Array.from({ length: 21 }, (_, i) => (
                        <option key={i}>{i / 2}</option>
                      ))}
                    </select>
                  </label>
                ))}
                <button disabled={goal.isPending} onClick={() => goal.mutate(o.name)}>
                  Turn into goal
                </button>
              </article>
            ))}
          </div>
          <form
            key={active.id}
            className="panel"
            onSubmit={(e) => {
              e.preventDefault();
              const fields = new FormData(e.currentTarget);
              change.mutate(() =>
                api.patch('/decisions/' + active.id + '/outcome', {
                  ...Object.fromEntries(fields),
                  review_date: fields.get('review_date') || null,
                }),
              );
            }}
          >
            <h2>Decision follow-up</h2>
            <label>
              Your choice
              <select name="chosen_option_id" required defaultValue={active.chosen_option_id || ''}>
                <option value="">Choose an option</option>
                {active.options.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Review date
              <input type="date" name="review_date" defaultValue={active.review_date || ''} />
            </label>
            <label>
              Outcome and lessons
              <textarea name="outcome" maxLength={5000} defaultValue={active.outcome || ''} />
            </label>
            <button disabled={change.isPending}>Save outcome</button>
            {active.chosen_option_id && (
              <p role="status">
                {active.outcome ? 'Outcome recorded' : 'Choice saved'}{' '}
                {active.review_date && ' / Review ' + active.review_date}
              </p>
            )}
          </form>
        </>
      )}
      {goal.isSuccess && <Link to="/goals">View saved goal</Link>}
    </section>
  );
}
