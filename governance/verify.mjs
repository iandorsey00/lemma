// Trusted operations checkout only. No signing code, network (unless --live), or candidate execution.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdirSync, mkdtempSync, copyFileSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import * as active from '../authority/proposal.mjs';

const root = fileURLToPath(new URL('../',import.meta.url));
const base = '46e0ba9a9db69f05a6e69171bc03fe50a3e8402c';
const boot = '713a2c494adcacc0f56c7f6cf6cfa86c4245bb61';
const rc = '123c4857cac8ae6dafd3e69d8da46d415e388543';
const history = '42de9e268ebbe8aaf4465e664d5396dd5e583580';
const digest = '48be1f96def559a4e38dc46e35c2d38981e1f0e1fedc2df49eb103b7965e9626';
const temp = mkdtempSync(join(tmpdir(),'lemma-policy-'));
const dir = join(temp,'objects.git');
const git = (...args) => active.git(dir,args).toString().trim();
const file = join(temp,'authority','proposal.mjs');
try {
  // Never write fixture objects or refs into the source repository.
  execFileSync('git',['init','--bare','--quiet',dir]);
  execFileSync('git',['-C',dir,'fetch','--no-tags','--quiet',root,boot,rc,history]);
  mkdirSync(join(temp,'authority'));
  copyFileSync(join(root,'authority/proposal.mjs'),file);
  const before = readFileSync(file,'utf8');
  execFileSync('git',['apply',join(root,'governance/current-only.patch')],{cwd:temp});
  const after = readFileSync(file,'utf8');
  const addition = "    '" + digest + "',\n";
  assert(!before.includes(digest));
  assert.equal(after.replace(addition,''),before);
  assert(after.includes(addition));
  const proposed = await import(pathToFileURL(file));
  const inspect = sha => proposed.inspect(dir,base,sha);
  const denied = /Review CI policy change locally/;
  assert.deepEqual(inspect(boot), active.inspect(dir,base,boot));
  assert.throws(()=>active.inspect(dir,base,rc),denied);
  assert.throws(()=>inspect(history),denied);
  assert.equal(active.hash(active.git(dir,['cat-file','blob',rc+':scripts/build-mac.zsh'])),digest);
  for (const [pr,sha,version] of [[21,boot,'v0.7.4'],[22,rc,'v0.11.0-rc.2']]) {
    assert.equal(inspect(sha).manifest.version,version);
    for (const [path,content,error] of [
      ['scripts/build-mac.zsh','# unapproved',denied],
      ['release-manifest.txt','{}',/manifest/i]
    ]) {
      git('read-tree',sha);
      const id = active.git(dir,['hash-object','-w','--stdin'],content).toString().trim();
      git('update-index','--cacheinfo','100644',id,path);
      const mutant = git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
                         'commit-tree',git('write-tree'),'-p',sha,'-m','negative fixture');
      assert.throws(()=>inspect(mutant),error);
    }
    if (process.argv.includes('--live')) {
      const get = async path => JSON.parse(execFileSync('gh',['api','--hostname','github.com',
        '--method','GET',path],{maxBuffer:4194304,encoding:'utf8'}));
      const proposal = await proposed.prepareFromRefs(dir,pr,Math.floor(Date.now()/1000),get,()=>{
        git('update-ref','refs/review/head',sha);
        git('update-ref','refs/review/base',base);
      });
      assert.equal(proposal.tag,version);
      assert.equal(proposal.minimumUpdater, sha === boot ? 'v0.7.1' : 'v0.7.4');
      assert.equal(proposal.rollback, sha === boot ? 'manual' : 'supervised');
      console.log(JSON.stringify({repository:proposal.repository, pr, base, sha, channel:proposal.channel,
        tag:version, manifest:proposal.manifest, manifestDigest:proposal.manifestDigest,
        build:active.hash(active.git(dir,['cat-file','blob',sha+':scripts/build-mac.zsh'])),
        ci:proposal.ci, expires:proposal.expires, proposalDigest:active.fingerprint(proposal)}, null, 2));
      console.log(version,'open PR and exact push jobs verified',proposal.ci.map(c=>c.job));
    }
  }
  console.log('PASS • bridge preserved, RC only under proposed pin, history and mutations rejected');
} finally {
  rmSync(temp,{recursive:true,force:true});
}
