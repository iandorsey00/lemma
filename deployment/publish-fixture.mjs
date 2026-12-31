// Local transport only. All paths are relative to a new disposable working directory.
import {execFileSync} from 'node:child_process';
import {createHash,generateKeyPairSync,sign} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {Authority} from '../authority/signing.mjs';
import {prepareFromRefs,repository,repoId} from '../authority/proposal.mjs';

const root=process.cwd(), repo=join(root,'fixture.git');
const [base,sha,tag]=process.argv.slice(2);
for(const value of [base,sha])assert.match(value,/^[0-9a-f]{40}$/);
const git=(cwd,...args)=>execFileSync('git',['-c','core.hooksPath=/dev/null',...args],
  {cwd,env:{PATH:process.env.PATH,HOME:root,GIT_CONFIG_NOSYSTEM:'1',GIT_ALLOW_PROTOCOL:'file'}}).toString().trimEnd();
const ref=sha=>({sha,repo:{id:repoId,full_name:repository}});
const api=async path=>{
  if(path.includes('/pulls/'))return {number:1,state:'open',base:{...ref(base),ref:'dev/instances'},head:ref(sha)};
  if(path.includes('/workflows/'))return {workflow_runs:[{head_sha:sha,event:'push',id:1,run_attempt:1,
    path:'.github/workflows/check.yml',head_repository:{id:repoId},status:'completed',conclusion:'success'}]};
  return {jobs:['ubuntu-latest','macos-latest'].map((os,id)=>({id,head_sha:sha,name:'test ('+os+')',
    labels:[os],conclusion:'success',steps:[{name:'Run sh scripts/check.sh',conclusion:'success'}]}))};
};
const transport={
  prepare:(dir,pr,created)=>prepareFromRefs(dir,pr,created,api,()=>{
    git(dir,'fetch','-q','--no-tags',repo,base+':refs/review/base',sha+':refs/review/head');
  }),
  existing:dir=>git(dir,'ls-remote','--refs',repo,'refs/tags/'+tag).split('\t')[0],
  push(dir,name,id,guard){
    assert.equal(name,tag);
    guard();
    git(dir,'push','-q','--no-follow-tags',repo,id+':refs/tags/'+name);
  },
  read:()=>execFileSync('git',['cat-file','tag','refs/tags/'+tag],{cwd:repo}).toString()
};
const {publicKey,privateKey}=generateKeyPairSync('ec',{namedCurve:'prime256v1'});
const origin='https://fixture.invalid', credential='fixture';
const config={origin,credential,signingKey:join(root,'test'),
  pin:readFileSync('test.pub','utf8').split(' ').slice(0,2).join(' '),
  publicKey:publicKey.export({format:'der',type:'spki'}).toString('base64url')};
const authority=new Authority(root,config,transport);
const {proposal,digest,challenge}=await authority.request('review',{pr:1});
assert.equal(proposal.sha,sha);
assert.equal(proposal.tag,tag);
const hash=data=>createHash('sha256').update(data).digest();
const client=Buffer.from(JSON.stringify({origin,type:'webauthn.get',challenge}));
const auth=Buffer.concat([hash('fixture.invalid'),Buffer.from([5,0,0,0,0])]);
const signature=sign('sha256',Buffer.concat([auth,hash(client)]),privateKey);
const result=await authority.request('approve',{digest,assertion:{id:credential,
  client:client.toString('base64url'),auth:auth.toString('base64url'),signature:signature.toString('base64url')}});
assert.equal(result.id,transport.existing(root));
console.log('Verified local publication',tag,sha,result.id);
