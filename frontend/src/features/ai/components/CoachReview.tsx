import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { Link } from 'react-router-dom';

type Review = {
  week: { completed: number; focus_hours: number; average: number };
  recommendations: string[];
  next_blocks: { task_title: string; start_at: string }[];
  settings: { permission: string; local_only: boolean; memory: string; daily_minutes: number };
};
export function CoachReview() {
  const cache = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ['coachReview'],
    queryFn: () => apiClient.get<Review>('/ai/review'),
    staleTime: 60000,
  });
  const save = useMutation({
    mutationFn: (form: FormData) =>
      apiClient.put('/ai/preferences', {
        ...Object.fromEntries(form),
        local_only: form.has('local_only'),
      }),
    onSuccess: () => cache.invalidateQueries(),
  });
  return (
    <details className="execution panel">
      <summary className="cursor-pointer font-semibold">Weekly review and coach preferences</summary>
      {error && <p role="alert">{error.message}</p>}
      {data && (
        <div className="career mt-4">
          <h2>Last seven days</h2>
          <p>
            {data.week.completed} tasks completed · {data.week.focus_hours} hours focused ·{' '}
            {data.week.average}/100 average
          </p>
          {data.recommendations.map((r) => (
            <p key={r}>{r}</p>
          ))}
          {data.next_blocks.map((b) => (
            <p key={b.start_at}>
              {new Date(b.start_at).toLocaleString()} — {b.task_title}
            </p>
          ))}
          <Link to="/planner">Review schedule in Planner</Link>
          <p>Try “Create a roadmap” or “Break down” followed by the name of an active goal.</p>
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate(new FormData(e.currentTarget));
            }}
          >
            <label>
              Remember across conversations
              <textarea name="memory" maxLength={800} defaultValue={data.settings.memory} />
            </label>
            <small>
              Clear and save to forget. Notes are included with remote requests unless local only is
              enabled.
            </small>
            <label>
              Coach permissions
              <select name="permission" defaultValue={data.settings.permission}>
                <option value="advice">Advice only</option>
                <option value="drafts">Propose new tasks only</option>
                <option value="proposals">Propose all supported actions for approval</option>
              </select>
            </label>
            <label>
              Daily planner budget in minutes
              <input
                name="daily_minutes"
                type="number"
                min={15}
                max={1440}
                required
                defaultValue={data.settings.daily_minutes}
              />
            </label>
            <label>
              <input type="checkbox" name="local_only" defaultChecked={data.settings.local_only} /> Use
              local coach only
            </label>
            <button className="primary" disabled={save.isPending}>
              Save preferences
            </button>
            {save.error && <p role="alert">{save.error.message}</p>}
            {save.isSuccess && <p role="status">Preferences saved</p>}
          </form>
        </div>
      )}
    </details>
  );
}
