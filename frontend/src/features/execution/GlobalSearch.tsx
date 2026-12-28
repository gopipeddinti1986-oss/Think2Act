import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { apiClient } from '@/services/api/client';

type Hit = { page: string; id: string; title: string; detail: string };
export function GlobalSearch() {
  useEffect(() => {
    const id = new URLSearchParams(location.search).get('item');
    if (!id) return;
    const observer = new MutationObserver(() => {
      const node = document.getElementById(id);
      if (node) {
        node.scrollIntoView({ block: 'center' });
        observer.disconnect();
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    const timer = setTimeout(() => observer.disconnect(), 8000);
    return () => {
      observer.disconnect();
      clearTimeout(timer);
    };
  }, []);
  const dialog = useRef<HTMLDialogElement>(null);
  const [input, change] = useState('');
  const [term, set] = useState('');
  useEffect(() => {
    const timer = setTimeout(() => set(input.trim()), 220);
    return () => clearTimeout(timer);
  }, [input]);
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        dialog.current?.showModal();
      }
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);
  const results = useQuery({
    queryKey: ['search', term],
    enabled: !!term,
    queryFn: () => apiClient.get<Hit[]>('/search?q=' + encodeURIComponent(term)),
  });
  return (
    <>
      <button
        title="Search (Ctrl+K)"
        aria-label="Search workspace"
        onClick={() => dialog.current?.showModal()}
      >
        <Search size={19} />
      </button>
      <dialog
        ref={dialog}
        aria-label="Workspace search"
        className="execution w-[min(94vw,36rem)] rounded-2xl bg-slate-900 text-white p-5 backdrop:bg-black/70"
      >
        <div className="flex justify-between mb-3">
          <b>Search workspace</b>
          <button onClick={() => dialog.current?.close()}>Close search</button>
        </div>
        <input
          type="search"
          aria-label="Search terms"
          autoFocus
          maxLength={100}
          value={input}
          placeholder="Tasks, goals, jobs, decisions and more"
          onChange={(e) => change(e.target.value)}
        />
        <div className="max-h-[55vh] overflow-auto mt-3">
          {results.error && <p role="alert">{results.error.message}</p>}
          {results.isFetching && <p role="status">Searching…</p>}
          {results.data?.length === 0 && <p role="status">No matches found</p>}
          {results.data?.map((hit) => (
            <a
              key={hit.page + hit.id}
              className="block border-t border-slate-700 py-3 break-words"
              href={'/' + hit.page + '?item=' + hit.id + '#' + hit.id}
              onClick={(e) => {
                e.preventDefault();
                window.location.assign(e.currentTarget.href);
                dialog.current?.close();
              }}
            >
              <small className="uppercase tracking-wider">{hit.page}</small>
              <div>{hit.title}</div>
              <small className="text-slate-300">{hit.detail}</small>
            </a>
          ))}
        </div>
      </dialog>
    </>
  );
}
