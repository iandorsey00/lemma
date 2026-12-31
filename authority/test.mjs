import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {chmodSync,mkdirSync,mkdtempSync,rmSync,readFileSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {checks,channel,validateManifest,prepare,repository,repoId,git,hash} from './proposal.mjs';
import {Authority,signTag,verifyTag,publisher} from './signing.mjs';

const manifest = {version:'v0.7.3',components:['web','worker'],schema:1,en:'Preview',zh:'测试'};
const b64 = value => Buffer.from(value).toString('base64url');
const digest = value => createHash('sha256').update(value).digest();

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(),'release-test-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  const signingKey = join(root,'test');
  execFileSync('/usr/bin/ssh-keygen',['-q','-t','ed25519','-N','','-f',signingKey]);
  const pin = readFileSync(signingKey+'.pub','utf8').split(' ').slice(0,2).join(' ');
  const {publicKey,privateKey} = generateKeyPairSync('ec',{namedCurve:'prime256v1'});
  const config = {origin:'https://signer.invalid',credential:'fixture',signingKey,pin,
    publicKey:b64(publicKey.export({format:'der',type:'spki'}))};
  const destination=join(root,'publish.git');
  git(root,['init','--bare','-q',destination]);
  const target={repository,repoId,tag:manifest.version,channel:'stable',manifest,base:'b'.repeat(40),
    sha:'',pr:2,ci:[1,2],manifestDigest:hash(JSON.stringify(manifest))};
  let clock=1000;
  const transport={
    async prepare(dir,pr,created){
      const tree=git(dir,['mktree'],'').toString().trim();
      const commit='tree '+tree+'\nauthor Demo <demo@invalid> 1700000000 +0000\n'+
        'committer Demo <demo@invalid> 1700000000 +0000\n\nFixture\n';
      const sha=git(dir,['hash-object','-t','commit','-w','--stdin'],commit).toString().trim();
      target.sha ||= sha;
      return structuredClone({...target,pr,created,expires:created+900});
    },
    existing(dir,tag) {
      return git(destination,['for-each-ref','--format=%(objectname)','refs/tags/'+tag]).toString().trim();
    },
    async push(dir,tag,id,guard) {
      guard();
      // This disposable bare repository is the only publication destination.
      execFileSync('git',['-c','core.hooksPath=/dev/null','push','--quiet','--no-follow-tags',
        destination,id+':refs/tags/'+tag],{cwd:dir,env:{PATH:process.env.PATH,HOME:root,GIT_CONFIG_NOSYSTEM:'1'}});
    },
    read(dir,tag){return git(destination,['cat-file','tag','refs/tags/'+tag]).toString()}
  };
  const restart=()=>new Authority(root,config,transport,()=>clock);
  const service=restart();
  async function review(signer=service, flags=5,origin=config.origin) {
    const result=await signer.request('review',{pr:2});
    const client=Buffer.from(JSON.stringify({type:'webauthn.get',challenge:result.challenge,origin}));
    const auth=Buffer.concat([digest('signer.invalid'),Buffer.from([flags,0,0,0,0])]);
    return {digest:result.digest,assertion:{id:'fixture',auth:b64(auth),client:b64(client),
      signature:b64(sign('sha256',Buffer.concat([auth,digest(client)]),privateKey))}};
  }
  return {service,review,transport,target,restart,root,config,expire:()=>clock+=121};
}

test('signed tag push, independent read-back and both deployed verifiers',async t=>{
  const {service,review,transport,target,root,config}=fixture(t);
  const input=await review();
  const result=await service.request('approve',input);
  assert.equal(result.id,transport.existing(root,result.tag));
  assert.equal(result.prerelease,false);
  assert.equal(service.state.events.at(-1).event,'published');
  await assert.rejects(service.request('approve',input));
  await assert.rejects(service.request('approve',await review()));
  const raw=transport.read(root,result.tag);
  assert.throws(()=>verifyTag(root,target,raw.replace('Preview','Changed'),config.pin));
  const rc={...target,tag:'v0.8.0-rc.1',channel:'rc',manifest:{...manifest,version:'v0.8.0-rc.1'}};
  writeFileSync(join(root,'stable'),raw);
  writeFileSync(join(root,'candidate'),signTag(rc,config.signingKey,1000));
  execFileSync('python3',['-B','-c',`
import pathlib, sys
from scripts.fixtures import updater_071
from scripts import updater
d=pathlib.Path(sys.argv[1])
key=d/'test.pub'
assert updater_071.authenticate((d/'stable').read_bytes(),'v0.7.3',key,d)==sys.argv[2]
assert updater.authenticate((d/'candidate').read_bytes(),'v0.8.0-rc.1',key,d,web=True)==sys.argv[2]
assert not (d/'trust.json').exists() and not (d/'jobs').exists()
`,root,result.sha]);
});

test('interrupted publication reconciles the same object after restart',async t=>{
  const {service,review,transport,restart}=fixture(t);
  const read=transport.read;
  transport.read=()=>{throw Error('connection lost')};
  const input=await review();
  await assert.rejects(service.request('approve',input));
  const next=restart();
  await assert.rejects(next.request('approve',input));
  transport.read=read;
  transport.push=()=>assert.fail('already published');
  const result=await next.request('approve',await review(next));
  assert.equal(result.id,service.state.tags[manifest.version].id);
  assert.equal(next.state.events.filter(e=>e.event==='signed').length,1);
});

test('cancel, reject, UV, origin, replay, expiry, suspension and duplicate tags',async t=>{
  const {service,review,expire,root,transport}=fixture(t);
  for(const action of ['reject','cancel']){
    const input=await review();
    await service.request(action,input);
    await assert.rejects(service.request('approve',input));
  }
  await assert.rejects(service.request('approve',await review(service,1)));
  await assert.rejects(service.request('approve',await review(service,5,'https://worker.invalid')));
  const expired=await review();
  expire();
  await assert.rejects(service.request('approve',expired));
  const changed=await review();
  changed.digest='0'.repeat(64);
  await assert.rejects(service.request('approve',changed));
  const saved=transport.existing;
  transport.existing=()=> 'a'.repeat(40);
  await assert.rejects(service.request('approve',await review()));
  transport.existing=saved;
  const revoked=await review();
  writeFileSync(join(root,'SUSPENDED'),'');
  await assert.rejects(service.request('approve',revoked));
  assert.deepEqual(service.state.tags,{});
});

test('head, repository, channel, version, CI and dependency changes invalidate authorization',async t=>{
  const {service,review,target}=fixture(t);
  for(const [key,value] of Object.entries({sha:'f'.repeat(40),repository:'other/repo',channel:'dev',
    tag:'v1.0.0',ci:[],manifestDigest:'different',dependencies:['new']})){
    const request=await review();
    const old=target[key];
    target[key]=value;
    await assert.rejects(service.request('approve',request));
    target[key]=old;
  }
  assert.deepEqual(service.state.tags,{});
});

test('reject invalid manifest, channel, PR repository, failed and missing checks',async()=>{
  for(const tag of ['main','v1.0.0-beta.1','v1.1.1-rc.01','v1.0.0\n'])assert.throws(()=>channel(tag));
  for(const change of [{schema:2},{components:['native']},{en:''},{version:'bad'}]){
    assert.throws(()=>validateManifest(JSON.stringify({...manifest,...change})));
  }
  await assert.rejects(prepare('.',1,1000,async()=>({number:1,state:'open',
    base:{ref:'dev/instances',repo:{id:0}}})));
  const sha='a'.repeat(40);
  const run={head_sha:sha,event:'push',path:'.github/workflows/check.yml',head_repository:{id:repoId},
    status:'completed',conclusion:'success',id:1,run_attempt:1};
  const jobs=['ubuntu-latest','macos-latest'].map(os=>({head_sha:sha,name:'test ('+os+')',
    conclusion:'success',labels:[os],steps:[{name:'Run sh scripts/check.sh',conclusion:'success'}]}));
  const api=async path=>path.includes('workflows')?{workflow_runs:[run]}:{jobs};
  assert.equal((await checks(sha,api)).length,2);
  jobs[1].conclusion='failure';
  await assert.rejects(checks(sha,api));
  jobs.pop();
  await assert.rejects(checks(sha,api));
  run.conclusion='failure';
  await assert.rejects(checks(sha,api));
});

test('GitHub App adapter scopes the token and sends only one immutable ref',async t=>{
  const {root}=fixture(t);
  const appKey=join(root,'app-fixture');
  const key=generateKeyPairSync('rsa',{modulusLength:2048});
  writeFileSync(appKey,key.privateKey.export({format:'pem',type:'pkcs8'}));
  const fetch=globalThis.fetch;
  t.after(()=>{globalThis.fetch=fetch});
  globalThis.fetch=async(url,options)=>{
    assert.equal(url,'https://api.github.com/app/installations/123/access_tokens');
    assert.equal(options.redirect,'error');
    assert.equal(options.method,'POST');
    assert.deepEqual(JSON.parse(options.body),{repository_ids:[repoId],permissions:{contents:'write'}});
    assert.match(options.headers.Authorization,/^Bearer /);
    return {ok:true,json:async()=>({token:'disposable',permissions:{contents:'write'}})};
  };
  const id='f'.repeat(40);
  let pushed=false;
  const transport=publisher({appId:'fixture',installationId:123,appKey},(dir,args,input,env)=>{
    assert.deepEqual(args,['push','--no-follow-tags','https://github.com/'+repository+'.git',
      id+':refs/tags/v0.7.3']);
    assert.match(env.GIT_CONFIG_VALUE_0,/^Authorization: Basic /);
    pushed=true;
  });
  await assert.rejects(transport.push(root,'v0.7.3',id,()=>{throw Error('revoked')}));
  assert.equal(pushed,false);
  await transport.push(root,'v0.7.3',id,()=>{});
  assert.equal(pushed,true);
});

test('unavailable review, interrupted signing and wrong credentials never publish',async t=>{
  const {service,review,transport,config,root,restart}=fixture(t);
  const original=transport.prepare;
  transport.prepare=()=>{throw Error('offline')};
  await assert.rejects(review());
  transport.prepare=original;
  const old=config.signingKey;
  config.signingKey=join(root,'absent');
  await assert.rejects(service.request('approve',await review()));
  assert.equal(transport.existing(root,manifest.version),'');
  config.signingKey=old;
  const pin=config.pin;
  config.pin='ssh-ed25519 invalid';
  await assert.rejects(service.request('approve',await review()));
  assert.equal(transport.existing(root,manifest.version),'');
  config.pin=pin;
  const push=transport.push;
  transport.push=()=>{throw Error('interrupted')};
  await assert.rejects(service.request('approve',await review()));
  const signed=service.state.tags[manifest.version];
  assert.ok(signed.id && !signed.published);
  transport.push=push;
  const next=restart();
  const result=await next.request('approve',await review(next));
  assert.equal(result.id,signed.id);
});

test('practice console rejects publishing, replay and foreign requests without any listener',t=>{
  const {root}=fixture(t);
  execFileSync(process.execPath,['--input-type=module','-e',`
    import http from 'node:http';
    import {syncBuiltinESMExports} from 'node:module';
    import {mkdirSync,writeFileSync} from 'node:fs';
    import {generateKeyPairSync,createHash,sign} from 'node:crypto';
    import assert from 'node:assert/strict';
    let handler;
    http.createServer=fn=>({listen(port,host){
      assert.equal(host,'127.0.0.1');
      handler=fn;
    }});
    syncBuiltinESMExports();
    const dir=process.env.HOME+'/.lemma-authority/';
    mkdirSync(dir,{mode:0o700});
    const {publicKey,privateKey}=generateKeyPairSync('ec',{namedCurve:'prime256v1'});
    const origin='https://signer.invalid';
    writeFileSync(dir+'authority.json',JSON.stringify({origin,login:'fixture',appId:'fixture',installationId:1}));
    writeFileSync(dir+'credential.json',JSON.stringify({credential:'demo',
      publicKey:publicKey.export({type:'spki',format:'der'}).toString('base64url')}));
    process.argv[2]='practice';
    await import('./authority/server.mjs');
    async function post(url,body={},headers={},expected=200){
      let value,status;
      await handler({method:'POST',url,headers:{host:'signer.invalid','tailscale-user-login':'fixture',
        origin,'content-type':'application/json',...headers},
        async *[Symbol.asyncIterator](){yield Buffer.from(JSON.stringify(body))}},
        {setHeader(){},writeHead(code){status=code},end(data){value=JSON.parse(data)}});
      assert.equal(status,expected);
      return value;
    }
    assert.equal((await post('/mode')).practice,true);
    await post('/probe',{},{origin:'https://worker.invalid'},403);
    await post('/probe',{}, {'tailscale-user-login':'other'},403);
    const {challenge}=await post('/probe');
    const hash=v=>createHash('sha256').update(v).digest();
    const client=Buffer.from(JSON.stringify({origin,type:'webauthn.get',challenge}));
    const auth=Buffer.concat([hash('signer.invalid'),Buffer.from([5,0,0,0,0])]);
    const input={id:'demo',client:client.toString('base64url'),auth:auth.toString('base64url'),
      signature:sign('sha256',Buffer.concat([auth,hash(client)]),privateKey).toString('base64url')};
    assert.equal((await post('/proof',input)).verified,true);
    await post('/proof',input,{},403);
    await post('/approve',input,{},403);
  `],{env:{HOME:root,PATH:process.env.PATH}});
});

test('guest boot preflight checks private modes, matching public pin and suspension',t=>{
  const {root,config}=fixture(t);
  // Simulate the installed layout, with only the fixed key directory relocated.
  const state=join(root,'.lemma-authority');
  mkdirSync(state,{mode:0o700});
  writeFileSync(join(root,'proposal.mjs'),readFileSync('authority/proposal.mjs'));
  writeFileSync(join(root,'preflight.mjs'),readFileSync('deployment/preflight.mjs','utf8')
    .replaceAll('/etc/lemma-authority',()=>root));
  const release=join(root,'release'),appKey=join(root,'app.pem');
  writeFileSync(release,readFileSync(config.signingKey),{mode:0o600});
  const key=generateKeyPairSync('rsa',{modulusLength:2048});
  writeFileSync(appKey,key.privateKey.export({type:'pkcs8',format:'pem'}),{mode:0o600});
  writeFileSync(join(state,'authority.json'),JSON.stringify({origin:'https://fixture.ts.net',
    login:'owner@invalid',installationId:123,appId:'Test',signingKey:release,appKey,pin:config.pin}),{mode:0o600});
  writeFileSync(join(state,'credential.json'),JSON.stringify({credential:'fixture',
    publicKey:config.publicKey}),{mode:0o600});
  const run=()=>execFileSync(process.execPath,['preflight.mjs','serve'],
    {cwd:root,env:{HOME:root,PATH:process.env.PATH},stdio:'pipe'});
  run();
  chmodSync(appKey,0o644);
  assert.throws(run);
  chmodSync(appKey,0o600);
  writeFileSync(join(state,'SUSPENDED'),'suspended');
  assert.throws(run);
});
