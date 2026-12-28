import { useState, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { tasksApi, TaskFilters as FilterType } from '@/services/api/tasks';
import { goalsApi } from '@/services/api/goals';
import { Task } from '@/types';
import { TaskCard } from '../components/TaskCard';
import { WorkEditor, useAllTasks } from '../../execution/WorkEditor';
import { TaskDetailModal } from '../components/TaskDetailModal';
import { TaskFilters } from '../components/TaskFilters';
import { CheckSquare, Plus } from 'lucide-react';

export function TasksPage() {
  const [editor, open] = useState<{ task?: Task; parent?: Task } | null>(null);
  const [sort, order] = useState('Deadline');
  const [selectedTask, setSelectedTask] = useState<Task | null>(null);
  const [filters, setFilters] = useState<FilterType>({});
  const [searchTerm, setSearchTerm] = useState('');
  const [activeTab, setActiveTab] = useState<'ALL' | 'TODAY' | 'UPCOMING' | 'COMPLETED'>('ALL');

  const queryClient = useQueryClient();

  const { data: tasks = [], isLoading: tasksLoading, error: loadError } = useAllTasks();
  const { data: goals = [] } = useQuery({
    queryKey: ['goals'],
    queryFn: () => goalsApi.list(),
  });

  const completeMutation = useMutation({
    mutationFn: (id: string) => tasksApi.complete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      for (const key of [
        'dashboard',
        'reminders',
        'activity',
        'goals',
        'my_skills',
        'skill_gaps',
        'learning_paths',
        'planner',
      ])
        queryClient.invalidateQueries({ queryKey: [key] });
      queryClient.invalidateQueries({ queryKey: ['skills'] });
      queryClient.invalidateQueries({ queryKey: ['productivity'] });
      queryClient.invalidateQueries({ queryKey: ['evidence'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      for (const key of [
        'dashboard',
        'reminders',
        'activity',
        'goals',
        'my_skills',
        'skill_gaps',
        'learning_paths',
        'planner',
      ])
        queryClient.invalidateQueries({ queryKey: [key] });
    },
  });

  // Client filtering for tab and search
  const filteredTasks = useMemo(() => {
    return tasks
      .filter((t) => {
        if (Object.entries(filters).some(([key, val]) => val && t[key as keyof Task] !== val))
          return false;
        const date = t.due_at ? new Date(t.due_at).toLocaleDateString('sv-SE') : '';
        const today = new Date().toLocaleDateString('sv-SE');
        if (activeTab === 'TODAY' && (date !== today || t.status === 'COMPLETED')) return false;
        if (activeTab === 'UPCOMING' && (date <= today || t.status === 'COMPLETED')) return false;
        if (activeTab === 'COMPLETED' && t.status !== 'COMPLETED') return false;
        // Search filter
        if (searchTerm.trim()) {
          const query = searchTerm.toLowerCase();
          const matchesTitle = t.title.toLowerCase().includes(query);
          const matchesDesc = t.description?.toLowerCase().includes(query);
          const matchesCat = t.category?.toLowerCase().includes(query);
          if (!matchesTitle && !matchesDesc && !matchesCat) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const ranks = ['URGENT', 'HIGH', 'MEDIUM', 'LOW'];
        if (sort === 'Priority') return ranks.indexOf(a.priority) - ranks.indexOf(b.priority);
        if (sort === 'Title') return a.title.localeCompare(b.title);
        if (sort === 'Newest') return b.created_at.localeCompare(a.created_at);
        if (sort === 'Duration') return a.estimated_minutes - b.estimated_minutes;
        return (a.due_at || 'z').localeCompare(b.due_at || 'z');
      });
  }, [tasks, activeTab, searchTerm, sort, filters]);
  const error = loadError || completeMutation.error || deleteMutation.error;

  return (
    <div className="space-y-6 max-w-6xl">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl md:text-3xl font-extrabold text-slate-100 tracking-tight flex items-center space-x-2.5">
            <CheckSquare className="w-6 h-6 text-brand-400" />
            <span>Tasks</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Execution backlog structured by priorities, goals, and estimated focus time.
          </p>
        </div>

        <button
          onClick={() => open({})}
          className="px-5 py-2.5 bg-brand-600 hover:bg-brand-500 text-white text-xs font-bold rounded-xl flex items-center space-x-2 shadow-lg shadow-brand-500/25 transition-all cursor-pointer shrink-0"
        >
          <Plus className="w-4 h-4" />
          <span>+ New Task</span>
        </button>
      </div>

      <div className="execution flex flex-wrap items-center gap-4">
        <label>
          Sort tasks
          <select value={sort} onChange={(e) => order(e.target.value)}>
            {['Deadline', 'Priority', 'Duration', 'Title', 'Newest'].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <small>{filteredTasks.length} tasks</small>
        {error && <p role="alert">{error.message}</p>}
      </div>
      <TaskFilters
        filters={filters}
        goals={goals}
        searchTerm={searchTerm}
        activeTab={activeTab}
        onFilterChange={setFilters}
        onSearchChange={setSearchTerm}
        onTabChange={setActiveTab}
      />

      {/* Tasks Grid */}
      {tasksLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="h-44 bg-slate-900/60 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : filteredTasks.length === 0 ? (
        <div className="py-16 text-center bg-slate-900/40 border border-dashed border-slate-800 rounded-3xl p-6 space-y-3">
          <CheckSquare className="w-10 h-10 text-slate-600 mx-auto mb-2" />
          <h3 className="text-base font-bold text-slate-200">No tasks yet.</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto">
            {searchTerm || Object.keys(filters).length > 0
              ? 'Try adjusting your filters or search query.'
              : 'Create your first task to get moving.'}
          </p>
          <button
            onClick={() => open({})}
            className="mt-2 px-5 py-2.5 bg-brand-600 hover:bg-brand-500 text-white text-xs font-bold rounded-xl shadow-md shadow-brand-500/25 transition-all cursor-pointer"
          >
            + New Task
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredTasks.map((task) => (
            <div
              key={task.id}
              id={task.id}
              className="grid content-start gap-2 min-w-0 scroll-mt-24 target:ring-2 target:ring-brand-400 rounded-2xl"
            >
              <TaskCard
                task={task}
                goals={goals}
                onSelect={setSelectedTask}
                onComplete={(id) => completeMutation.mutate(id)}
                onDelete={(id) => {
                  if (
                    window.confirm(
                      'Delete task? Subtasks become independent and prerequisite links are removed.',
                    )
                  )
                    deleteMutation.mutate(id);
                }}
              />
              <div className="execution px-2 text-sm space-y-2">
                {task.parent_id && <p>Part of {tasks.find((x) => x.id === task.parent_id)?.title}</p>}
                {task.milestone && <p className="text-amber-300">Goal milestone</p>}
                {task.recurrence && <p>Repeats {task.recurrence.toLowerCase()}</p>}
                {tasks.some((x) => x.parent_id === task.id) && (
                  <p>
                    Subtasks:{' '}
                    {tasks.filter((x) => x.parent_id === task.id && x.status === 'COMPLETED').length}/
                    {tasks.filter((x) => x.parent_id === task.id).length}
                  </p>
                )}
                {!!task.dependencies?.length && (
                  <p>
                    Requires{' '}
                    {tasks
                      .filter((x) => task.dependencies?.includes(x.id))
                      .map((x) => x.title + (x.status === 'COMPLETED' ? ' (done)' : ''))
                      .join(', ')}
                  </p>
                )}
                <div className="flex gap-4">
                  <button onClick={() => open({ task })}>Edit task</button>
                  {!task.recurrence && !['COMPLETED', 'CANCELLED'].includes(task.status) && (
                    <button onClick={() => open({ parent: task })}>Add subtask</button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {editor && <WorkEditor {...editor} tasks={tasks} goals={goals} close={() => open(null)} />}
      {/* Task Details Modal */}
      <TaskDetailModal
        task={selectedTask}
        isOpen={!!selectedTask}
        onClose={() => setSelectedTask(null)}
        onComplete={async (id) => {
          await completeMutation.mutateAsync(id).catch(() => undefined);
        }}
      />
    </div>
  );
}
