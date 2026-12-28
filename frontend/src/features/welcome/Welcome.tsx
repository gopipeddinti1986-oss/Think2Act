import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Check, Clock3, Layers, MoveUpRight, Target } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useMutation } from '@tanstack/react-query';
import { apiClient as api } from '@/services/api/client';

const guide = [
  {
    name: 'Capture',
    title: 'Start with a thought',
    body: 'Write what’s on your mind. Review the proposed actions and keep only the ones you want.',
    example: 'I need to build a portfolio and prepare for interviews.',
    items: ['Choose two projects', 'Draft a project story', 'Practice a technical answer'],
    path: '/capture',
  },
  {
    name: 'Plan',
    title: 'Find time for the work',
    body: 'Give each action a realistic duration. Review suggestions that fit your working hours or move a block yourself.',
    example: 'A two-hour window after class',
    items: ['16:00 · Select projects', '16:40 · Write a case study', '17:30 · Rehearse the answer'],
    path: '/planner',
  },
  {
    name: 'Focus',
    title: 'Work on one thing',
    body: 'Start a focus session from your plan. Mark interruptions as they happen and review the time at the end.',
    example: 'One 30-minute session',
    items: ['25 minutes focused', '5 minutes distracted', 'One project selected'],
    path: '/focus',
  },
  {
    name: 'Improve',
    title: 'Use what you learned',
    body: 'Review completed work and the skills it supports. Pick one gap and turn a practice milestone into your next task.',
    example: 'Next step toward a frontend role',
    items: ['Review evidence', 'Compare against role requirements', 'Schedule a practice task'],
    path: '/learning',
  },
];

export function Tour() {
  const [step, select] = useState(0);
  const current = guide[step];
  const { user } = useAuth();
  return (
    <section
      className="rounded-3xl border border-slate-700 bg-slate-900 p-5 sm:p-8 shadow-2xl shadow-indigo-950/30 min-w-0"
      id="tour"
      aria-label="Interactive product tour"
    >
      <div className="grid grid-cols-4 gap-1 mb-7">
        {guide.map((g, i) => (
          <button
            key={g.name}
            aria-pressed={step === i}
            className={
              'rounded-lg py-3 text-xs font-semibold ' +
              (step === i ? 'bg-indigo-500 text-white' : 'text-slate-300 hover:bg-slate-800')
            }
            onClick={() => select(i)}
          >
            {g.name}
          </button>
        ))}
      </div>
      <div aria-live="polite">
        <small className="uppercase tracking-widest text-teal-300">Example · {step + 1} of 4</small>
        <h2 className="text-2xl font-bold mt-3 mb-2">{current.title}</h2>
        <p className="text-sm leading-6 text-slate-300">{current.body}</p>
        <div className="my-5 p-5 rounded-2xl bg-slate-950 border border-slate-800">
          <p className="font-medium mb-4">{current.example}</p>
          {current.items.map((line, i) => (
            <div key={line} className="flex items-center gap-3 text-sm py-2 text-slate-300">
              <span className="rounded-full bg-teal-400/10 text-teal-300 p-1">
                {step === 1 ? (
                  <Clock3 size={14} />
                ) : step === 2 ? (
                  <Check size={14} />
                ) : (
                  <span className="block text-center w-4">{i + 1}</span>
                )}
              </span>
              {line}
            </div>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-between text-sm font-semibold">
        {user ? (
          <Link className="text-teal-300" to={current.path}>
            Open {current.name.toLowerCase()} ↗
          </Link>
        ) : (
          <span className="text-slate-400">Try the workflow</span>
        )}
        <button
          className="inline-flex gap-2 items-center text-indigo-200 py-2"
          onClick={() => select((step + 1) % 4)}
        >
          {step === 3 ? 'Start again' : 'Next step'}
          <ArrowRight size={16} />
        </button>
      </div>
    </section>
  );
}

export function Welcome() {
  const { user } = useAuth();
  return (
    <main className="min-h-screen text-slate-50 bg-slate-950 bg-[radial-gradient(ellipse_at_top_right,#1e254f,transparent_60%)]">
      <div className="max-w-6xl mx-auto px-5 sm:px-10">
        <nav className="flex items-center justify-between py-7">
          <span className="inline-flex items-center gap-2 font-bold text-xl">
            <Layers className="text-indigo-300" />
            Think2Act
          </span>
          <Link
            to={user ? '/dashboard' : '/login'}
            className="text-sm font-semibold inline-flex items-center gap-1"
          >
            {user ? 'My dashboard' : 'Sign in'}
            <MoveUpRight size={16} />
          </Link>
        </nav>
        <div className="grid lg:grid-cols-2 gap-10 lg:gap-16 items-center py-12 lg:py-24">
          <header>
            <div className="inline-flex text-sm gap-2 items-center text-teal-300 mb-6">
              <Target size={17} />
              Personal planning · Beta
            </div>
            <h1 className="text-5xl sm:text-6xl leading-tight font-bold tracking-tight">
              Turn a thought into <span className="text-indigo-300">today’s plan.</span>
            </h1>
            <p className="text-lg leading-8 text-slate-300 mt-6">
              Break a goal into tasks, protect time to focus and see which skills your work is building.
            </p>
            <div className="flex flex-wrap gap-5 items-center mt-8">
              <Link
                to={user ? '/capture' : '/register'}
                className="bg-indigo-600 hover:bg-indigo-500 px-6 py-4 rounded-xl font-semibold"
              >
                {user ? 'Capture a thought' : 'Create your workspace'}
              </Link>
              <a className="text-indigo-200" href="#tour">
                Explore the tour
              </a>
            </div>
          </header>
          <Tour />
        </div>
        <footer className="flex flex-wrap gap-6 border-t border-slate-800 py-7 text-sm text-slate-300">
          <Link to="/help">Help and feedback</Link>
          <Link to="/privacy">Privacy</Link>
          <Link to="/terms">Beta terms</Link>
        </footer>
      </div>
    </main>
  );
}

export function Help() {
  const { user } = useAuth();
  const feedback = useMutation({
    mutationFn: (form: FormData) => api.post('/beta/feedback', Object.fromEntries(form)),
  });
  return (
    <main className="execution career p-5 max-w-3xl">
      <Link to={user ? '/dashboard' : '/'}>← Think2Act</Link>
      <h1>Help and feedback</h1>
      <Tour />
      <section className="panel">
        <h2>Common questions</h2>
        <details>
          <summary>How do I find a task or job?</summary>
          <p>
            Press Ctrl+K or Command+K, or use the magnifying glass. Search by title, company or a word in
            the description.
          </p>
        </details>
        <details>
          <summary>Why is a task blocked?</summary>
          <p>
            Finish its prerequisites and subtasks first. Use Edit task to remove a dependency or change
            the parent.
          </p>
        </details>
        <details>
          <summary>How do reminders work?</summary>
          <p>
            The bell updates while the app is open. Scheduled delivery depends on an active worker, a
            configured channel and your choices in Connected Accounts.
          </p>
        </details>
        <details>
          <summary>How do I keep coaching local?</summary>
          <p>
            Open AI Coach, expand Weekly review and coach preferences, enable local only and save. Clear
            the memory field to remove saved notes.
          </p>
        </details>
        <details>
          <summary>Can I trust a readiness score?</summary>
          <p>
            Use it as a planning estimate. Check requirements with the employer and verify all résumé
            claims yourself.
          </p>
        </details>
        <details>
          <summary>How can I recover access?</summary>
          <p>
            Use Forgot password on the sign-in page. Links expire after 20 minutes. If mail is
            unavailable, contact your workspace operator.
          </p>
        </details>
      </section>
      {user ? (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            feedback.mutate(new FormData(e.currentTarget));
          }}
        >
          <h2>Beta feedback</h2>
          <p>
            Describe the step and what happened. Leave out personal details and passwords. Your feedback
            is linked to your account and available to the workspace operator.
          </p>
          <label>
            Topic
            <select name="topic">
              <option>Usability</option>
              <option>Accessibility</option>
              <option>Bug</option>
              <option>Suggestion</option>
            </select>
          </label>
          <label>
            Feedback
            <textarea required maxLength={2000} name="message" />
          </label>
          <button disabled={feedback.isPending} className="primary">
            Submit feedback
          </button>
          {feedback.isSuccess && <p role="status">Feedback saved. You can review it in History.</p>}
          {feedback.error && <p role="alert">{feedback.error.message}</p>}
        </form>
      ) : (
        <Link to="/login">Sign in to submit feedback</Link>
      )}
      <div className="flex gap-4">
        <Link to="/privacy">Privacy</Link>
        <Link to="/terms">Beta terms</Link>
      </div>
    </main>
  );
}

export function Policies({ privacy = false }: { privacy?: boolean }) {
  return (
    <main className="execution career p-6 max-w-3xl">
      <Link to="/">← Think2Act</Link>
      <h1>{privacy ? 'Privacy overview' : 'Beta terms'}</h1>
      <section className="panel">
        <small>Draft for operator review before public launch</small>
        {privacy ? (
          <>
            <h2>What is saved</h2>
            <p>
              Your workspace stores account and profile details, tasks, focus sessions, skill evidence,
              coach chats, feedback and career records you choose to add. Browser storage keeps your
              sign-in session and dismissed reminders. Imported résumé text is saved when you create a
              version.
            </p>
            <h2>Connections and providers</h2>
            <p>
              Optional connections send authorization requests to the provider you select. The app can
              read public coding projects or calendar availability and stores encrypted connection data.
              Mail and browser notifications use the delivery services configured by the operator.
            </p>
            <p>
              Remote coaching can share prompts, saved notes, recent messages, goals, task titles,
              progress, availability and skill gaps. Optional interview feedback includes your answer.
              Use local-only coaching to keep these requests on the application server.
            </p>
            <h2>Controls</h2>
            <p>
              Use Settings to disconnect services, export your records or delete your account. Revoking
              access at the provider is separate. Copies in backups follow the operator’s retention
              schedule. Activity counts support product improvement. The operator can review feedback.
            </p>
          </>
        ) : (
          <>
            <h2>Using the beta</h2>
            <p>
              Use fictional test material during evaluation. Only connect accounts and upload material
              you are authorized to use. Do not share passwords or other people’s private data. Keep an
              independent copy of important work.
            </p>
            <h2>Review your decisions</h2>
            <p>
              Plans, AI suggestions and career scores are estimates. Review proposed changes before
              approving them. Tracking a job does not submit an application or guarantee an interview.
            </p>
            <h2>Availability and support</h2>
            <p>
              Features and availability can change during testing. Use the help page to report problems
              and your workspace operator’s support channel for account or privacy requests.
            </p>
          </>
        )}
      </section>
      <Link to="/help">Help and feedback</Link>
    </main>
  );
}
