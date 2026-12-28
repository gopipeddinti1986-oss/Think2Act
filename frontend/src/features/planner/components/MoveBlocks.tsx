import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import type { PlannerEntry } from '@/services/api/planner';
import { localInput } from '../../execution/WorkEditor';

export function MoveBlocks({
  entries,
  date,
  onMove,
}: {
  entries: PlannerEntry[];
  date: string;
  onMove: (date: string) => void;
}) {
  const cache = useQueryClient();
  const missed = useQuery({
    queryKey: ['planner', 'missed'],
    queryFn: () => apiClient.get<PlannerEntry[]>('/missed-blocks'),
  });
  const all = [
    ...new Map(
      [...entries, ...(missed.data || [])]
        .filter(
          (e) =>
            !['CANCELLED', 'COMPLETED'].includes(e.status) &&
            !['CANCELLED', 'COMPLETED'].includes(e.task?.status || ''),
        )
        .map((e) => [e.id, e]),
    ).values(),
  ];
  const [id, select] = useState('');
  const active = all.find((e) => e.id === id) || all[0];
  const [time, setTime] = useState('09:00');
  const [day, setDay] = useState(date);
  const [over, setOver] = useState('');
  const move = useMutation({
    mutationFn: async ({ entry, at }: { entry: PlannerEntry; at: string }) => {
      const start = new Date(day + 'T' + at);
      const duration = Date.parse(entry.end_at) - Date.parse(entry.start_at);
      if (!day || !at || !Number.isFinite(+start) || localInput(start.toISOString()) !== day + 'T' + at)
        throw Error('Select a valid local date and time.');
      await apiClient.patch('/planner/' + entry.id, {
        start_at: start.toISOString(),
        end_at: new Date(+start + duration).toISOString(),
        status: 'SCHEDULED',
      });
    },
    onSuccess: async () => {
      onMove(day);
      await cache.invalidateQueries();
    },
  });
  if (missed.error) return <p role="alert">{missed.error.message}</p>;
  if (!active) return null;
  return (
    <section className="execution career">
      <div className="panel">
        <h2>Move a block</h2>
        <p>Drag a block onto an hour or choose an exact time below. Duration stays the same.</p>
        <div className="flex flex-wrap gap-2">
          {all.map((e) => (
            <button
              key={e.id}
              className="chip max-w-full"
              aria-pressed={e.id === active.id}
              draggable
              onDragStart={(ev) => {
                select(e.id);
                ev.dataTransfer.setData('text/plain', e.id);
              }}
              onClick={() => select(e.id)}
            >
              {missed.data?.some((x) => x.id === e.id) ? 'Missed · ' : ''}
              {e.task?.title} · {new Date(e.start_at).toLocaleString()}
            </button>
          ))}
        </div>
        <div className="pair">
          <label>
            Move to date
            <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
          </label>
          <label>
            Move to time
            <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
          </label>
        </div>
        <div className="grid grid-cols-4 sm:grid-cols-8 gap-1">
          {Array.from({ length: 24 }, (_, i) => {
            const at = String(i).padStart(2, '0') + ':00';
            return (
              <button
                className={'w-full py-2 rounded-lg ' + (over === at ? 'bg-brand-600' : 'bg-slate-800')}
                key={at}
                disabled={move.isPending}
                onClick={() => setTime(at)}
                onDragOver={(e) => {
                  e.preventDefault();
                  setOver(at);
                }}
                onDragLeave={() => setOver('')}
                onDrop={(e) => {
                  e.preventDefault();
                  setOver('');
                  const entry = all.find((x) => x.id === e.dataTransfer.getData('text/plain'));
                  if (entry && !move.isPending) {
                    setTime(at);
                    move.mutate({ entry, at });
                  }
                }}
              >
                {at}
              </button>
            );
          })}
        </div>
        <button
          className="primary"
          disabled={move.isPending || !day || !time}
          onClick={() => move.mutate({ entry: active, at: time })}
        >
          Move selected block
        </button>
        {move.error && <p role="alert">{move.error.message}</p>}
        {move.isSuccess && <p role="status">Block moved</p>}
      </div>
    </section>
  );
}
