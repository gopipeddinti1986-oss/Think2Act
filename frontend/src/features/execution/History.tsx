import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiClient } from '@/services/api/client';

interface Activity {
  id:string; occurred_at:string; title:string; description?:string; event_type:string;
}

export function History() {
  const item=new URLSearchParams(location.search).get("item")
  const selected=useQuery({queryKey:['activity','selected',item],enabled:!!item,queryFn:()=>apiClient<Activity>('/history-item/'+item)})
  const [offset,setOffset] = useState(0);
  const [kind,setKind] = useState('');
  const {data, isError} = useQuery({
    queryKey:['activity',kind,offset],
    queryFn:()=>apiClient<Activity[]>('/users/activity?limit=21&offset='+offset+(kind?'&event_type='+kind:'')),
  });
  return <section className="execution max-w-3xl mx-auto space-y-5">
    <div className="flex justify-between items-center">
      <h1 className="text-3xl font-bold">Activity history</h1><Link to="/progress">Analytics</Link>
    </div>
    {selected.data&&<article className="panel" id={selected.data.id}><h2>{selected.data.title}</h2><p>{selected.data.description}</p><time>{new Date(selected.data.occurred_at).toLocaleString()}</time></article>}
    <label>Show<select value={kind} onChange={e=>{setKind(e.target.value);setOffset(0);}}>
      <option value="">All activity</option><option value="THOUGHT_APPROVED">Approved thoughts</option>
      <option value="TASK_CREATED">Tasks created</option><option value="TASK_COMPLETED">Tasks completed</option>
      <option value="FOCUS_FINISHED">Focus sessions</option><option value="SCHEDULE_CREATED">Planned work</option>
    </select></label>
    {isError ? <p role="alert">Could not load activity.</p> : !data ? <p>Loading…</p> :
      !data.length ? <p>No activity yet.</p> : data.slice(0,20).map(a=><article key={a.id} className="panel space-y-2 break-words">
        <time className="text-xs text-brand-300">{new Date(/Z|[+-]\d\d:\d\d$/.test(a.occurred_at) ? a.occurred_at : a.occurred_at+'Z').toLocaleString()}</time>
        <h2 className="font-semibold">{a.title}</h2>
        {a.description && <p className="whitespace-pre-wrap text-slate-400 text-sm">{a.description}</p>}
      </article>)}
    <div className="flex justify-between"><button disabled={!offset} onClick={()=>setOffset(offset-20)}>Newer</button>
      <button disabled={!data || data.length<=20} onClick={()=>setOffset(offset+20)}>Older</button></div>
  </section>;
}
