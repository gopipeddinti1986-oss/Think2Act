import { useSearchParams } from 'react-router-dom';
import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { plannerApi, CreatePlannerEntryInput, AutoScheduleResponse } from '@/services/api/planner';
import { tasksApi } from '@/services/api/tasks';
import { MoveBlocks } from '../components/MoveBlocks';
import { PlannerTimeline } from '../components/PlannerTimeline';
import { ScheduleModal } from '../components/ScheduleModal';
import { Calendar, Plus, Sparkles, AlertTriangle, CheckCircle2 } from 'lucide-react';

export function PlannerPage() {
  const [params, setParams] = useSearchParams();
  const taskId = params.get('taskId') || undefined;
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState(() => new Date().toLocaleDateString('sv-SE'));
  const [autoScheduleData, setAutoScheduleData] = useState<AutoScheduleResponse | null>(null);

  const queryClient = useQueryClient();

  const { data: entries = [], isLoading } = useQuery({
    queryKey: ['planner', selectedDate], enabled: !!selectedDate,
    queryFn: () => {
      const start = new Date(`${selectedDate}T00:00:00`).toISOString();
      const end = new Date(`${selectedDate}T23:59:59.999`).toISOString();
      return plannerApi.list(start, end);
    },
  });

  const { data: tasks = [] } = useQuery({
    queryKey: ['tasks', 'active'],
    queryFn: () => tasksApi.list(),
    select: rows => rows.filter(t => ['TODO','IN_PROGRESS'].includes(t.status)),
  });

  const createMutation = useMutation({
    mutationFn: (data: CreatePlannerEntryInput) => plannerApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['planner'] });
      for (const key of ['dashboard','reminders','activity','goals']) queryClient.invalidateQueries({queryKey:[key]});
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => plannerApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['planner'] });
      for (const key of ['dashboard','reminders','activity','goals']) queryClient.invalidateQueries({queryKey:[key]});
    },
  });

  const suggest = useMutation({
    mutationFn: (date:string) => plannerApi.autoSchedule(date),
    onSuccess: data => setAutoScheduleData(data),
  });
  const confirm = useMutation({
    mutationFn: () => plannerApi.confirm(autoScheduleData!.suggestions),
    onSuccess: () => {
      setAutoScheduleData(null);
      for (const key of ['planner','dashboard','activity','reminders']) queryClient.invalidateQueries({queryKey:[key]});
    },
  });

  return (
    <div className="space-y-6">
      {/* Header & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-100 tracking-tight flex items-center space-x-2.5">
            <Calendar className="w-6 h-6 text-brand-400" />
            <span>Daily Execution Planner</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Allocate your priorities into realistic time blocks and avoid overload.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <button
            disabled={suggest.isPending || !selectedDate} onClick={()=>suggest.mutate(selectedDate)}
            className="px-4 py-2.5 bg-slate-900 hover:bg-slate-850 border border-brand-500/30 text-brand-300 text-xs font-semibold rounded-xl flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <Sparkles className="w-4 h-4 text-brand-400" />
            <span>Smart Auto-Plan</span>
          </button>
          <button
            onClick={() => setModalOpen(true)}
            className="px-4 py-2.5 bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold rounded-xl flex items-center space-x-2 shadow-lg shadow-brand-500/25 transition-all cursor-pointer shrink-0"
          >
            <Plus className="w-4 h-4" />
            <span>Schedule Block</span>
          </button>
        </div>
      </div>

      {/* Date selector & Daily Stats */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between p-4 bg-slate-900/60 border border-slate-800 rounded-2xl gap-4">
        <div className="flex items-center space-x-3">
          <label className="text-xs font-semibold text-slate-400 uppercase">Viewing Schedule for:</label>
          <input
            type="date"
            value={selectedDate}
            disabled={suggest.isPending || confirm.isPending} onChange={(e) => {setAutoScheduleData(null); setSelectedDate(e.target.value);}}
            className="px-3 py-1.5 bg-slate-950/60 border border-slate-800 rounded-xl text-xs text-slate-100 focus:outline-none focus:border-brand-500 font-medium"
          />
        </div>

        <div className="text-xs text-slate-400 flex items-center space-x-4">
          <span>{entries.length} Scheduled Blocks</span>
        </div>
      </div>

      {suggest.isError && <p role="alert">Could not plan this day. Check your availability in Settings.</p>}
      {confirm.isError && <p role="alert">The schedule changed. Regenerate the plan and try again.</p>}
      {autoScheduleData?.suggestions.length === 0 && <p>No open tasks fit the remaining work window. Choose another day or adjust your hours.</p>}
      {autoScheduleData && (
        <div className="bg-slate-900/90 border border-brand-500/40 rounded-2xl p-6 space-y-4 animate-in fade-in">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-brand-400 text-xs font-bold uppercase tracking-wider">
              <Sparkles className="w-4 h-4" />
              <span>Smart Schedule Generated</span>
            </div>
            {autoScheduleData.is_overloaded && (
              <div className="flex items-center space-x-1.5 text-amber-400 text-xs font-semibold px-2.5 py-1 bg-amber-500/10 border border-amber-500/20 rounded-full">
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Some tasks did not fit · {autoScheduleData.available_hours}h available</span>
              </div>
            )}
          </div>

          <div className="space-y-2">
            {autoScheduleData.suggestions.map((s, i) => (
              <div key={i} className="p-3 bg-slate-950/50 border border-slate-800 rounded-xl flex items-center justify-between text-xs">
                <div className="space-y-0.5">
                  <p className="font-semibold text-slate-200">{s.task_title}</p>
                  <p className="text-slate-500">
                    {new Date(s.start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} —{' '}
                    {new Date(s.end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </p>
                </div>
                <span className="font-bold text-[10px] px-2 py-0.5 rounded bg-brand-500/10 text-brand-400 border border-brand-500/20">
                  {s.priority}
                </span>
              </div>
            ))}
          </div>

          <div className="flex items-center space-x-3 pt-2">
            <button
              disabled={confirm.isPending || !autoScheduleData.suggestions.length} onClick={()=>confirm.mutate()}
              className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold rounded-xl shadow-lg shadow-brand-500/25 transition-all"
            >
              Accept All & Schedule
            </button>
            <button
              onClick={() => setAutoScheduleData(null)}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold rounded-xl transition-colors"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      <MoveBlocks key={selectedDate} entries={entries} date={selectedDate} onMove={d=>{setSelectedDate(d);setAutoScheduleData(null)}}/>
      {/* Timeline View */}
      {isLoading ? (
        <div className="space-y-4 pl-6">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-24 bg-slate-900/60 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : (
        <PlannerTimeline entries={entries} onDelete={(id) => deleteMutation.mutate(id)} />
      )}

      {createMutation.isError && <p role="alert">Could not schedule this block.</p>}
      {/* Schedule Modal */}
      <ScheduleModal
        key={String(modalOpen) + selectedDate + taskId}
        initialTaskId={taskId}
        initialDate={selectedDate}
        isOpen={modalOpen || !!taskId}
        tasks={tasks}
        onClose={() => { setModalOpen(false); setParams({}, {replace:true}); }}
        onSubmit={async (data) => {
          await createMutation.mutateAsync(data);
          setSelectedDate(new Date(data.start_at).toLocaleDateString("sv-SE"));
        }}
      />
    </div>
  );
}
