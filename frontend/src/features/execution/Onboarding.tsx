import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { skillsApi } from '@/services/api/skills';
import { apiClient } from '@/services/api/client';
import { settingsApi, UserSettingsData } from '@/services/api/settings';

export function Onboarding() {
  const settings = useQuery({queryKey:['settings'], queryFn:settingsApi.getSettings});
  if (!settings.data) return <p>{settings.isError ? 'Could not load preferences. Please reload.' : 'Loading preferences…'}</p>;
  return <Setup settings={settings.data}/>;
}

function Setup({settings}: {settings: UserSettingsData}) {
  const [step, setStep] = useState(1);
  const [form, setForm] = useState({
    user_mode: settings.user_mode, target_role: settings.target_role || '',
    goal: settings.career_goal || '', skill_ids: [] as string[],
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || settings.timezone,
    work_start_time: settings.work_start_time, work_end_time: settings.work_end_time,
    preferred_sprint_minutes: settings.preferred_sprint_minutes,
    reminders: settings.notification_preferences.execution_reminders ?? true,
  });
  const catalog = useQuery({queryKey:['catalog'], queryFn:() => skillsApi.getCatalog()});
  const cache = useQueryClient();
  const navigate = useNavigate();
  const save = useMutation({
    mutationFn: () => apiClient.post<{goal_id:string}>('/onboarding',form),
    onSuccess: async result => {
      await cache.invalidateQueries();
      navigate('/capture?goalId=' + result.goal_id, {replace:true});
    },
  });
  return <form className="execution max-w-2xl mx-auto space-y-6" onSubmit={e=>{
    e.preventDefault();
    if (step === 1) setStep(2);
    else save.mutate();
  }}>
    <p className="text-sm font-semibold text-brand-400">Setup · {step} of 2</p>
    <h1 className="text-3xl font-bold">{step === 1 ? 'What are you working toward?' : 'Make room for your goal'}</h1>
    {step === 1 ? <div className="panel space-y-5" key="goal">
      <label>Daily routine<select value={form.user_mode} onChange={e=>setForm({...form,user_mode:e.target.value as 'student'|'employee'})}>
        <option value="student">Student</option><option value="employee">Professional</option></select></label>
      <label>Target role<input required maxLength={100} placeholder="Backend developer" value={form.target_role} onChange={e=>setForm({...form,target_role:e.target.value})}/></label>
      <label>First goal<input required maxLength={200} placeholder="Build and publish my first API" value={form.goal} onChange={e=>setForm({...form,goal:e.target.value})}/></label>
      <fieldset><legend className="mb-3 text-sm">Skills you already use · optional, recorded as self-reported</legend>
        <div className="flex flex-wrap gap-2">{catalog.data?.map(s=><button key={s.id} type="button" className="chip"
          aria-pressed={form.skill_ids.includes(s.id)}
          onClick={()=>setForm({...form,skill_ids:form.skill_ids.includes(s.id) ? form.skill_ids.filter(id=>id!==s.id) : [...form.skill_ids,s.id]})}>{s.name}</button>)}</div>
      </fieldset>
    </div> : <div className="panel space-y-5" key="routine">
      <label>Time zone<input required value={form.timezone} onChange={e=>setForm({...form,timezone:e.target.value})}/></label>
      <div className="grid grid-cols-2 gap-3">
        <label>Available from<input type="time" required value={form.work_start_time} onChange={e=>setForm({...form,work_start_time:e.target.value})}/></label>
        <label>Until<input type="time" required value={form.work_end_time} onChange={e=>setForm({...form,work_end_time:e.target.value})}/></label>
      </div>
      <label>Preferred focus sprint in minutes<input type="number" required min={5} max={180} value={form.preferred_sprint_minutes || ''} onChange={e=>setForm({...form,preferred_sprint_minutes:Number(e.target.value)})}/></label>
      <label><input type="checkbox" checked={form.reminders} onChange={e=>setForm({...form,reminders:e.target.checked})}/> Show reminders while Think2Act is open</label>
    </div>}
    {save.isError && <p role="alert">Could not save. Check the time zone and make sure the end time is after the start.</p>}
    <div className="flex justify-between items-center">
      {step===2 ? <button type="button" onClick={()=>setStep(1)}>Back</button> : <Link to="/dashboard">Skip for now</Link>}
      <button className="primary" disabled={save.isPending}>{step===1 ? 'Continue' : 'Save and capture a thought'}</button>
    </div>
  </form>;
}
