import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';
import type { Goal, Task } from '@/types';

export function useAllTasks() {
  return useQuery({
    queryKey: ['tasks', 'all-pages'],
    queryFn: async () => {
      const all: Task[] = [];
      while (true) {
        const page = await api.get<Task[]>('/tasks?limit=200&offset=' + all.length);
        all.push(...page);
        if (page.length < 200) return all;
      }
    },
  });
}

export function localInput(iso?: string) {
  if (!iso) return '';
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

type Props = {
  goals: Goal[];
  tasks: Task[];
  task?: Task;
  goal?: Goal;
  parent?: Task;
  milestoneFor?: Goal;
  close: () => void;
};
export function WorkEditor({ goals, tasks, task, goal, parent, milestoneFor, close }: Props) {
  const cache = useQueryClient();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  const record = goal || task;
  const done = task?.status === 'COMPLETED';
  const [repeat, setRepeat] = useState(task?.recurrence || '');
  const [milestone, setMilestone] = useState(!!(task?.milestone || milestoneFor));
  const skills = useQuery({
    queryKey: ['catalog'],
    enabled: !goal && !done,
    queryFn: () => api.get<{ id: string; name: string }[]>('/skills'),
  });
  const linked = useQuery({
    queryKey: ['tasks', 'linked', task?.id],
    enabled: !!task && !done,
    queryFn: () => api.get<string[]>('/tasks/' + task?.id + '/skills'),
  });
  const mutation = useMutation({
    mutationFn: async (form: FormData) => {
      const get = (k: string) => String(form.get(k) || '').trim();
      const base = {
        title: get('title'),
        description: get('description') || null,
        category: get('category') || null,
        priority: get('priority'),
        status: get('status') || (done ? 'COMPLETED' : 'TODO'),
      };
      if (goal)
        return api.patch('/goals/' + goal.id, {
          ...base,
          start_date: get('start') || null,
          target_date: get('target') || null,
        });
      const data = {
        ...base,
        estimated_minutes: Number(get('minutes')),
        actual_minutes: Number(get('actual')),
        due_at: get('due') ? new Date(get('due')).toISOString() : null,
        goal_id: get('goal') || null,
        milestone,
        parent_id: get('parent') || null,
        recurrence: repeat || null,
        dependencies: form.getAll('requires'),
        ...(done ? {} : { skill_ids: form.getAll('skill') }),
      };
      return task ? api.patch('/tasks/' + task.id, data) : api.post('/tasks', data);
    },
    onSuccess: async () => {
      await cache.invalidateQueries();
      close();
    },
  });
  const error = mutation.error || linked.error || skills.error;
  const available = tasks.filter((t) => t.id !== task?.id);
  const statuses = goal
    ? ['NOT_STARTED', 'IN_PROGRESS', 'ON_HOLD', 'COMPLETED']
    : ['TODO', 'PENDING', 'SCHEDULED', 'IN_PROGRESS', 'DEFERRED', 'CANCELLED', 'COMPLETED'];
  const heading = goal
    ? 'Edit goal'
    : task
      ? 'Edit task'
      : parent
        ? 'Add subtask'
        : milestoneFor
          ? 'Add milestone'
          : 'New task';
  return (
    <dialog
      ref={ref}
      onCancel={close}
      aria-label={heading}
      className="execution career w-[min(94vw,42rem)] text-slate-100 rounded-2xl bg-slate-900 backdrop:bg-black/70"
    >
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate(new FormData(e.currentTarget));
        }}
      >
        <div className="flex items-center justify-between">
          <h2>{heading}</h2>
          <button type="button" onClick={close}>
            Cancel
          </button>
        </div>
        <label>
          Title
          <input name="title" autoFocus required maxLength={255} defaultValue={record?.title} />
        </label>
        <label>
          Description
          <textarea name="description" defaultValue={record?.description || ''} />
        </label>
        <div className="pair">
          <label>
            Category
            <input name="category" maxLength={100} defaultValue={record?.category || ''} />
          </label>
          <label>
            Priority
            <select name="priority" defaultValue={record?.priority || 'MEDIUM'}>
              {['LOW', 'MEDIUM', 'HIGH', 'URGENT'].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Status
            <select name="status" disabled={done} defaultValue={record?.status || 'TODO'}>
              {statuses.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          {goal ? (
            <>
              <label>
                Start date
                <input name="start" type="date" defaultValue={goal.start_date || ''} />
              </label>
              <label>
                Target date
                <input name="target" type="date" defaultValue={goal.target_date || ''} />
              </label>
            </>
          ) : (
            <>
              <label>
                Goal
                <select
                  name="goal"
                  required={milestone}
                  defaultValue={task?.goal_id || parent?.goal_id || milestoneFor?.id || ''}
                >
                  <option value="">No goal</option>
                  {goals.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.title}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Estimate in minutes
                <input
                  name="minutes"
                  required
                  type="number"
                  min={1}
                  max={1440}
                  defaultValue={task?.estimated_minutes || 30}
                />
              </label>
              <label>
                Actual minutes
                <input
                  name="actual"
                  required
                  type="number"
                  min={0}
                  defaultValue={task?.actual_minutes || 0}
                />
              </label>
              <label>
                Deadline
                <input
                  name="due"
                  required={!!repeat}
                  type="datetime-local"
                  defaultValue={localInput(task?.due_at)}
                />
              </label>
              <label>
                Repeat
                <select disabled={done} value={repeat} onChange={(e) => setRepeat(e.target.value)}>
                  <option value="">Never</option>
                  {['DAILY', 'WEEKLY', 'MONTHLY'].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Parent task
                <select
                  name="parent"
                  disabled={!!repeat}
                  defaultValue={task?.parent_id || parent?.id || ''}
                >
                  <option value="">Independent task</option>
                  {available
                    .filter(
                      (t) =>
                        t.id === task?.parent_id ||
                        (!t.recurrence && !['COMPLETED', 'CANCELLED'].includes(t.status)),
                    )
                    .map((x) => (
                      <option key={x.id} value={x.id}>
                        {x.title}
                      </option>
                    ))}
                </select>
              </label>
              <label className="self-center">
                <input
                  type="checkbox"
                  checked={milestone}
                  onChange={(e) => setMilestone(e.target.checked)}
                />{' '}
                Goal milestone
              </label>
            </>
          )}
        </div>
        {!goal && (
          <>
            {repeat && (
              <small>
                Completing this occurrence creates the next one from its deadline. Repeats are
                independent tasks.
              </small>
            )}
            <details>
              <summary>Prerequisites · finish these first</summary>
              <div className="max-h-44 overflow-y-auto py-2 space-y-2">
                {available.map((x) => (
                  <label key={x.id}>
                    <input
                      name="requires"
                      value={x.id}
                      type="checkbox"
                      defaultChecked={task?.dependencies?.includes(x.id)}
                    />{' '}
                    {x.title}
                  </label>
                ))}
                {!available.length && <p>No other tasks</p>}
              </div>
            </details>
            {!done && (!task || linked.data) && (
              <details>
                <summary>Linked skills</summary>
                <div className="pair py-2">
                  {skills.data?.map((x) => (
                    <label key={x.id}>
                      <input
                        name="skill"
                        value={x.id}
                        type="checkbox"
                        defaultChecked={linked.data?.includes(x.id)}
                      />{' '}
                      {x.name}
                    </label>
                  ))}
                </div>
              </details>
            )}
          </>
        )}
        {error && <p role="alert">{error.message}</p>}
        <button
          className="primary"
          disabled={mutation.isPending || (!goal && !done && (!skills.data || (!!task && !linked.data)))}
        >
          Save {goal ? 'goal' : 'task'}
        </button>
      </form>
    </dialog>
  );
}
