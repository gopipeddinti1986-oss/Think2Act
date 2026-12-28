import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { MobileBottomNav } from './MobileBottomNav';

export function AppShell() {
  const { pathname } = useLocation();
  const notices: Record<string, string> = {
    '/jobs': 'Sample jobs for practice. Tracking an application here does not send it to an employer.',
    '/resume': 'Demo only. Scores and suggestions use a sample resume with fictional experience.',
    '/interviews': 'Practice questions use a fixed question bank. Scores estimate keyword overlap and answer length.',
    '/decisions': 'The initial career comparison is an example. Scores use the weights and ratings shown.',
    '/learning': 'Readiness is an estimate based on the built-in role requirements.',
  };
  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100 font-sans">
      {/* Desktop Persistent Sidebar */}
      <div className="hidden md:flex shrink-0">
        <Sidebar />
      </div>

      <div className="flex-1 flex flex-col min-w-0 pb-16 md:pb-0">
        <Header />
        <main className="flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto">
          {notices[pathname] && (
            <p className="mb-5 rounded-xl border border-amber-400/30 bg-amber-400/5 px-4 py-3 text-sm text-amber-200">
              {notices[pathname]}
            </p>
          )}
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Tab Bar */}
      <MobileBottomNav />
    </div>
  );
}
