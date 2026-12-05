// SPDX-License-Identifier: GPL-2.0-or-later
// A JavaScript action receives the runner's ephemeral artifact-service token.
// It is never written to a file, output, or cache; only the official uploader uses it.
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const phase = process.env.INPUT_PHASE;
if (!['base', 'icons', 'qml', 'remainder', 'full'].includes(phase)) throw new Error('Invalid phase');
const args = [path.join(process.env.GITHUB_WORKSPACE, 'scripts', 'dependency-cache.py'),
  'produce', '--phase', phase, '--work', path.join(process.env.RUNNER_TEMP, 'nc'),
  '--cache', path.join(process.env.RUNNER_TEMP, 'bc'), '--node', process.execPath];
if (process.env.INPUT_COLD === 'true') args.push('--current-run-only');
if (process.env['INPUT_VERIFY-ONLY'] === 'true') args.push('--verify-only');
const child = spawnSync('python', args, { stdio: 'inherit', env: process.env });
if (child.error) throw child.error;
process.exitCode = child.status === null ? 1 : child.status;
