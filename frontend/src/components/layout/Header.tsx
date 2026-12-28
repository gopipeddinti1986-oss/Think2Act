import { useAuth } from '@/hooks/useAuth';
import { User as UserIcon, Plus, History } from 'lucide-react';
import { Link } from 'react-router-dom';
import { GlobalSearch } from '@/features/execution/GlobalSearch';
import { Reminders } from '@/features/execution/Reminders';

export function Header() {
  const { user } = useAuth();

  return (
    <header className="h-16 border-b border-slate-800 bg-slate-900/50 backdrop-blur px-2 sm:px-6 flex items-center justify-between sticky top-0 z-30">
      <nav className="flex items-center gap-2 text-xs sm:text-sm">
        <Link className="inline-flex items-center gap-1 rounded-lg bg-brand-600 px-3 py-2 font-semibold" to="/capture"><Plus size={16}/> Thought</Link>
        <Link className="inline-flex items-center gap-1" to="/history"><History size={16}/> History</Link>
        <Link className="hidden sm:inline text-slate-300" to="/onboarding">Setup</Link>
      </nav>
      <div className="flex items-center gap-2">
        <GlobalSearch />
        <Reminders />

        {/* User Profile avatar */}
        <Link to="/settings" aria-label="Settings" className="flex items-center space-x-3 border-l border-slate-800 pl-2">
          <div className="w-8 h-8 rounded-full bg-brand-600/30 border border-brand-500/40 flex items-center justify-center text-brand-300 font-semibold text-xs">
            {user?.name ? user.name.charAt(0).toUpperCase() : <UserIcon className="w-4 h-4" />}
          </div>
          <div className="hidden md:block">
            <p className="text-sm font-medium text-slate-200 leading-none">{user?.name || 'User'}</p>
            <p className="text-xs text-slate-500 leading-none mt-1">{user?.email}</p>
          </div>
        </Link>
      </div>
    </header>
  );
}
