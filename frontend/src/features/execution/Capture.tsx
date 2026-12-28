import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { goalsApi } from '@/services/api/goals';
import { skillsApi } from '@/services/api/skills';
import { settingsApi } from '@/services/api/settings';
import { tasksApi } from '@/services/api/tasks';
import { apiClient } from '@/services/api/client';
import { Task } from '@/types';

interface Draft {
  title:string; priority:string; estimated_minutes:number; goal_id:string; skill:string; due:string;
}

export function Capture() {
  const [params] = useSearchParams();
  const cache = useQueryClient();
  const [text, setText] = useState('');
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [error, setError] = useState('');
  const {data:goals=[]} = useQuery({queryKey:['goals'],queryFn:()=>goalsApi.list()});
  const {data:skills=[]} = useQuery({queryKey:['catalog'],queryFn:()=>skillsApi.getCatalog()});
  const {data:settings} = useQuery({queryKey:['settings'],queryFn:settingsApi.getSettings});
  const {data:tasks=[]} = useQuery({queryKey:['tasks','active'],queryFn:()=>tasksApi.list()});

  function draft(title:string):Draft {
    const name = title.toLowerCase();
    const match = skills.find(s=>name.includes(s.name.split(' ')[0].toLowerCase()) ||
      (name.includes('dsa') && s.category==='DSA'));
    const minutes = name.match(/\b(\d+)\s*(min(?:ute)?s?|hours?|hrs?)\b/);
    return {
      title, priority:/\b(urgent|asap|today|tonight)\b/.test(name) ? 'HIGH' : 'MEDIUM',
      goal_id:params.get('goalId') || '', skill:match?.id || '', due:'',
      estimated_minutes:minutes ? Number(minutes[1])*(minutes[2].startsWith('h')?60:1) : settings?.preferred_sprint_minutes || 45,
    };
  }
  function generate() {
    const seen = new Set<string>();
    const parts = text.split(/[\n;,]+|[.!?]\s+|\s+(?:and then|then|and)\s+(?=(?:apply|finish|study|prepare|review|update|build|learn|practice|complete|send|call|read|write|test|solve|fix|plan|work|start|create|do|submit|schedule|research|revise|clean|buy|go|make)\b)/i)
      .map(t=>t.trim().replace(/^[-*•]\s*|^(?:and\s+)?(?:i\s+(?:need to|should|want to|must)\s+)?(?:and\s+)?/i,'').replace(/[.!?]$/,'').trim())
      .filter(t=>t && !seen.has(t.toLowerCase()) && seen.add(t.toLowerCase()));
    if (!parts.length || parts.length>30) {setError('Use between 1 and 30 actions.'); return;}
    setError('');
    setDrafts(parts.map(draft));
  }
  const change = (i:number, fields:Partial<Draft>) => setDrafts(rows=>rows.map((d,j)=>i===j ? {...d,...fields}:d));
  const save = useMutation({
    mutationFn:()=>apiClient.post<Task[]>('/thoughts',{text,tasks:drafts.map(({skill, due, goal_id, ...d})=>({
      ...d, title:d.title.trim(), goal_id:goal_id || null, skill_ids:skill?[skill]:[], due_at:due?new Date(due).toISOString():null,
    }))}),
    onSuccess:()=>cache.invalidateQueries(),
  });
  if (save.data) return <section className="execution panel space-y-5">
    <h1 className="text-2xl font-bold">Saved {save.data.length} {save.data.length===1?'task':'tasks'}</h1>
    {save.data.map(t=><div key={t.id} className="flex justify-between gap-3"><span>{t.title}</span><Link to={'/planner?taskId='+t.id}>Schedule</Link></div>)}
    <div className="flex flex-wrap items-center gap-5"><Link className="primary" to="/planner">Plan my day</Link><Link to="/tasks">All tasks</Link>
      <button onClick={()=>{save.reset();setText('');setDrafts([]);}}>Capture another</button></div>
  </section>;
  return <section className="execution space-y-6 max-w-4xl mx-auto">
    <h1 className="font-bold text-3xl">What’s on your mind?</h1>
    <div className="panel space-y-4">
      <textarea rows={4} maxLength={4000} value={text} aria-label="Thought" disabled={!!drafts.length}
        placeholder="I need to study Python for 30 minutes, finish my project and update my resume."
        onChange={e=>setText(e.target.value)}/>
      <p className="text-sm text-slate-400">Separate actions with commas or new lines. Local rules suggest tasks and estimates. Only approved work is saved.</p>
      {drafts.length ? <button onClick={()=>setDrafts([])}>Edit original thought</button> :
        <button className="primary" disabled={!text.trim()} onClick={generate}>Generate tasks</button>}
      {error && <p role="alert">{error}</p>}
    </div>
    {!!drafts.length && <form className="space-y-4" onSubmit={e=>{e.preventDefault();save.mutate();}}>
      {drafts.map((d,i)=><fieldset key={i} className="panel space-y-4">
        <div className="flex justify-between"><strong>Task {i+1}</strong><button type="button" onClick={()=>setDrafts(drafts.filter((_,j)=>j!==i))}>Remove</button></div>
        <label>Action<input required maxLength={255} value={d.title} onChange={e=>change(i,{title:e.target.value})}/></label>
        {tasks.some(t=>t.status!=='COMPLETED' && t.title.toLowerCase()===d.title.trim().toLowerCase()) && <p className="text-amber-300">An open task already has this title.</p>}
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <label>Goal<select value={d.goal_id} onChange={e=>change(i,{goal_id:e.target.value})}><option value="">No goal</option>{goals.map(g=><option key={g.id} value={g.id}>{g.title}</option>)}</select></label>
          <label>Skill<select value={d.skill} onChange={e=>change(i,{skill:e.target.value})}><option value="">No skill</option>{skills.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
          <label>Priority<select value={d.priority} onChange={e=>change(i,{priority:e.target.value})}>{['LOW','MEDIUM','HIGH','URGENT'].map(p=><option key={p}>{p}</option>)}</select></label>
          <label>Minutes<input type="number" required min={1} max={1440} value={d.estimated_minutes||''} onChange={e=>change(i,{estimated_minutes:Number(e.target.value)})}/></label>
          <label>Deadline<input type="datetime-local" value={d.due} onChange={e=>change(i,{due:e.target.value})}/></label>
        </div>
      </fieldset>)}
      {save.isError && <p role="alert">Could not save. Check task titles, duplicate actions and durations.</p>}
      <div className="flex justify-between"><button type="button" disabled={drafts.length>=30} onClick={()=>setDrafts([...drafts,draft('')])}>+ Add action</button>
        <button className="primary" disabled={save.isPending}>Approve and save {drafts.length}</button></div>
    </form>}
  </section>;
}
