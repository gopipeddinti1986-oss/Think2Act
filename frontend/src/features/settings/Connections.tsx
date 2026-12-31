import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';

type Providers = { enabled: string[]; push_key: string; email: boolean };
type State = {
  links: Record<string, { handle?: string; synced?: string }>;
  settings: Record<string, boolean>;
};
function useProviders() {
  return useQuery({
    queryKey: ['providers'],
    queryFn: () => api.get<Providers>('/connections/providers'),
  });
}

async function start(name: string) {
  const res = await api.post<{ url: string; state: string }>('/connections/' + name + '/start');
  sessionStorage.setItem('link-state', res.state);
  sessionStorage.setItem('link-name', name);
  location.assign(res.url);
}

export function GoogleLogin() {
  const { data } = useProviders();
  const go = useMutation({ mutationFn: () => start('login') });
  return data?.enabled.includes('login') ? (
    <>
      <button
        type="button"
        className="w-full p-3 rounded-xl border border-slate-600"
        onClick={() => go.mutate()}
      >
        Continue with Google
      </button>
      {go.error && <p role="alert">{go.error.message}</p>}
    </>
  ) : null;
}

export function Connected() {
  const [message, set] = useState('Finishing connection…');
  const called = useRef(false);
  useEffect(() => {
    if (called.current) return;
    called.current = true;
    const params = new URLSearchParams(location.search);
    const name = sessionStorage.getItem('link-name');
    const state = sessionStorage.getItem('link-state');
    sessionStorage.removeItem('link-name');
    sessionStorage.removeItem('link-state');
    history.replaceState(null, '', '/connect');
    if (!state || !name || params.get('state') !== state || !params.get('code')) {
      set('Connection canceled or expired.');
      return;
    }
    api
      .post<{ access_token?: string }>('/connections/' + name + '/finish', {
        state,
        code: params.get('code'),
      })
      .then((r) => {
        if (r.access_token) {
          localStorage.setItem('t2a_token', r.access_token);
          localStorage.removeItem('t2a_user');
        }
        location.replace(r.access_token ? '/dashboard' : '/settings?connections=1');
      })
      .catch((e) => set(e.message));
  }, []);
  return (
    <main className="p-8 text-slate-100">
      <p role="status">{message}</p>
      <a href="/">Return to Think2Act</a>
    </main>
  );
}

export function Connections() {
  const providers = useProviders().data;
  const cache = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ['connections'],
    queryFn: () => api.get<State>('/connections'),
  });
  const action = useMutation({
    mutationFn: (fn: () => Promise<unknown>) => fn(),
    onSuccess: () => cache.invalidateQueries(),
  });
  const run = action.mutate;
  async function push() {
    if (!providers?.push_key || !('serviceWorker' in navigator) || !('PushManager' in window))
      throw Error('Push is unavailable in this browser.');
    if ((await Notification.requestPermission()) !== 'granted')
      throw Error('Notification access was declined.');
    await navigator.serviceWorker.register('/notifications.js');
    const worker = await navigator.serviceWorker.ready;
    const sub = await worker.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: providers.push_key,
    });
    await api.post('/connections/push', sub.toJSON());
    await worker.showNotification('Think2Act', {
      body: 'Browser notifications enabled. Choose your scheduled updates in Settings.',
    });
  }
  return (
    <div className="execution career">
      <h2>Calendar and evidence sync</h2>
      <p>
        Calendar sync reads busy times for 14 days to avoid conflicts. GitHub sync adds evidence from
        original public repositories. Disconnecting stops future imports.
      </p>
      {['google', 'microsoft', 'github'].map((n) => (
        <div key={n} className="flex flex-wrap items-center gap-3">
          <strong>
            {{ google: 'Google Calendar', microsoft: 'Microsoft Calendar', github: 'GitHub' }[n]}
          </strong>
          {data?.links[n] ? (
            <>
              <span>
                {data.links[n].handle}{' '}
                {data.links[n].synced
                  ? new Date(data.links[n].synced!).toLocaleString()
                  : 'Awaiting sync'}
              </span>
              <button
                disabled={action.isPending}
                onClick={() => run(() => api.post('/connections/' + n + '/sync'))}
              >
                Sync now
              </button>
              <button onClick={() => run(() => api.delete('/connections/' + n))}>Disconnect</button>
            </>
          ) : providers?.enabled.includes(n) ? (
            <button onClick={() => run(() => start(n))}>Connect</button>
          ) : (
            <small>Provider setup required</small>
          )}
        </div>
      ))}
      <h2>Scheduled updates</h2>
      {data && (
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            const fields = new FormData(e.currentTarget);
            run(() =>
              api.put(
                '/connections/automation',
                Object.fromEntries(Array.from(fields.keys()).map((k) => [k, true])),
              ),
            );
          }}
        >
          {Object.entries({
            sync: 'Sync linked accounts hourly',
            daily: 'Morning planning summary',
            weekly: 'Monday review',
            followups: 'Application follow-ups',
            deadlines: 'Upcoming deadlines and blocks',
            email: providers?.email ? 'Deliver by email' : 'Email delivery requires SMTP setup',
          }).map(([k, title]) => (
            <label key={k}>
              <input
                type="checkbox"
                name={k}
                defaultChecked={data.settings[k]}
                disabled={k === 'email' && !providers?.email}
              />{' '}
              {title}
            </label>
          ))}
          <button className="primary" disabled={action.isPending}>
            Save scheduled updates
          </button>
        </form>
      )}
      {data?.links.push ? (
        <button disabled={action.isPending} onClick={() => run(async () => {
          await api.delete('/connections/push');
          const registration = await navigator.serviceWorker?.getRegistration();
          const subscription = await registration?.pushManager?.getSubscription();
          await subscription?.unsubscribe();
        })}>Disable browser push</button>
      ) : providers?.push_key ? (
        <button disabled={action.isPending} onClick={() => run(push)}>Enable browser push</button>
      ) : (
        <small>Browser push requires server keys.</small>
      )}
      <small>Select updates and save, then enable a delivery channel. Scheduled reminders can be delayed.</small>
      {(error || action.error) && <p role="alert">{(error || action.error)?.message}</p>}
      {action.isSuccess && <p role="status">Updated</p>}
    </div>
  );
}
