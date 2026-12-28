import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { useAuth } from '@/hooks/useAuth';

interface Reminder { task_id:string; kind:string; title:string; at:string }
const key = (r:Reminder)=>[r.task_id,r.kind,r.at].join('/');
export function Reminders() {
  const {user} = useAuth();
  const [open,setOpen] = useState(false);
  const storage = 'dismissed-reminders-' + user?.id;
  const [dismissed,setDismissed] = useState<string[]>(()=>JSON.parse(localStorage.getItem(storage)||'[]'));
  const {data=[],isError} = useQuery({queryKey:['reminders', user?.id], queryFn:()=>apiClient<Reminder[]>('/reminders'),
    refetchInterval:30000, refetchOnWindowFocus:true});
  const items = data.filter(r=>!dismissed.includes(key(r)));
  const latest = items[0];
  const [toast,setToast] = useState(false);
  useEffect(()=>{
    if(!latest) return;
    if (open) return;
    setToast(true);
    const timeout = window.setTimeout(()=>setToast(false),8000);
    return ()=>window.clearTimeout(timeout);
  },[latest && key(latest)]);
  function dismiss(item:Reminder) {
    const next = [...dismissed,key(item)].slice(-250);
    setDismissed(next);
    localStorage.setItem(storage,JSON.stringify(next));
  }
  return <>
    <button aria-label="Reminders" aria-expanded={open} className="flex gap-1 items-center p-2" onClick={()=>{setOpen(!open);setToast(false);}}>
      <Bell size={19}/>{items.length>0 && <span className="text-xs text-brand-300">{items.length}</span>}
    </button>
    {toast && latest && !open && <button role="status" onClick={()=>{setToast(false);setOpen(true);}}
      className="absolute right-3 top-16 p-4 rounded-xl text-sm bg-brand-700 max-w-[90vw]">{latest.kind} · {latest.title}</button>}
    {open && <section className="execution panel absolute top-16 right-2 w-96 max-w-[95vw] max-h-[72vh] overflow-y-auto shadow-xl">
      <div className="flex justify-between"><strong>Reminders</strong><button onClick={()=>setOpen(false)}>Close</button></div>
      {isError ? <p>Could not load reminders.</p> : !items.length && <p className="my-4 text-sm text-slate-400">Nothing due soon.</p>}
      {items.map((item,i)=><article key={i} className="py-4 border-b border-slate-700 space-y-2">
        <p className="text-xs text-amber-300">{item.kind} · {new Date(item.at).toLocaleString()}</p>
        <p className="break-words">{item.title}</p>
        <div className="flex gap-4 text-sm"><Link onClick={()=>setOpen(false)} to={'/focus?taskId='+item.task_id}>Focus</Link>
          <Link onClick={()=>setOpen(false)} to={'/planner?taskId='+item.task_id}>Plan</Link>
          <button onClick={()=>dismiss(item)}>Dismiss</button></div>
      </article>)}
      <Link className="inline-block mt-3 text-sm" onClick={()=>setOpen(false)} to="/settings">Reminder settings</Link>
    </section>}
  </>;
}
