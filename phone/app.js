'use strict';
const el=id=>document.getElementById(id);
let token='', active=true;
const statusMessage=text=>{el('status').textContent=text};
function closeChat(message){
  active=false; token='';
  el('log').replaceChildren();
  el('question').value=el('code').value='';
  el('chat').hidden=el('end').hidden=el('pairing').hidden=true;
  el('name').textContent='Private chat';
  el('note').textContent='Lemma';
  statusMessage(message);
}
function append(text,type){
  const item=document.createElement('div');
  item.textContent=text;
  item.className=type;
  el('log').append(item);
  item.scrollIntoView({block:'start'});
}
async function post(path,data){
  const headers={'Content-Type':'application/json'};
  if(token) headers.Authorization='Bearer '+token;
  const r=await fetch(path,{method:'POST',headers,body:JSON.stringify(data),
    cache:'no-store',credentials:'omit',redirect:'error'});
  if(!r.ok) throw new Error(String(r.status));
  return await r.json();
}
el('pair').onsubmit=async event=>{
  event.preventDefault();
  const button=event.target.querySelector('button');
  button.disabled=true;
  try{
    const reply=await post('/pair',{code:el('code').value});
    token=reply.token;
    el('name').textContent=reply.name;
    el('pairing').hidden=true;
    el('chat').hidden=el('log').hidden=el('end').hidden=false;
    el('note').textContent='One question at a time · No saved memory or files';
    statusMessage('Paired. Reloading ends access from this tab.');
  }catch{statusMessage('Pairing failed. Check the code or restart the session on your Mac.')}
  finally{button.disabled=false;el('code').value=''}
};
el('chat').onsubmit=async event=>{
  event.preventDefault();
  const q=el('question'), text=q.value.trim(), btn=event.target.querySelector('button');
  if(!text||btn.disabled)return;
  if(text.startsWith('/')||new TextEncoder().encode(text).length>1000){
    statusMessage('Use plain text up to 1,000 UTF-8 bytes. Commands are disabled.');return;
  }
  append(text,'user');q.value='';btn.disabled=true;
  statusMessage('Thinking on your Mac…');
  try{
    const reply=await post('/chat',{action:'chat',text});
    if(active){append(reply.answer,'answer');statusMessage('')}
  }catch(e){
    if(!active)return;
    if(['401','403'].includes(e.message))closeChat('Session expired. Start a new session on your Mac.');
    else{statusMessage('No answer. Check your connection and Ollama, or try a shorter question.');if(!q.value)q.value=text}
  }finally{btn.disabled=false}
};
el('end').onclick=async()=>{
  const result=post('/end',{});
  closeChat('Closing…');
  try{await result;statusMessage('Session closed.')}
  catch{statusMessage('Tab cleared. Press Control-C on your Mac to confirm revocation.')}
};
window.addEventListener('pagehide',()=>closeChat('Start a new session on your Mac.'));
