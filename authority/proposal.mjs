// Shared by read-only preparation and the separately provisioned signer.
// Read Git objects only. No working tree, hooks, submodules or candidate scripts.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const repository = 'iandorsey00/lemma';
export const repoId = 1519017318;
export const remote = 'https://github.com/' + repository + '.git';
export const hash = data => createHash('sha256').update(data).digest('hex');
export const fingerprint = proposal => hash(JSON.stringify(proposal));
export function requireThat(condition, reason) {
  if (!condition) throw new Error(reason);
}

export function git(dir, args, input, auth = {}) {
  return execFileSync('git', ['-c', 'core.hooksPath=/dev/null', '-c', 'protocol.file.allow=never',
    '-c', 'http.followRedirects=false', ...args], {
    cwd: dir, input, timeout: 90000, maxBuffer: 4194304, stdio: ['pipe','pipe','pipe'],
    env: {PATH: process.env.PATH, HOME:dir, GIT_CONFIG_GLOBAL:'/dev/null', GIT_CONFIG_NOSYSTEM:'1',
          GIT_TERMINAL_PROMPT:'0', GIT_NO_REPLACE_OBJECTS:'1',
          https_proxy:process.env.https_proxy, HTTPS_PROXY:process.env.HTTPS_PROXY,
          SSL_CERT_FILE:process.env.SSL_CERT_FILE, ...auth}
  });
}

export async function bare(operation) {
  const dir = mkdtempSync(join(tmpdir(), 'lemma-review-'));
  try {
    git(dir, ['init', '--bare', '--quiet']);
    return await operation(dir);
  } finally {
    rmSync(dir, {recursive:true, force:true});
  }
}

export async function github(path, options = {}) {
  const response = await fetch('https://api.github.com' + path, {
    redirect:'error', signal:AbortSignal.timeout(20000), ...options
  });
  requireThat(response.ok, 'GitHub unavailable');
  return response.json();
}

export function channel(version) {
  const numeric = '(?:0|[1-9][0-9]{0,5})';
  const pattern = '^v' + [numeric,numeric,numeric].join('\\.') +
    '(?:-(rc|dev)\\.(?:0|[1-9][0-9]{0,8}))?$';
  const match = typeof version === 'string' && new RegExp(pattern).exec(version);
  requireThat(match && match[0] === version, 'Invalid version');
  return match[1] || 'stable';
}

export function validateManifest(raw) {
  const manifest = JSON.parse(raw);
  requireThat(Buffer.byteLength(raw) <= 16384 &&
    Object.keys(manifest).sort().join(',') === 'components,en,schema,version,zh' &&
    JSON.stringify(manifest.components) === '["web","worker"]' && manifest.schema === 1 &&
    [manifest.en,manifest.zh].every(t => typeof t === 'string' && t.trim() && t.length <= 2000 &&
      !/[\u0000-\u0008\u202a-\u202e\u2066-\u2069]/u.test(t)), 'Invalid manifest');
  channel(manifest.version);
  return manifest;
}

export async function checks(sha, api = github) {
  const prefix = '/repos/' + repository + '/actions';
  const {workflow_runs:runs} = await api(prefix + '/workflows/check.yml/runs?event=push&head_sha=' + sha);
  const run = runs[0];
  requireThat(run && run.head_sha === sha && run.event === 'push' &&
    run.path === '.github/workflows/check.yml' && run.head_repository.id === repoId &&
    run.status === 'completed' && run.conclusion === 'success', 'Missing green push run');
  const {jobs} = await api(prefix + '/runs/' + run.id + '/attempts/' + run.run_attempt + '/jobs?per_page=100');
  return ['ubuntu-latest','macos-latest'].map(os => {
    const matches = jobs.filter(j => j.name === 'test (' + os + ')');
    const job = matches[0];
    requireThat(matches.length === 1 && job.head_sha === sha && job.conclusion === 'success' &&
      job.labels.includes(os) && job.steps.some(s => s.name === 'Run sh scripts/check.sh' &&
      s.conclusion === 'success'), 'Missing required CI');
    return {os, run:run.id, attempt:run.run_attempt, job:job.id, result:'success'};
  });
}

const trustedChecks = {
  '.github/workflows/check.yml':['fbbd77c3a1919c5cbaa5130958524e37fccd6116ead701a1467a385b1a4a4bfc'],
  'scripts/check.sh':['48a765878f1270c3d3f6af2cfcbed32e3b1bb43cc4871efad1f997503ea48cbb'],
  'scripts/build-mac.zsh':['82b017a24433547f4e2d0a66d73142b70093e6d1840deb7417b5e920c4d094a8',
    '52e56068dd98b08936f8ddc6e30e5c6436a4547df6d0044a9dbcd74f95271880'],
  'scripts/test-mac.zsh':['cf6ee1c3cf452dbad210d5bebc53c5c29762683aa0ddaefdaef25aae9c704321',
    '7057e8a574715d4b6486fe31c67abf8e200202c2e07d6a5bc3eddda33747885d']
};

export function inspect(dir, base, sha) {
  const blob = path => git(dir, ['cat-file','blob',sha + ':' + path]);
  for (const [path,pins] of Object.entries(trustedChecks)) {
    requireThat(pins.includes(hash(blob(path))), 'Review CI policy change locally');
  }
  git(dir, ['merge-base','--is-ancestor',base,sha]);
  const raw = blob('release-manifest.txt');
  const manifest = validateManifest(raw.toString());
  const plist = blob('macOS/Info.plist').toString();
  const version = manifest.version.slice(1).split('-')[0];
  requireThat(plist.includes('<key>CFBundleShortVersionString</key><string>'+version+'</string>') &&
    plist.includes('<key>CFBundleIdentifier</key><string>local.intelligence.desktop</string>'),
    'Incompatible app version');
  const modules = blob('web_modules.txt').toString().trimEnd().split('\n');
  requireThat(modules.length <= 128 && new Set(modules).size === modules.length &&
    ['trusted','web_release','remote_service'].every(m => modules.includes(m)) &&
    modules.every(m => /^[a-z][a-z0-9_]{0,63}$/.test(m) && !m.startsWith('test_') &&
      blob(m+'.py').length), 'Invalid worker modules');
  const fields = git(dir,['diff-tree','--no-renames','--name-status','-r','-z',base,sha]).toString().split('\0');
  fields.pop();
  requireThat(fields.length > 0 && fields.length <= 1000, 'Review a smaller change');
  const files = [];
  for (let i=0; i<fields.length; i+=2) {
    requireThat(!/[\p{C}]/u.test(fields[i+1]), 'Unsafe filename');
    files.push({change:fields[i], path:fields[i+1]});
  }
  const paths = files.map(f => f.path);
  return {manifest,manifestDigest:hash(raw), modules, files,
    tree:git(dir,['rev-parse',sha+'^{tree}']).toString().trim(),
    dependencies:paths.filter(p => /lock|requirements|package|pyproject|web_modules|\.toml|\.ya?ml/i.test(p)),
    sensitive:paths.filter(p => /authority|^\.github|^scripts|remote|trusted|updat|release|identity|memory|^macOS/i.test(p))};
}

export async function prepare(dir, pr, created = Math.floor(Date.now()/1000), api = github) {
  return prepareFromRefs(dir,pr,created,api,() => {
    git(dir,['fetch','--no-tags','--no-recurse-submodules',remote,'refs/pull/'+pr+'/head:refs/review/head',
      'refs/heads/dev/instances:refs/review/base']);
  });
}

export async function prepareFromRefs(dir, pr, created, api, fetchRefs) {
  requireThat(Number.isSafeInteger(pr) && pr > 0, 'Invalid PR');
  const pull = await api('/repos/'+repository+'/pulls/'+pr);
  requireThat(pull.number === pr && pull.state === 'open' && pull.base.ref === 'dev/instances' &&
    [pull.base,pull.head].every(ref => ref.repo.id === repoId && ref.repo.full_name === repository &&
      /^[0-9a-f]{40}$/.test(ref.sha)), 'Unexpected repository or branch');
  const sha = pull.head.sha, base = pull.base.sha;
  fetchRefs();
  for (const [name,id] of [['base',base],['head',sha]]) {
    requireThat(git(dir,['rev-parse','refs/review/'+name]).toString().trim() === id, 'Source changed');
  }
  const source = inspect(dir,base,sha);
  const tag = source.manifest.version;
  const bridge = ['v0.7.3','v0.7.4'].includes(tag);
  return {format:1, repository,repoId,pr,sha,base,tag,channel:channel(tag), ...source,
    ci:await checks(sha,api), schemaChange:false, target:'web+worker',
    minimumUpdater:bridge ? 'v0.7.1' : tag === 'v0.11.0-rc.2' ? 'v0.7.4' : 'v0.7.3',
    rollback:bridge ? 'manual':'supervised', created,expires:created+900};
}
