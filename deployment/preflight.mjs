// Console and boot check. Never sign with a provisioned key or print identifiers.
import {lstatSync,readFileSync} from 'node:fs';
import {createPublicKey,createPrivateKey} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {homedir} from 'node:os';
import {join} from 'node:path';
import {requireThat} from './proposal.mjs';

function checkFile(path) {
  const info=lstatSync(path);
  requireThat(info.isFile() && info.nlink===1 && info.uid===process.getuid() &&
    !(info.mode & 0o077),'private file');
}

function privateFile(path) {
  checkFile(path);
  return readFileSync(path);
}

try {
  const root=join(homedir(),'.lemma-authority');
  const cfg=JSON.parse(privateFile(join(root,'authority.json')));
  const origin=new URL(cfg.origin);
  requireThat(origin.origin===cfg.origin && /^https:\/\/[a-z0-9.-]+\.ts\.net$/.test(cfg.origin)
    && !origin.hostname.endsWith('.invalid') && /^[^\s@]+@[^\s@]+$/.test(cfg.login)
    && /^[a-zA-Z0-9]+$/.test(cfg.appId) && Number.isSafeInteger(cfg.installationId)
    && cfg.installationId>0 && cfg.appKey==='/etc/lemma-authority/app.pem'
    && cfg.signingKey==='/etc/lemma-authority/release','configuration');
  const ssh=args=>execFileSync('/usr/bin/ssh-keygen',args,
    {stdio:['ignore','pipe','pipe'],timeout:5000,env:{PATH:'/usr/bin:/bin'}}).toString().trim();
  checkFile(cfg.signingKey);
  const pub=ssh(['-y','-P','','-f',cfg.signingKey]).split(' ').slice(0,2).join(' ');
  requireThat(pub.startsWith('ssh-ed25519 ') && pub===cfg.pin,'pin');
  const app=createPrivateKey({key:privateFile(cfg.appKey),passphrase:''});
  requireThat(app.asymmetricKeyType==='rsa' && app.asymmetricKeyDetails.modulusLength>=2048,'App key');
  if(process.argv[2]==='serve'){
    const pin=JSON.parse(privateFile(join(root,'credential.json')));
    const ec=createPublicKey({key:Buffer.from(pin.publicKey,'base64url'),format:'der',type:'spki'});
    requireThat(ec.asymmetricKeyDetails.namedCurve==='prime256v1' && pin.credential,'credential');
    requireThat(!lstatSync(join(root,'SUSPENDED'),{throwIfNoEntry:false}),'suspended');
  }
  console.log('Local configuration and key types match. Verify custody and fingerprint separately.');
} catch {
  console.error('Preflight failed. Check private file owners, configuration, pin, key compatibility, enrollment and suspension.');
  process.exitCode=1;
}
