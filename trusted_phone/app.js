'use strict';
const tr=(en,zh)=>document.documentElement.lang==='zh-Hans'?zh:en;
const el=id=>document.getElementById(id);
const statusMessage=text=>{el('status').textContent=text};
let key, db, view=0;
const b64=buffer=>btoa(String.fromCharCode(...new Uint8Array(buffer)));
const utf8=new TextEncoder();
function database(){
  return new Promise((resolve,reject)=>{
    const req=indexedDB.open('lemma-trust',1);
    req.onupgradeneeded=()=>req.result.createObjectStore('keys');
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
}
function stored(value){
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('keys',value===undefined?'readonly':'readwrite');
    const store=tx.objectStore('keys');
    const req=value===undefined?store.get('browser'):value===null?store.delete('browser'):store.put(value,'browser');
    tx.oncomplete=()=>resolve(req.result);
    tx.onabort=()=>reject(tx.error);
  });
}
async function post(path,body,extra={}){
  const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json',...extra},
    body,cache:'no-store',credentials:'omit',redirect:'error'});
  if(!r.ok) throw new Error(String(r.status));
  return r.json();
}
async function signed(path,data){
  const pair=key;
  const {nonce}=await post('/challenge','{}');
  const body=JSON.stringify(data);
  const bytes=utf8.encode(['Lemma/1',location.origin,path,nonce,body].join('\n'));
  const sig=await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},pair.privateKey,bytes);
  return post(path,body,{'X-Lemma-Key':b64(await crypto.subtle.exportKey('raw',pair.publicKey)),
    'X-Lemma-Nonce':nonce,'X-Lemma-Signature':b64(sig)});
}
function reset(){
  if(el('software').open)el('software').close();
  ++view;
  el('source').hidden=true;
  el('mode').replaceChildren();
  el('tools').hidden=true;
  el('logo').hidden=true;
  el('logo').removeAttribute('src');
  el('wall').hidden=true;
  el('wall').removeAttribute('src');
  document.body.classList.remove('themed');
  el('log').replaceChildren();
  el('question').value=el('code').value='';
  el('chat').hidden=el('end').hidden=el('log').hidden=el('pairing').hidden=true;
  el('name').textContent=tr('Private chat','私人聊天');
  el('note').textContent=tr('Lemma · Private connection','Lemma · 私密连接');
  statusMessage(tr('Checking this browser…','正在验证浏览器…'));
}
function invite(message){
  reset();
  el('pairing').hidden=false;
  statusMessage(message);
}
function display(reply){
  el('name').textContent=reply.name;
  el('tools').hidden=false;
  if(sessionStorage.getItem('lemma-result')){
    sessionStorage.removeItem('lemma-result');
    el('update').click();
  }
  if(reply.logo){
    el('logo').src='data:image/png;base64,'+reply.logo;
    el('logo').hidden=false;
  }
  if(reply.wallpaper){
    el('wall').src='data:image/jpeg;base64,'+reply.wallpaper;
    el('wall').hidden=false;
    document.body.classList.add('themed');
  }
  el('pairing').hidden=true;
  el('chat').hidden=el('log').hidden=el('end').hidden=false;
  const labels={
    profile:tr('Profile','个人资料'),
    memories:tr('Saved memories','已确认的记忆'),
    inferred:tr('Inferences · unconfirmed','推测 · 未确认'),
    notes:tr('Reference notes','参考笔记'),
    documents:tr('Documents','文档')
  };
  const mode=el('mode');
  mode.add(new Option(tr('Temporary · No sources','临时 · 不读取资料'),''));
  for(const [value,label] of Object.entries(labels)){
    if(reply.access?.includes(value))mode.add(new Option(label,value));
  }
  mode.value='';
  el('source').hidden=false;
  el('note').textContent=mode.length>1
    ?tr('Personal · Read only · Resets after each question','个人 · 只读 · 每次提问后重置')
    :tr('Personal · Saved context off · Approve on Mac','个人 · 已关闭资料访问 · 请在 Mac 上授权');
  statusMessage('');
}
async function resume(){
  reset();
  const id=view;
  try{
    if(!db) db=await database();
    key=await stored();
    if(!key)return invite('');
    const result=await signed('/resume',{});
    if(id===view)display(result);
  }catch(e){
    if(id!==view)return;
    if(e.message==='401')invite(tr('Pair again using a fresh Mac code.','请在 Mac 上获取新的配对码，重新配对。'));
    else statusMessage(tr('Could not reconnect. Check Tailscale, Safari storage and your Mac, then reload.','无法重新连接。请检查 Tailscale、Safari 存储设置和 Mac，然后刷新页面。'));
  }
}
el('pair').onsubmit=async e=>{
  e.preventDefault();
  const button=e.target.querySelector('button');
  button.disabled=true;
  const id=view;
  try{
    const pair=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
    await stored(pair);
    key=await stored();
    if(!key || key.privateKey.extractable)throw new Error('storage');
    const reply=await signed('/pair',{code:el('code').value});
    if(view===id)display(reply);
  }catch{statusMessage(tr('Pairing failed. Use regular Safari and check your Mac code.','配对失败。请使用 Safari 普通浏览窗口，并核对 Mac 上的配对码。'))}
  finally{button.disabled=false;el('code').value=''}
};
function append(text,type){
  const item=document.createElement('div');
  item.textContent=text;
  item.className=type;
  el('log').append(item);
  item.scrollIntoView({block:'start'});
}
el('chat').onsubmit=async event=>{
  event.preventDefault();
  const q=el('question'), text=q.value.trim(), btn=event.target.querySelector('button');
  if(!text||btn.disabled)return;
  if(text.startsWith('/')||utf8.encode(text).length>1000){
    statusMessage(tr('Use plain text up to 1,000 UTF-8 bytes. Commands are disabled.','请使用纯文本，最多 1000 个 UTF-8 字节。此处不支持命令。'));return;
  }
  const id=view;
  const mode=el('mode'), source=mode.value;
  append(mode.selectedOptions[0].text+'\n'+text,'user');
  mode.value='';
  q.value='';btn.disabled=true;
  statusMessage(tr('Thinking on your Mac…','正在 Mac 上思考…'));
  try{
    const reply=source ? await signed('/context',{mode:source,text})
                       : await signed('/chat',{action:'chat',text});
    if(view===id){append([reply.answer,...(reply.sources||[])].join('\n'),'answer');statusMessage('')}
  }catch(e){
    if(id!==view)return;
    if(e.message==='401')invite(tr('Access ended. Reload or pair again.','连接已结束。请刷新页面或重新配对。'));
    else if(e.message==='403'){
      mode.length=1;
      el('note').textContent=tr('Reload to refresh permissions','重新加载以刷新权限');
      statusMessage(tr('Access denied. Check permissions on your Mac.','访问被拒绝，请检查 Mac 上的权限。'));
      if(!q.value)q.value=text;
    }
    else{statusMessage(tr('No answer. Check your connection and Ollama.','没有收到回复。请检查网络连接和 Ollama。'));if(!q.value)q.value=text}
  }finally{btn.disabled=false}
};
el('end').onclick=async()=>{
  if(!confirm(tr('Revoke this browser? You’ll need another code from the Mac.','要取消此浏览器的配对吗？再次连接时需要在 Mac 上获取新的配对码。')))return;
  reset();
  try{
    await signed('/end',{});
    await stored(null);
    key=null;
    invite(tr('This browser was revoked.','已取消此浏览器的配对。'));
  }catch{statusMessage(tr('Could not confirm revocation. Use the revoke command on your Mac.','无法确认是否已取消配对。请在 Mac 上运行 revoke 命令。'))}
};
window.addEventListener('pagehide',reset);
window.addEventListener('pageshow',resume);

el('clear').onclick=()=>{
  if(!confirm(tr('Delete the messages and draft in this tab? Pairing stays active.',
                 '删除本页的对话和草稿？配对将保留。')))return;
  ++view;
  el('log').replaceChildren();
  el('mode').value='';
  el('question').value='';
  statusMessage('');
};
// Software controls never share chat state or store installation offers on disk.
const panel=el('software');
const channelNames={stable:tr('Stable','稳定版'),rc:tr('Release candidate','候选版'),dev:tr('Development','开发版')};
const stages={
  idle:tr('Ready to check','可以检查更新'), checking:tr('Checking signed releases…','正在检查签名版本…'),
  available:tr('Update available','有可用更新'), awaiting:tr('Review before installing','请在安装前核对'),
  current:tr('Up to date','已是最新版本'), fetching:tr('Downloading…','正在下载…'), downloading:tr('Downloading…','正在下载…'),
  verifying:tr('Verifying signature…','正在验证签名…'), building:tr('Building on your Mac…','正在 Mac 上构建…'),
  testing:tr('Running tests…','正在运行测试…'), backing_up:tr('Preparing backup…','正在准备备份…'),
  installing:tr('Installing…','正在安装…'), restarting:tr('Restarting service…','正在重启服务…'),
  checking_health:tr('Checking service health…','正在检查服务状态…'), completed:tr('Update complete','更新完成'),
  failed:tr('Update failed','更新失败'), rolling_back:tr('Rolling back…','正在回滚…'),
  restored:tr('Previous version restored','已恢复上一版本')
};
let updateView=0, poll;
el('softwareTitle').textContent=tr('Software updates','软件更新');
el('channelLabel').textContent=tr('Release channel','发布渠道');
el('closeUpdate').ariaLabel=tr('Close','关闭');
el('closeUpdate').onclick=()=>panel.close();
panel.onclose=()=>{
  ++updateView;
  clearTimeout(poll);
  sessionStorage.removeItem('lemma-updating');
  clearReview();
};
function clearReview(){
  el('actions').replaceChildren();
  el('versions').replaceChildren();
  el('review').hidden=true;
  el('changes').textContent=el('compat').textContent=el('releaseName').textContent='';
  el('channel').hidden=el('channelLabel').hidden=true;
}
function action(label,handler,secondary=false){
  const button=document.createElement('button');
  button.textContent=label;
  button.onclick=handler;
  if(secondary)button.className='secondary';
  el('actions').append(button);
}
function row(label,value){
  const term=document.createElement('dt'),detail=document.createElement('dd');
  term.textContent=label;
  detail.textContent=value||'—';
  el('versions').append(term,detail);
}
function showSoftware(info){
  clearReview();
  const date=t=>t?new Date(t*1000).toLocaleString():'';
  el('progress').textContent=stages[info.phase]+(info.error?' · '+stages[info.error]:'');
  row(tr('Mac app','Mac 应用'),info.desktop);
  row(tr('Web worker','网页服务'),info.current);
  row(tr('Running','运行版本'),info.running);
  row(tr('Last successful update','上次成功更新'),date(info.last));
  row(tr('Health check','健康检查'),date(info.health));
  row(tr('Rollback version','回滚版本'),info.previous);
  const check=value=>value?tr('Ready','正常'):tr('Check on Mac','请在 Mac 上检查');
  row(tr('Worker health','服务健康状态'),check(info.ready));
  if(info.failedAt)row(tr('Last failure','上次失败'),date(info.failedAt));
  if(info.backupAt)row(tr('Last swap backup','上次替换备份'),date(info.backupAt));
  if(info.pairingExpires)row(tr('Pair again before','请在此日期前重新配对'),date(info.pairingExpires));
  if(info.agent!==undefined)row(tr('Recovery agent','恢复代理'),check(info.agent));
  if(info.model!==undefined)row(tr('Chat model installed','聊天模型已安装'),check(info.model));
  if(info.lowSpace)row(tr('Storage','存储空间'),tr('Free at least 2 GiB','请腾出至少 2 GiB'));
  if(info.blocked){
    el('progress').textContent=tr('Recovery unconfirmed. Check on Mac before retrying.','恢复未确认。请先在 Mac 上检查。');
    el('channel').hidden=el('channelLabel').hidden=true;
    return;
  }
  const channel=el('channel');
  channel.hidden=el('channelLabel').hidden=false;
  channel.replaceChildren(...info.channels.map(v=>new Option(channelNames[v],v)));
  channel.value=info.channel;
  channel.disabled=info.busy;
  channel.onchange=()=>{
    if(confirm(tr('Change this account’s channel to ','将此账户的发布渠道改为 ')+channelNames[channel.value]+'?')){
      software('/channel',{channel:channel.value});
    }else channel.value=info.channel;
  };
  if(info.busy){
    row(tr('Target','目标版本'),info.target);
    poll=setTimeout(()=>software(),2500);
    return;
  }
  const release=info.release;
  if(release){
    const restore=info.confirmation.action==='restore';
    el('review').hidden=false;
    el('releaseName').textContent=release.version+' · '+release.commit.slice(0,10);
    el('changes').textContent=restore?tr('Local backup integrity checked.','本地备份完整性已验证。'):
      release.date+' · '+tr('Signature verified','签名已验证')+'\n'+tr(release.en,release.zh);
    el('compat').textContent=tr('Mobile web and worker only · macOS 14+ · No desktop or data changes. Reload clears this tab’s chat and draft.',
      '仅更新移动网页与后台服务 · macOS 14 及以上 · 桌面应用和数据不变。刷新会清除此页聊天与草稿。');
    const label=restore?tr('Restore','恢复'):tr('Install','安装');
    action(label+' '+release.version,()=>{
      if(confirm(label+' '+release.version+' ('+release.commit.slice(0,10)+')?')){
        software('/install',info.confirmation);
      }
    });
    action(tr('Cancel','取消'),()=>software('/cancel'),true);
    panel.scrollTop=panel.scrollHeight;
  }else{
    action(tr('Check for updates','检查更新'),()=>software('/updates'));
    if(info.previous)action(tr('Review rollback','查看回滚选项'),()=>software('/restore'),true);
  }
}
async function software(path='/software',body={}){
  clearTimeout(poll);
  const id=++updateView;
  if(path!=='/software'||!el('versions').children.length){
    clearReview();
    el('progress').textContent=path==='/install'?stages.installing:stages.checking;
  }
  try{
    const info=await signed(path,body);
    if(id!==updateView||!panel.open)return;
    if(info.accepted)return software();
    if(info.busy)sessionStorage.setItem('lemma-updating','1');
    else if(sessionStorage.getItem('lemma-updating')){
      sessionStorage.removeItem('lemma-updating');
      if(['completed','restored'].includes(info.phase)){
        sessionStorage.setItem('lemma-result','1');
        location.reload();
        return;
      }
    }
    showSoftware(info);
  }catch(e){
    if(id!==updateView||!panel.open)return;
    clearReview();
    if(e.message==='401')return invite(tr('Pair again on your Mac.','请在 Mac 上重新配对。'));
    if(e.message==='403'){
      el('progress').textContent=tr('Enable software updates for this browser on your Mac.','请在 Mac 上授权此浏览器更新软件。');
    }else if((path==='/software'||path==='/install')&&e.message!=='400'){
      el('progress').textContent=tr('Reconnecting to your Mac…','正在重新连接 Mac…');
      poll=setTimeout(()=>software(),3500);
    }else{
      el('progress').textContent=tr('Request unconfirmed. Check status before retrying.','请求未确认，请先查看状态再重试。');
      action(tr('Refresh status','刷新状态'),()=>software());
    }
  }
}
el('update').onclick=()=>{panel.showModal();software()};
