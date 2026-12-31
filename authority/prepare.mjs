import { appendFileSync } from 'node:fs';
import { bare, prepare, fingerprint, github, requireThat } from './proposal.mjs';

try {
  const api = path => github(path, process.env.REVIEW_TOKEN ?
    {headers:{Authorization:'Bearer '+process.env.REVIEW_TOKEN}} : {});
  const proposal = await bare(dir=>prepare(dir,Number(process.argv[2]),undefined,api));
  if (process.env.GITHUB_ACTIONS) requireThat(proposal.sha === process.env.REVIEW_SHA, 'Head changed');
  const summary = [
    '## Unsigned proposal · '+proposal.tag,
    proposal.repository+' #'+proposal.pr,
    'Commit '+proposal.sha,
    'Base '+proposal.base,
    'Proposal SHA-256 '+fingerprint(proposal),
    'Manifest SHA-256 '+proposal.manifestDigest,
    'Expires '+new Date(proposal.expires*1000).toISOString(),
    'Linux and macOS passed · '+proposal.files.length+' changed files',
    'Open the independent signer bookmark to refresh and review the exact source.',
    '    '+JSON.stringify(proposal,null,2).replaceAll('\n','\n    ')
  ].join('\n\n');
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY,summary);
  else console.log(JSON.stringify(proposal,null,2));
} catch {
  console.error('Proposal unavailable. Check the PR base, pinned checks, release manifest and CI.');
  process.exitCode=1;
}
