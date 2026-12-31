'use strict';
const el = id => document.getElementById(id);
const zh = localStorage.getItem('locale') ? localStorage.getItem('locale') === 'zh' : navigator.language.startsWith('zh');
const tr = (en,cn) => zh ? cn : en;
document.documentElement.lang = zh ? 'zh-Hans' : 'en';
const labels = {
  probe:tr('Test passkey without signing','测试通行密钥（不签名）'),
  title:tr('Release review','版本审核'),locale:tr('简体中文','English'),
  label:tr('Lemma pull request number','Lemma 拉取请求编号'),review:tr('Review','审核'),
  enroll:tr('Create signing passkey','创建授权通行密钥'),diff:tr('Review exact changes on GitHub ↗','在 GitHub 查看确切更改 ↗'),
  historyLabel:tr('Recent activity','最近记录'),reject:tr('Reject','拒绝'),cancel:tr('Cancel','取消'),
  warning:tr('Publishing makes this code available to eligible accounts. Installation requires separate confirmation in Lemma.',
    '发布后，符合条件的账户可获取此代码。安装仍需在 Lemma 中单独确认。')
};
for (const [id,value] of Object.entries(labels)) el(id).textContent=value;
el('locale').onclick=()=>{localStorage.setItem('locale',zh?'en':'zh');location.reload()};
const message = text => {el('status').textContent=text};
const b64 = data => btoa(String.fromCharCode(...new Uint8Array(data))).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
const bytes = value => Uint8Array.from(atob(value.replaceAll('-','+').replaceAll('_','/')),s=>s.charCodeAt(0));
const date = time => new Date(time*1000).toLocaleString(zh?'zh-CN':'en');
async function post(action,body={}) {
  const r = await fetch('/'+action,{method:'POST',body:JSON.stringify(body),
    headers:{'Content-Type':'application/json'},redirect:'error',credentials:'omit',cache:'no-store'});
  if (!r.ok) throw new Error('Declined');
  return r.json();
}
function item(parent,tag,text) {
  const node=document.createElement(tag);
  node.textContent=text;
  el(parent).append(node);
  return node;
}
const activity = {
  proposed:tr('Proposed','已提议'),rejected:tr('Rejected','已拒绝'),cancelled:tr('Cancelled','已取消'),
  'approved-passkey':tr('Passkey verified','通行密钥已验证'),signed:tr('Signed','已签名'),
  published:tr('Published','已发布'),failed:tr('Unconfirmed','未确认')
};
async function historyList(){
  const list=await post('history');
  el('history').replaceChildren();
  for(const row of list){
    const link=item('history',row.event==='published'?'a':'p',
      row.tag+' · '+activity[row.event]+' · '+row.sha.slice(0,10)+' · '+date(row.time));
    if(row.event==='published')link.href='https://github.com/iandorsey00/lemma/tree/'+row.tag;
  }
}
let review;
function show(result) {
  review=result;
  const p=result.proposal;
  el('facts').replaceChildren();
  el('files').replaceChildren();
  el('version').textContent=p.tag+' · '+({stable:tr('Stable','稳定版'),rc:tr('Candidate','候选版'),dev:tr('Development','开发版')})[p.channel];
  el('notes').textContent=tr(p.manifest.en,p.manifest.zh);
  const field=(label,value)=>{item('facts','dt',label);item('facts','dd',value)};
  field(tr('Repository','代码库'),p.repository+' #'+p.pr);
  field(tr('Commit','提交'),p.sha);
  field(tr('Base','基准提交'),p.base);
  field(tr('Checks','检查结果'),p.ci.map(c=>c.os+' ✓ #'+c.run).join(' · '));
  field(tr('Scope','范围'),tr('Mobile web + worker · schema 1 unchanged','移动网页与后台服务 · 数据架构 1 不变'));
  field(tr('Privileges','权限'),tr('Sign and publish one tag. Code runs as the Mac user after installation.',
    '签名并发布一个标签。安装后代码以 Mac 当前用户身份运行。'));
  field(tr('Minimum updater','最低更新器版本'),p.minimumUpdater);
  field(tr('Rollback','回滚'),p.rollback==='manual'?tr('Manual','手动'):tr('Requires recovery agent','需要恢复代理'));
  field(tr('Sensitive paths','敏感路径'),p.sensitive.join(', ')||'—');
  field(tr('Dependency files','依赖项文件'),p.dependencies.join(', ')||'—');
  field(tr('Approval expires','授权到期时间'),date(result.expires));
  field(tr('Proposal SHA-256','提案 SHA-256'),result.digest);
  el('diff').href='https://github.com/'+p.repository+'/compare/'+p.base+'...'+p.sha;
  el('changes').textContent=tr('Changed files','更改的文件')+' ('+p.files.length+')';
  for(const file of p.files)item('files','li',file.change+' · '+file.path);
  el('approve').textContent=tr('Sign and publish ','签名并发布 ')+p.tag;
  el('proposal').hidden=false;
  el('controls').hidden=true;
  message(tr('Awaiting passkey approval','等待通行密钥授权'));
}
function run(task){
  return async()=>{
    for(const button of document.querySelectorAll('button'))button.disabled=true;
    try{await task()}
    catch{
      message(tr('Action unconfirmed. Check history, then review again.','操作未确认。请查看历史记录，然后重新审核。'));
      el('proposal').hidden=true;
      if(el('enroll').hidden)el('controls').hidden=false;
      await historyList().catch(()=>{});
    }finally{for(const button of document.querySelectorAll('button'))button.disabled=false}
  };
}
el('review').onclick=run(async()=>{
  if(!el('pr').reportValidity())return;
  message(tr('Checking source and CI…','正在检查源码与持续集成…'));
  show(await post('review',{pr:Number(el('pr').value)}));
});
for(const action of ['cancel','reject']){
  el(action).onclick=run(async()=>{
    await post(action,{digest:review.digest});
    el('proposal').hidden=true;
    el('controls').hidden=false;
    message(activity[action==='cancel'?'cancelled':'rejected']);
    await historyList();
  });
}
async function assertionFor(request){
  const cred=await navigator.credentials.get({publicKey:{
    challenge:bytes(request.challenge),userVerification:'required',timeout:90000,
    rpId:location.hostname,allowCredentials:[{type:'public-key',id:bytes(request.credential)}]
  }});
  const r=cred.response;
  return {id:cred.id,client:b64(r.clientDataJSON),auth:b64(r.authenticatorData),signature:b64(r.signature)};
}
el('probe').onclick=run(async()=>{
  const result=await post('proof',await assertionFor(await post('probe')));
  if(!result.verified)throw Error('Failed');
  message(tr('Passkey verified. Nothing signed or published.','通行密钥已验证。未签名或发布。'));
});
el('approve').onclick=run(async()=>{
  const assertion=await assertionFor(review);
  message(tr('Verifying, signing and checking publication…','正在验证、签名并核对发布结果…'));
  const result=await post('approve',{digest:review.digest,assertion});
  el('proposal').hidden=true;
  el('controls').hidden=false;
  message(tr('Published ','已发布 ')+result.tag+' · '+result.id);
  await historyList();
});
el('enroll').onclick=run(async()=>{
  const cred=await navigator.credentials.create({publicKey:{
    rp:{id:location.hostname,name:'Lemma Release Authority'},
    user:{id:crypto.getRandomValues(new Uint8Array(32)),name:'owner',displayName:'Release owner'},
    challenge:crypto.getRandomValues(new Uint8Array(32)),pubKeyCredParams:[{type:'public-key',alg:-7}],
    authenticatorSelection:{userVerification:'required',residentKey:'required'},attestation:'none'
  }});
  const record={credential:cred.id,publicKey:b64(cred.response.getPublicKey())};
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(record)));
  const code=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('').slice(0,24);
  message(tr('Compare at the signer console · ','请在签名设备控制台核对 · ')+code);
  await post('enroll',record);
  message(tr('Enrolled. Restart in service mode.','已注册。请以服务模式重启。'));
  el('enroll').hidden=true;
});
run(async()=>{
  const mode=await post('mode');
  el('health').textContent=mode.practice ? tr('Practice only · Publishing disabled','仅供演练 · 已禁用发布') :
    tr('Authority online','授权服务在线');
  if(mode.pending)el('health').textContent+=tr(' · Review pending ',' · 待审核 ')+mode.pending;
  el('approve').hidden=!!mode.practice;
  el('probe').hidden=mode.suspended||mode.setup;
  if(mode.setup){el('enroll').hidden=false;return}
  if(mode.suspended)message(tr('Signing suspended','签名已暂停'));
  el('controls').hidden=mode.suspended;
  await historyList();
})();
