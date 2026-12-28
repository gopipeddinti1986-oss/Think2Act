import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { MobileBottomNav } from './MobileBottomNav';

export function AppShell() {
  const { pathname } = useLocation();
  const notices: Record<string, string> = {
    '/learning': 'Readiness is an estimate based on the built-in role requirements.',
  };
  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100 font-sans">
      <a className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-slate-900 focus:p-4" href="#content">Skip to content</a>
      {/* Desktop Persistent Sidebar */}
      <div className="hidden md:flex shrink-0">
        <Sidebar />
      </div>

      <div className="flex-1 flex flex-col min-w-0 pb-16 md:pb-0">
        <Header />
        <main id="content" tabIndex={-1} className="flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto">
          {notices[pathname] && (
            <p className="mb-5 rounded-xl border border-amber-400/30 bg-amber-400/5 px-4 py-3 text-sm text-amber-200">
              {notices[pathname]}
            </p>
          )}
          <Outlet />
          <footer className="flex gap-4 flex-wrap mt-10 py-4 text-xs text-slate-300 border-t border-slate-800"><a href="/help">Help and feedback</a><a href="/privacy">Privacy</a><a href="/terms">Beta terms</a></footer>
        </main>
      </div>

      {/* Mobile Bottom Tab Bar */}
      <MobileBottomNav />
    </div>
  );
}
