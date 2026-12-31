import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// Each client route also needs a static entry for direct navigation on Vercel.
if (process.env.VERCEL === '1') {
  const router = readFileSync('src/app/router.tsx', 'utf8');
  for (const [, route] of router.matchAll(/path:\s*['"]\/?([a-z-]+)['"]/g)) {
    mkdirSync('dist/' + route, { recursive: true });
    copyFileSync('dist/index.html', 'dist/' + route + '/index.html');
    copyFileSync('dist/index.html', 'dist/' + route + '.html');
  }
}

if (process.env.VERCEL_ENV === 'production') {
  const cwd = resolve('../backend');
  if (!existsSync(cwd + '/release.py')) throw Error('Backend migration directory unavailable');
  const run = spawnSync('uv', ['run', '--no-project', '--python', '3.12',
    '--with-requirements', 'requirements.txt', 'python', 'release.py'], { cwd, stdio: 'inherit' });
  if (run.error) console.error('Migration runner unavailable', run.error.code);
  process.exitCode = run.status ?? 1;
}
