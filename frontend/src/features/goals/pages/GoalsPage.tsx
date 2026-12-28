import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { goalsApi, CreateGoalInput } from '@/services/api/goals';
import { GoalModal } from '../components/GoalModal';
import { Target, Plus, Trash2, Calendar, Tag, CheckCircle2 } from 'lucide-react';
import { formatDate } from '@/lib/utils';

import { WorkEditor, useAllTasks } from '../../execution/WorkEditor';
import type { Goal, Task } from '@/types';
import { tasksApi } from '@/services/api/tasks';

export function GoalsPage() {
  const [editor, open] = useState<{ goal?: Goal; milestoneFor?: Goal; task?: Task } | null>(null);
  const { data: tasks = [] } = useAllTasks();
  const finish = useMutation({
    mutationFn: (id: string) => tasksApi.complete(id),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const [modalOpen, setModalOpen] = useState(false);
  const queryClient = useQueryClient();

  const { data: goals = [], isLoading } = useQuery({
    queryKey: ['goals'],
    queryFn: () => goalsApi.list(),
  });

  const createMutation = useMutation({
    mutationFn: (data: CreateGoalInput) => goalsApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['goals'] });
      queryClient.invalidateQueries();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => goalsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['goals'] });
      queryClient.invalidateQueries();
    },
  });

  const priorityColor = {
    LOW: 'bg-slate-800 text-slate-400 border-slate-700',
    MEDIUM: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
    HIGH: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
    URGENT: 'bg-rose-500/10 text-rose-400 border-rose-500/20',
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-100 tracking-tight flex items-center space-x-2.5">
            <Target className="w-6 h-6 text-brand-400" />
            <span>High-Level Goals</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Define target career outcomes, milestone ambitions, and skill horizons.
          </p>
        </div>

        <button
          onClick={() => setModalOpen(true)}
          className="px-4 py-2.5 bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold rounded-xl flex items-center space-x-2 shadow-lg shadow-brand-500/25 transition-all cursor-pointer shrink-0"
        >
          <Plus className="w-4 h-4" />
          <span>New Goal</span>
        </button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-44 bg-slate-900/60 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : goals.length === 0 ? (
        <div className="py-16 text-center bg-slate-900/40 border border-dashed border-slate-800 rounded-2xl">
          <Target className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-200">No Goals Created Yet</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto mt-1">
            Goals serve as the anchor for all your tasks, focus sessions, and skill improvements.
          </p>
          <button
            onClick={() => setModalOpen(true)}
            className="mt-4 px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold rounded-xl transition-all"
          >
            Create Your First Goal
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {goals.map((goal) => (
            <div
              key={goal.id}
              id={goal.id}
              className="bg-slate-900/70 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between hover:border-slate-700 transition-all group shadow-sm"
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-3">
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase border ${
                      priorityColor[goal.priority] || 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {goal.priority}
                  </span>
                  <button
                    onClick={() => {
                      if (window.confirm('Delete this goal and keep its tasks?'))
                        deleteMutation.mutate(goal.id);
                    }}
                    className="text-slate-500 hover:text-rose-400 p-1 transition-colors "
                    title="Delete Goal"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                <div className="execution flex gap-3 text-xs mb-3">
                  <button onClick={() => open({ goal })}>Edit goal</button>
                  <button onClick={() => open({ milestoneFor: goal })}>Add milestone</button>
                </div>
                <h3 className="text-base font-bold text-slate-100">{goal.title}</h3>
                <p className="text-xs text-slate-300 my-2">
                  {goal.status} - {goal.calculated_progress}% complete{' '}
                  {goal.target_date && ' - Due ' + goal.target_date}
                </p>
                <progress
                  aria-label="Goal progress"
                  value={goal.calculated_progress}
                  max="100"
                  className="w-full accent-indigo-500"
                />
                {tasks
                  .filter((t) => t.goal_id === goal.id && t.milestone)
                  .map((t) => (
                    <div key={t.id} className="execution flex justify-between gap-2 py-2 text-sm">
                      <button onClick={() => open({ task: t })}>{t.title}</button>
                      {t.status === 'COMPLETED' ? (
                        'Done'
                      ) : (
                        <button disabled={finish.isPending} onClick={() => finish.mutate(t.id)}>
                          Complete
                        </button>
                      )}
                    </div>
                  ))}
                {goal.description && (
                  <p className="text-xs text-slate-400 mt-2 line-clamp-3 leading-relaxed">
                    {goal.description}
                  </p>
                )}
              </div>

              <div className="pt-4 mt-4 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-500">
                <div className="flex items-center space-x-1.5">
                  <Tag className="w-3.5 h-3.5" />
                  <span>{goal.category || 'General'}</span>
                </div>
                <div className="flex items-center space-x-1.5">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{formatDate(goal.created_at)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {finish.error && <p role="alert">{finish.error.message}</p>}
      {editor && <WorkEditor {...editor} goals={goals} tasks={tasks} close={() => open(null)} />}
      <GoalModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSubmit={async (data) => {
          await createMutation.mutateAsync(data);
        }}
      />
    </div>
  );
}
