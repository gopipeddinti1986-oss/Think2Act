import { Welcome, Help, Policies } from '@/features/welcome/Welcome';
import { Suspense, lazy } from 'react';
import { Connected } from '@/features/settings/Connections';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';
import { AppShell } from '@/components/layout/AppShell';
import { LoginPage } from '@/features/auth/pages/LoginPage';
import { RegisterPage } from '@/features/auth/pages/RegisterPage';
import { ForgotPasswordPage } from '@/features/auth/pages/ForgotPasswordPage';
import { DashboardPage } from '@/features/dashboard/pages/DashboardPage';
import { GoalsPage } from '@/features/goals/pages/GoalsPage';
import { TasksPage } from '@/features/tasks/pages/TasksPage';
import { PlannerPage } from '@/features/planner/pages/PlannerPage';
import { FocusPage } from '@/features/focus/pages/FocusPage';
import { ProgressPage } from '@/features/progress/pages/ProgressPage';
import { SkillsPage } from '@/features/skills/pages/SkillsPage';
const LearningPage = lazy(() =>
  import('@/features/learning/pages/LearningPage').then((m) => ({ default: m.LearningPage })),
);
const AIPage = lazy(() => import('@/features/ai/pages/AIPage').then((m) => ({ default: m.AIPage })));
const JobsPage = lazy(() =>
  import('@/features/jobs/pages/JobsPage').then((m) => ({ default: m.JobsPage })),
);
const ResumePage = lazy(() =>
  import('@/features/resume/pages/ResumePage').then((m) => ({ default: m.ResumePage })),
);
const InterviewsPage = lazy(() =>
  import('@/features/interviews/pages/InterviewsPage').then((m) => ({ default: m.InterviewsPage })),
);
const DecisionsPage = lazy(() =>
  import('@/features/decisions/pages/DecisionsPage').then((m) => ({ default: m.DecisionsPage })),
);
const SettingsPage = lazy(() =>
  import('@/features/settings/pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);

import { Capture } from '@/features/execution/Capture';
import { Onboarding } from '@/features/execution/Onboarding';
import { History } from '@/features/execution/History';

function ProtectedRoute({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400">
        <div className="flex flex-col items-center space-y-3">
          <div className="w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-xs font-medium tracking-wider uppercase">Loading Think2Act...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <p role="status">Loading workspace...</p>;
  return user ? <Navigate to="/dashboard" replace /> : <Welcome />;
}

export const router = createBrowserRouter([
  { path: '/', element: <Home /> },
  { path: '/welcome', element: <Welcome /> },
  { path: '/help', element: <Help /> },
  { path: '/privacy', element: <Policies privacy /> },
  { path: '/terms', element: <Policies /> },
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    path: '/register',
    element: <RegisterPage />,
  },
  {
    path: '/connect',
    element: <Connected />,
  },
  {
    path: '/forgot-password',
    element: <ForgotPasswordPage />,
  },
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <Suspense fallback={<p role="status">Loading workspace...</p>}>
          <AppShell />
        </Suspense>
      </ProtectedRoute>
    ),
    children: [
      { path: 'capture', element: <Capture /> },
      { path: 'onboarding', element: <Onboarding /> },
      { path: 'history', element: <History /> },
      { path: 'dashboard', element: <DashboardPage /> },
      { path: 'goals', element: <GoalsPage /> },
      { path: 'tasks', element: <TasksPage /> },
      { path: 'planner', element: <PlannerPage /> },
      { path: 'focus', element: <FocusPage /> },
      { path: 'progress', element: <ProgressPage /> },
      { path: 'skills', element: <SkillsPage /> },
      { path: 'learning', element: <LearningPage /> },
      { path: 'ai', element: <AIPage /> },
      { path: 'jobs', element: <JobsPage /> },
      { path: 'resume', element: <ResumePage /> },
      { path: 'interviews', element: <InterviewsPage /> },
      { path: 'decisions', element: <DecisionsPage /> },
      { path: 'settings', element: <SettingsPage /> },
    ],
  },
  {
    path: '*',
    element: <Navigate to="/dashboard" replace />,
  },
]);
