import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { learningApi } from '@/services/api/learning';
import { settingsApi } from '@/services/api/settings';
import { goalsApi } from '@/services/api/goals';
import { SkillGapScanner } from '../components/SkillGapScanner';
import { RoadmapView } from '../components/RoadmapView';
import { BookOpen, Sparkles, Target, Compass } from 'lucide-react';

export function LearningPage() {
  const queryClient = useQueryClient();
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');

  const [goal, setGoal] = useState('');
  const [pathId, setPathId] = useState(new URLSearchParams(location.search).get('item')||'');
  const {data:goals=[]} = useQuery({queryKey:['goals'],queryFn:()=>goalsApi.list()});
  const { data: roles = [] } = useQuery({
    queryKey: ['roles'],
    queryFn: () => learningApi.getRoles(),
  });

  const { data: gapReport, isLoading: gapsLoading, isError: gapsError } = useQuery({
    queryKey: ['skill_gaps', selectedRoleId],
    queryFn: () => learningApi.getSkillGaps(selectedRoleId || undefined),
  });

  const { data: learningPaths = [], isLoading: pathsLoading } = useQuery({
    queryKey: ['learning_paths'],
    queryFn: () => learningApi.getPaths(),
  });

  const generateRoadmapMutation = useMutation({
    mutationFn: () =>
      learningApi.generateRoadmap({
        role_id: gapReport?.role_id, goal_id: goal || undefined,
      }),
    onSuccess: path => {
      setPathId(path.id);
      for (const key of ['learning_paths','goals','activity','productivity','evidence','skill_gaps','tasks']) {
        queryClient.invalidateQueries({queryKey:[key]});
      }
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const convertTaskMutation = useMutation({
    mutationFn: (itemId: string) => learningApi.convertToTask(itemId),
    onSuccess: () => {
      for (const key of ['learning_paths','goals','activity','productivity','evidence','skill_gaps','tasks']) {
        queryClient.invalidateQueries({queryKey:[key]});
      }
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const completeItemMutation = useMutation({
    mutationFn: (itemId: string) => learningApi.completeItem(itemId),
    onSuccess: () => {
      for (const key of ['learning_paths','goals','activity','productivity','evidence','skill_gaps','tasks']) {
        queryClient.invalidateQueries({queryKey:[key]});
      }
      queryClient.invalidateQueries({ queryKey: ['my_skills'] });
      queryClient.invalidateQueries({ queryKey: ['skill_gaps'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const paths = learningPaths.filter(p=>p.role_id===gapReport?.role_id);
  const activePath = paths.find(p=>p.id===pathId) || paths[0];
  const benchmark = useMutation({
    mutationFn: () => settingsApi.updateCareer({target_role:gapReport?.role_name}),
    onSuccess: () => queryClient.invalidateQueries(),
  });

  return (
    <div className="space-y-8 max-w-6xl">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl md:text-3xl font-extrabold text-slate-100 tracking-tight flex items-center space-x-2.5">
            <BookOpen className="w-6 h-6 text-brand-400" />
            <span>Skill Gap Scanner & Learning Roadmap</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Analyze capability deficits for your target role and transform gaps into executable tasks.
          </p>
        </div>

        {/* Role Selector */}
        {roles.length > 0 && (
          <div className="flex items-center space-x-2 shrink-0">
            <span className="text-xs text-slate-400 font-semibold uppercase">Role:</span>
            <select
              value={selectedRoleId || gapReport?.role_id || ''}
              onChange={(e) => {setSelectedRoleId(e.target.value);setPathId('');benchmark.reset();}}
              className="px-3.5 py-2 bg-slate-900 border border-slate-800 rounded-xl text-xs text-slate-200 font-medium focus:outline-none focus:border-brand-500"
            >
              {roles.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="execution panel flex flex-wrap items-end gap-4">
        <label>Link new roadmap to<select value={goal} onChange={e=>setGoal(e.target.value)}>
          <option value="">No goal</option>
          {goals.map(g=><option key={g.id} value={g.id}>{g.title}</option>)}
        </select></label>
        <button disabled={!gapReport || benchmark.isPending} onClick={()=>benchmark.mutate()}>
          {benchmark.isSuccess ? 'Saved as target role' : 'Use this role on my dashboard'}
        </button>
        {paths.length>1 && <label>Saved plans<select value={activePath?.id} onChange={e=>setPathId(e.target.value)}>
          {paths.map(p=><option key={p.id} value={p.id}>{p.title} · {new Date(p.created_at).toLocaleString()}</option>)}
        </select></label>}
        <p className="text-sm text-slate-400">Readiness compares demonstrated levels with role targets. High-priority gaps carry 1.5× weight. New plans use current gaps and skip basic drills for stronger skills.</p>
      </div>
      {(benchmark.isError || generateRoadmapMutation.isError || convertTaskMutation.isError || completeItemMutation.isError) &&
        <p role="alert">Could not save. Refresh the plan and check the selected role and goal.</p>}
      {gapsError ? <p role="alert">Could not load the role comparison. Please retry.</p> : gapsLoading || !gapReport ? (
        <div className="h-64 bg-slate-900/60 rounded-3xl animate-pulse" />
      ) : (
        <SkillGapScanner
          report={gapReport}
          onGenerateRoadmap={() => generateRoadmapMutation.mutate()}
          generatingRoadmap={generateRoadmapMutation.isPending}
        />
      )}

      {/* 2. Structured Roadmap View */}
      {activePath && (
        <RoadmapView
          path={activePath}
          onConvertToTask={async (id) => {
            convertTaskMutation.mutate(id);
          }}
          onCompleteItem={async (id) => {
            completeItemMutation.mutate(id);
          }}
        />
      )}
    </div>
  );
}
