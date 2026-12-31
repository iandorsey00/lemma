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
el('update').onclick=async()=>{
  const id=view, button=el('update');
  button.disabled=true;
  try{
    statusMessage(tr('Checking GitHub…','正在检查 GitHub…'));
    const info=await signed('/updates',{});
    if(id!==view)return;
    if(!info.token){
      statusMessage(tr('Web chat is up to date · ','网页聊天已是最新版本 · ')+info.current);
      return;
    }
    const change=info.current+' → '+info.latest;
    if(!confirm(change+'\n'+tr('Verify and install this web update on your Mac? Chat will restart. Save anything you need before reloading.',
      '要在 Mac 上验证并安装此网页更新吗？聊天服务将重启。刷新前请保存重要内容。'))){
      statusMessage(tr('Update cancelled.','已取消更新。'));return;
    }
    statusMessage(tr('Verifying and testing the update…','正在验证和测试更新…'));
    const result=await signed('/install',{confirm:info.latest,token:info.token});
    if(id===view)statusMessage(result.installed+tr(' installed. Reload in 30 seconds.',' 已安装。请在 30 秒后刷新。'));
  }catch{
    if(id===view)statusMessage(tr('Update unconfirmed. Reconnect and check again.','未能确认更新。请重新连接后再次检查。'));
  }finally{button.disabled=false}
};
