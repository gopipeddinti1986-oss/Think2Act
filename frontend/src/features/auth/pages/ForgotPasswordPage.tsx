import { useState } from 'react';
import { apiClient } from '@/services/api/client';

export function ForgotPasswordPage() {
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get('token'));
  const change = new URLSearchParams(location.search).has('change');
  const [message, set] = useState('');
  const [error, fail] = useState('');
  const [pending, busy] = useState(false);
  return (
    <main className="execution min-h-screen bg-slate-950 text-slate-100 grid place-items-center p-5">
      <form
        className="panel grid gap-5 w-full max-w-md"
        onSubmit={async (e) => {
          e.preventDefault();
          busy(true);
          fail('');
          try {
            const fields = Object.fromEntries(new FormData(e.currentTarget));
            const path = change ? 'change' : token ? 'reset' : 'forgot';
            const result = await apiClient.post<{ message: string }>('/auth/' + path + '-password', {
              ...fields,
              token,
            });
            if (change || token) {
              localStorage.removeItem('t2a_token');
              localStorage.removeItem('t2a_user');
              window.history.replaceState(null, '', '/forgot-password');
            }
            set(result.message);
          } catch (err) {
            fail((err as Error).message);
          } finally {
            busy(false);
          }
        }}
      >
        <h1 className="text-2xl font-bold">{change ? 'Change password' : 'Reset password'}</h1>
        {message ? (
          <p role="status">{message}</p>
        ) : (
          <>
            {change && (
              <label>
                Current password
                <input
                  name="current_password"
                  type="password"
                  autoComplete="current-password"
                  required
                />
              </label>
            )}
            {change || token ? (
              <label>
                New password (at least 10 characters)
                <input
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={10}
                  maxLength={72}
                />
              </label>
            ) : (
              <label>
                Email
                <input type="email" name="email" required autoComplete="email" />
              </label>
            )}
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={pending}>
              {change || token ? 'Update password' : 'Send reset link'}
            </button>
          </>
        )}
        <a href="/login">Back to sign in</a>
      </form>
    </main>
  );
}
