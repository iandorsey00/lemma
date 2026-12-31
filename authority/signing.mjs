import { execFileSync } from 'node:child_process';
import { createHash, createPublicKey, randomBytes, sign, verify } from 'node:crypto';
import { closeSync, existsSync, fsyncSync, openSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { bare, channel, fingerprint, git, github, hash, prepare, remote, repository, repoId, requireThat } from './proposal.mjs';

const now = () => Math.floor(Date.now()/1000);
const encoded = value => Buffer.from(JSON.stringify(value)).toString('base64url');
const decode = value => Buffer.from(value, 'base64url');
const sha256 = bytes => createHash('sha256').update(bytes).digest();

// Single locally pinned ES256 credential, with a fixed RP and no iframe delegation.
export function verifyApproval(config, challenge, assertion) {
  const {origin,credential,publicKey} = config;
  const client = decode(assertion.client);
  const data = JSON.parse(client);
  const auth = decode(assertion.auth);
  const flags = auth[32];
  requireThat(assertion.id === credential && data.type === 'webauthn.get' &&
    data.origin === origin && !data.crossOrigin && !data.topOrigin && data.challenge === challenge &&
    auth.length >= 37 && auth.subarray(0,32).equals(sha256(new URL(origin).hostname)) &&
    (flags & 5) === 5 && !(flags & 64) && (!(flags & 16) || (flags & 8)), 'Invalid assertion');
  const key = createPublicKey({key:decode(publicKey), format:'der', type:'spki'});
  requireThat(key.asymmetricKeyType === 'ec' && key.asymmetricKeyDetails.namedCurve === 'prime256v1' &&
    verify('sha256', Buffer.concat([auth,sha256(client)]), key, decode(assertion.signature)),
    'Invalid passkey');
}

function header(p) {
  return 'object '+p.sha+'\ntype commit\ntag '+p.tag+'\n';
}

export function signTag(p, key, timestamp) {
  requireThat(p.repository === repository && p.repoId === repoId && /^[0-9a-f]{40}$/.test(p.sha)
    && p.tag === p.manifest.version && p.channel === channel(p.tag), 'Unexpected target');
  const body = header(p) + 'tagger Lemma <> '+timestamp+' +0000\n\n' +
    [p.tag+' · '+p.channel, p.manifest.en, p.manifest.zh,
     'Repository '+p.repository, 'Proposal SHA256 '+fingerprint(p)].join('\n\n')+'\n';
  requireThat(!body.includes('-----BEGIN SSH SIGNATURE-----'), 'Invalid tag message');
  const signature = execFileSync('/usr/bin/ssh-keygen', ['-Y','sign','-n','git','-f',key], {
    input:body, stdio:['pipe','pipe','pipe'], timeout:10000
  });
  return body + signature.toString('ascii');
}

export function verifyTag(dir, p, raw, pin) {
  const split = raw.indexOf('-----BEGIN SSH SIGNATURE-----');
  requireThat(split > 0 && raw.startsWith(header(p)+'tagger Lemma <> ') &&
    /^ssh-ed25519 [A-Za-z0-9+/=]+$/.test(pin), 'Invalid tag');
  const allowed = join(dir,'allowed'), signature = join(dir,'signature');
  writeFileSync(allowed, 'lemma '+pin+'\n');
  writeFileSync(signature, raw.slice(split));
  execFileSync('/usr/bin/ssh-keygen',['-Y','verify','-n','git','-I','lemma','-f',allowed,'-s',signature],
    {input:raw.slice(0,split),stdio:['pipe','pipe','pipe'],timeout:10000});
  return git(dir,['hash-object','-w','-t','tag','--stdin'],raw).toString().trim();
}

async function installationToken(config) {
  const timestamp = now();
  const body = encoded({alg:'RS256',typ:'JWT'})+'.'+encoded({
    iss:config.appId,iat:timestamp-60,exp:timestamp+300
  });
  const jwt = body+'.'+sign('RSA-SHA256',Buffer.from(body),readFileSync(config.appKey)).toString('base64url');
  const result = await github('/app/installations/'+config.installationId+'/access_tokens',{
    method:'POST',headers:{Authorization:'Bearer '+jwt,'Content-Type':'application/json'},
    body:JSON.stringify({repository_ids:[repoId],permissions:{contents:'write'}})
  });
  requireThat(result.token && result.permissions.contents === 'write', 'Publisher unavailable');
  return result.token;
}

export function publisher(config, runGit = git) {
  return {
    prepare,
    existing(dir,tag) {
      return runGit(dir,['ls-remote','--refs',remote,'refs/tags/'+tag]).toString().split('\t')[0];
    },
    async push(dir, tag, id, guard) {
      const token = await installationToken(config);
      const basic = Buffer.from('x-access-token:'+token).toString('base64');
      guard();
      runGit(dir,['push','--no-follow-tags',remote,id+':refs/tags/'+tag],undefined,{
        GIT_CONFIG_COUNT:'1',GIT_CONFIG_KEY_0:'http.https://github.com/.extraHeader',
        GIT_CONFIG_VALUE_0:'Authorization: Basic '+basic
      });
    },
    read(dir,tag) {
      runGit(dir,['fetch','--no-tags','--no-recurse-submodules',remote,'refs/tags/'+tag]);
      return runGit(dir,['cat-file','tag','FETCH_HEAD']).toString();
    }
  };
}

export class Authority {
  constructor(root, config, transport = publisher(config), clock = now) {
    this.root = root;
    this.config = config;
    this.transport = transport;
    this.clock = clock;
    this.file = join(root,'history.json');
    this.state = existsSync(this.file) ? JSON.parse(readFileSync(this.file)) : {events:[],tags:{}};
    this.pending = null;
    this.busy = false;
  }

  record(event,p,id) {
    const entry = {event, time:this.clock(), tag:p?.tag, sha:p?.sha, proposal:p && fingerprint(p), id};
    this.state.events.push(entry);
    const path = this.file+'.new';
    const fd = openSync(path,'w',0o600);
    try {
      writeFileSync(fd,JSON.stringify(this.state));
      fsyncSync(fd);
    } finally { closeSync(fd); }
    renameSync(path,this.file);
    const directory = openSync(this.root,'r');
    try { fsyncSync(directory); } finally { closeSync(directory); }
  }

  guard(expires) {
    requireThat(!existsSync(join(this.root,'SUSPENDED')) && this.clock() < expires,'Expired or suspended');
  }

  async request(action, input) {
    requireThat(!this.busy,'Busy');
    this.busy = true;
    try {
      if (action === 'history') return this.state.events.slice(-30).reverse();
      if (action === 'cancel') {
        if (this.pending) this.record('cancelled',this.pending.proposal);
        this.pending = null;
        return {};
      }
      if (action === 'review') {
        this.pending = null;
        this.guard(Infinity);
        const proposal = await bare(dir=>this.transport.prepare(dir,input.pr,this.clock()));
        const digest = fingerprint(proposal);
        const nonce = randomBytes(32).toString('base64url');
        const expires = Math.min(proposal.expires,this.clock()+120);
        const challenge = sha256(JSON.stringify(['lemma.publish.v1',digest,nonce,expires])).toString('base64url');
        this.pending = {proposal,digest,expires,challenge};
        this.record('proposed',proposal);
        return {...this.pending,credential:this.config.credential};
      }
      const pending = this.pending;
      this.pending = null;
      requireThat(pending && pending.digest === input.digest,'No matching review');
      const {proposal:p,expires,challenge} = pending;
      if (action === 'reject') {
        this.record('rejected',p);
        return {};
      }
      requireThat(action === 'approve','Unsupported operation');
      try {
        this.guard(expires);
        verifyApproval(this.config,challenge,input.assertion);
        this.record('approved-passkey',p);
        return await bare(dir=>this.#publish(dir,p,pending.digest,expires));
      } catch (error) {
        this.record('failed',p);
        throw error;
      }
    } finally { this.busy = false; }
  }

  async #publish(dir,p,digest,expires) {
    const live = await this.transport.prepare(dir,p.pr,p.created);
    requireThat(fingerprint(live) === digest && fingerprint(p) === digest, 'Proposal changed');
    const prior = this.state.tags[p.tag];
    const existing = this.transport.existing(dir,p.tag);
    requireThat(!prior?.published && (!existing || existing === prior?.id), 'Tag already exists');
    this.guard(expires);
    if (prior) {
      requireThat(prior.source === fingerprint({...p,created:0,expires:0}), 'Signed inputs changed');
    } else {
      const raw = signTag(p,this.config.signingKey,this.clock());
      const id = verifyTag(dir,p,raw,this.config.pin);
      this.state.tags[p.tag] = {id,raw,manifest:p.manifest,manifestDigest:p.manifestDigest,source:fingerprint({...p,created:0,expires:0})};
      this.record('signed',p,id);
    }
    const signed = this.state.tags[p.tag];
    const id = verifyTag(dir,p,signed.raw,this.config.pin);
    requireThat(id === signed.id, 'Signed object changed');
    const guard = () => this.guard(expires);
    guard();
    if (!existing) await this.transport.push(dir,p.tag,id,guard);
    const raw = this.transport.read(dir,p.tag);
    requireThat(raw === signed.raw && verifyTag(dir,p,raw,this.config.pin) === id &&
      this.transport.existing(dir,p.tag) === id, 'Read-back failed');
    signed.published = true;
    this.record('published',p,id);
    return {id,sha:p.sha,tag:p.tag,prerelease:p.channel !== 'stable'};
  }
}
