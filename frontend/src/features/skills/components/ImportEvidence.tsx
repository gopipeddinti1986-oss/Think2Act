import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';

interface Item {
  key: string;
  title: string;
  url: string;
  skill: string;
  imported: boolean;
}
interface Results {items: Item[]; added: number}

export function ImportEvidence() {
  const [platform, setPlatform] = useState('github');
  const [links, setLinks] = useState('');
  const [handle, setHandle] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const cache = useQueryClient();
  const request = useMutation({
    mutationFn: (apply: boolean) => apiClient.post<Results>(apply ? '/imports/apply' : '/imports/preview',
      {platform, handle: platform==='leetcode'?'self':handle.trim(), links:platform==='leetcode'?links:'', selected: apply ? selected : []}),
    onSuccess: async res => {
      setSelected([]);
      if (res.added) await cache.invalidateQueries();
    },
  });
  const reset = () => {request.reset(); setSelected([]);};
  return <details className="execution panel">
    <summary className="font-semibold cursor-pointer text-brand-300">Import public coding activity</summary>
    <p className="my-3 text-sm text-slate-400">Preview up to 50 recent original public GitHub repositories or accepted problems from your last 100 Codeforces submissions. Only select work you did. Public handles and inferred skills are unverified.</p>
    <form className="flex flex-wrap gap-3 items-end" onSubmit={e=>{e.preventDefault();request.mutate(false);}}>
      <label>Source<select disabled={request.isPending} value={platform} onChange={e=>{setPlatform(e.target.value);reset();}}>
        <option value="github">GitHub</option><option value="codeforces">Codeforces</option><option value="leetcode">LeetCode links</option>
      </select></label>
      {platform==='leetcode' ? <label className="flex-1 min-w-48">Solved problems (self-reported)
        <textarea required rows={3} maxLength={16000} value={links} disabled={request.isPending}
          placeholder="https://leetcode.com/problems/two-sum/" onChange={e=>{setLinks(e.target.value);reset();}}/>
        <span className="text-xs text-slate-400">One public problem URL per line, up to 50. No account access or submission verification.</span>
      </label> : <label>Public handle<input disabled={request.isPending} required maxLength={39} value={handle}
        onChange={e=>{setHandle(e.target.value);reset();}}/></label>}
      <button className="primary" disabled={request.isPending}>{request.isPending ? 'Checking…' : 'Preview'}</button>
    </form>
    {request.isError && <p role="alert" className="mt-3">{platform==='leetcode'?'Check each problem link and remove query strings.':'Check the public handle and try again. The source may be temporarily unavailable.'}</p>}
    {request.data && <div className="mt-4 space-y-3">
      {!request.data.items.length && <p>No eligible activity found.</p>}
      {request.data.added > 0 && <p role="status">Imported {request.data.added} records. Skill estimates updated.</p>}
      <div className="max-h-80 overflow-auto">
        {request.data.items.map(item=><div key={item.key} className="flex items-center gap-3 py-2 border-b border-slate-800">
          <input type="checkbox" aria-label={item.title} disabled={item.imported} checked={item.imported || selected.includes(item.key)}
            onChange={e=>setSelected(e.target.checked ? [...selected,item.key] : selected.filter(v=>v!==item.key))}/>
          <div className="min-w-0"><a href={item.url} target="_blank" rel="noreferrer" className="break-all">{item.title}</a>
            <p className="text-xs text-slate-400">{item.skill}{item.imported ? ' · Imported' : ''}</p></div>
        </div>)}
      </div>
      {!!selected.length && <button className="primary" disabled={request.isPending} onClick={()=>request.mutate(true)}>Import selected ({selected.length})</button>}
    </div>}
  </details>;
}
