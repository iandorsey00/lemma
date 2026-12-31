// Install a reviewed copy in a separate signing VM. Never run from a candidate checkout.
import { createServer } from 'node:http';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { createPublicKey, randomBytes } from 'node:crypto';
import { existsSync, lstatSync, readFileSync, writeFileSync } from 'node:fs';
import { createInterface } from 'node:readline/promises';
import { Authority, verifyApproval } from './signing.mjs';
import { hash, requireThat } from './proposal.mjs';

process.umask(0o077);
const root = join(homedir(),'.lemma-authority');
const info = lstatSync(root);
requireThat(info.isDirectory() && info.uid === process.getuid() && !(info.mode & 0o077),'Private directory required');
const mode = process.argv[2];
const credential = join(root,'credential.json');
const suspension = join(root,'SUSPENDED');
if (mode === 'suspend') {
  writeFileSync(suspension,'suspended');
  writeFileSync(join(root,'revocations.log'),new Date().toISOString()+' suspended\n',{flag:'a'});
  process.exit(0);
}
const setup = mode === 'enroll';
const practice = mode === 'practice';
let probe;
requireThat((setup && !existsSync(credential)) || practice || mode === 'serve','Use enroll, practice, serve or suspend');
const config = JSON.parse(readFileSync(join(root,'authority.json')));
const origin = new URL(config.origin);
requireThat(origin.protocol === 'https:' && origin.origin === config.origin && config.login &&
  Number.isSafeInteger(config.installationId) && config.appId,'Invalid configuration');
const pinned = setup ? {} : JSON.parse(readFileSync(credential));
const service = setup ? null : new Authority(root,{...config,
  credential:pinned.credential,publicKey:pinned.publicKey});
const assets = new Map([['/', ['index.html','text/html']],['/review.js',['review.js','text/javascript']],
  ['/style.css',['style.css','text/css']]]);
let enrolling = false;

async function enroll(body) {
  requireThat(!enrolling && setup,'Enrollment closed');
  enrolling = true;
  const prompt = createInterface({input:process.stdin,output:process.stdout});
  try {
    const record = {credential:body.credential,publicKey:body.publicKey};
    const key = createPublicKey({key:Buffer.from(record.publicKey,'base64url'), type:'spki',format:'der'});
    requireThat(key.asymmetricKeyDetails.namedCurve === 'prime256v1' &&
      /^[a-zA-Z0-9_-]{10,2048}$/.test(record.credential),'Expected ES256');
    const code = hash(JSON.stringify(record)).slice(0,24);
    console.log('Compare this fingerprint with your phone:',code);
    requireThat(await prompt.question('Type the matching phone fingerprint to pin it: ') === code,'Mismatch');
    writeFileSync(credential,JSON.stringify(record),{flag:'wx'});
    return {registered:true};
  } finally {
    prompt.close();
    enrolling = false;
  }
}

createServer(async (req,res)=>{
  const respond = (value,status=200)=>{
    res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});
    res.end(JSON.stringify(value));
  };
  res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('X-Content-Type-Options','nosniff');
  try {
    requireThat(req.headers.host === origin.host && req.headers['tailscale-user-login'] === config.login,'Denied');
    if (req.method === 'GET' && assets.has(req.url)) {
      const [file,type] = assets.get(req.url);
      res.setHeader('Content-Type',type+'; charset=utf-8');
      return res.end(readFileSync(new URL(file,import.meta.url)));
    }
    requireThat(req.method === 'POST' && req.headers.origin === config.origin &&
      req.headers['content-type'] === 'application/json' && /^\/[a-z]+$/.test(req.url),'Denied');
    let data = '';
    for await (const chunk of req) {
      requireThat(data.length+chunk.length <= 16384,'Too large');
      data += chunk;
    }
    const body = JSON.parse(data);
    if (req.url === '/mode') {
      const pending = service?.pending;
      return respond({setup,practice,suspended:existsSync(suspension),
        pending:pending && pending.expires*1000>Date.now() ? pending.proposal.tag : null});
    }
    // A proof of possession has a distinct challenge and cannot authorize a tag.
    if (!setup && req.url === '/probe') {
      service.guard(Infinity);
      probe = {challenge:randomBytes(32).toString('base64url'),expires:Date.now()+90000};
      return respond({credential:service.config.credential,challenge:probe.challenge});
    }
    if (!setup && req.url === '/proof') {
      const current=probe;
      probe=null;
      service.guard(Infinity);
      requireThat(current && current.expires>Date.now(),'Expired');
      verifyApproval(service.config,current.challenge,body);
      return respond({verified:true});
    }
    requireThat(!practice || ['/review','/reject','/cancel','/history'].includes(req.url),'Practice only');
    if (setup && req.url === '/enroll') return respond(await enroll(body));
    requireThat(!setup && ['/review','/approve','/reject','/cancel','/history'].includes(req.url),'Denied');
    respond(await service.request(req.url.slice(1),body));
  } catch {
    respond({error:'Request declined'},403);
  }
}).listen(9341,'127.0.0.1');
