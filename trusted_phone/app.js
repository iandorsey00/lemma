'use strict';
const tr=(en,zh)=>document.documentElement.lang==='zh-Hans'?zh:en;
const el=id=>document.getElementById(id);
const statusMessage=text=>{
  el('status').textContent=navigator.onLine?text:tr('Offline · Check your connection','离线 · 请检查网络');
};
let view=0, agent, slots, activeSlot=0, enrolling=false;
const utf8=new TextEncoder();
class KeyFailure extends Error {}
// Keep CryptoKey serialization, IndexedDB and signing in a dedicated worker.
// The watchdog can retire that worker only while the page itself can run.
function keyAgent(){
  let worker;
  try{worker=new Worker('/pairing.js')}catch{throw new KeyFailure('worker')}
  const requests=new Map();
  let serial=0, closed=false;
  function close(reason='worker'){
    if(closed)return;
    closed=true;
    worker.terminate();
    for(const task of requests.values()){
      clearTimeout(task.timer);
      task.reject(new KeyFailure(reason==='timeout'?task.stage+'-timeout':reason));
    }
    requests.clear();
  }
  worker.onerror=e=>{e.preventDefault();close()};
  worker.onmessageerror=()=>close();
  worker.onmessage=({data})=>{
    const task=requests.get(data.id);
    if(!task)return;
    // A delayed timer may run after a late result if WebKit paused the page.
    if(performance.now()>=task.deadline)return close('timeout');
    if(data.phase){
      if(['open','read','write','commit','delete','verify','support','lock','changed','generate','sign'].includes(data.phase))
        task.stage=data.phase;
      return;
    }
    clearTimeout(task.timer);
    requests.delete(data.id);
    if(data.failed)task.reject(new KeyFailure(task.stage));
    else task.resolve(data.value);
  };
  function request(op,fields={}){
    return new Promise((resolve,reject)=>{
      if(closed)return reject(new KeyFailure('worker'));
      const id=++serial;
      const timer=setTimeout(()=>close('timeout'),10000);
      requests.set(id,{resolve,reject,timer,deadline:performance.now()+10000,stage:'worker'});
      try{worker.postMessage({op,id,...fields})}catch{close()}
    });
  }
  return {request,close};
}
function keyProblem(error){
  const reason=error.message;
  const message=reason==='support'?
    tr('This browser lacks secure coordination between tabs. Try updated Safari.',
       '此浏览器不支持安全的标签页协调。请尝试更新版 Safari。'):
    reason==='changed'||reason.startsWith('lock')?
    tr('Another tab may have changed this pairing. Close other tabs and check again.',
       '其他标签页可能更改了配对。请关闭其他标签页并重新检查。'):
    reason.startsWith('generate')||reason.startsWith('sign')||reason.startsWith('verify')?
    tr('This browser could not verify its secure key. Check the device on your Mac before pairing again.',
       '浏览器无法验证安全密钥。请先在 Mac 上检查设备，再尝试配对。'):
    tr('Secure browser storage is unavailable or stalled. Try regular Safari with website data enabled. Check the device on your Mac before retrying.',
       '安全存储不可用或无响应。请使用允许网站数据的 Safari 普通窗口。重试前请在 Mac 上检查设备。');
  checkAgain(message+' ['+reason+']');
}
function checkAgain(message){
  invite(message);
  el('pair').hidden=true;
  el('checkTrust').hidden=false;
}
async function post(path,body,extra={},keepalive=false){
  const bounded=['/challenge','/pair','/resume'].includes(path);
  const controller=bounded?new AbortController():null;
  const timer=bounded?setTimeout(()=>controller.abort(),15000):null;
  try{
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json',...extra},
      body,keepalive,cache:'no-store',credentials:'omit',redirect:'error',signal:controller?.signal});
    if(!r.ok)throw new Error(String(r.status));
    return await r.json();
  }finally{clearTimeout(timer)}
}
async function preparePost(path,data){
  const signer=agent,index=activeSlot,expected=slots?.[index];
  if(!signer||!expected)throw new KeyFailure('worker');
  const {nonce}=await post('/challenge','{}');
  const body=JSON.stringify(data);
  const bytes=utf8.encode(['Lemma/1',location.origin,path,nonce,body].join('\n'));
  const sig=await signer.request('sign',{index,expected,bytes});
  const headers={'X-Lemma-Key':expected,'X-Lemma-Nonce':nonce,'X-Lemma-Signature':sig};
  return (keepalive=false)=>post(path,body,headers,keepalive);
}
async function signed(path,data){
  return (await preparePost(path,data))();
}
const cleanupKey='lemma-pending-cleanup';
let cleanupPost=null, liveReply=null;
function rememberCleanup(token){
  // Only an opaque job ID. A fresh browser signature is still required.
  try{sessionStorage.setItem(cleanupKey,token)}catch{}
}
async function discard(token,op='clear'){
  try{
    await signed('/live',{op,token});
    if(sessionStorage.getItem(cleanupKey)===token)sessionStorage.removeItem(cleanupKey);
    return true;
  }catch{return false}
}
function leavePage(){
  // Hand the browser a ready-to-send request. Unload may interrupt signing.
  if(cleanupPost)cleanupPost(true).catch(()=>{});
  reset();
  agent?.close();
  enrolling=false;
}
let memorySerial=0, memoryTimer;
function closeMemory(){
  ++memorySerial;
  clearTimeout(memoryTimer);
  el('memorySearch').oninput=null;
  el('memorySearch').value='';
  el('memoryRows').replaceChildren();
  el('memoryStatus').textContent='';
  if(el('memoryPanel').open)el('memoryPanel').close();
}
el('memoryClose').onclick=closeMemory;
el('memoryPanel').oncancel=closeMemory;
document.addEventListener('visibilitychange',()=>{if(document.hidden)closeMemory()});
el('memoryButton').onclick=()=>{
  el('settings').close();
  el('memoryPanel').showModal();
  loadMemory();
};
const memoryTerms={
  user:tr('User supplied','手动保存'),confirmed:tr('Confirmed','已确认'),inferred:tr('Tentative','未确认'),
  suggested:tr('Suggestion','建议'),manual:tr('Manual','手动'),legacy:tr('Imported','原有记录'),
  saved:tr('Saved chat','已保存的对话'),edited:tr('Edited','已编辑'),reviewed:tr('Reviewed','已审核'),
  preference:tr('Preference','偏好'),identity:tr('Identity','身份'),knowledge:tr('Knowledge','知识'),
  episodic:tr('Event','事件'),inference:tr('Inference','推测')
};
function reviewEntry(card,item,data,op,label,edit,trigger){
  const previous=el('memoryEdit');
  if(previous)previous.remove();
  const form=node('form',undefined,card);
  form.id='memoryEdit';
  form.setAttribute('aria-label',label);
  const input=edit?node('textarea',undefined,node('label',tr('Review exact wording','核对内容'),form)):null;
  const category=op==='approve'?node('select',undefined,node('label',tr('Category','类别'),form)):null;
  if(category){
    for(const kind of ['preference','knowledge','identity','episodic','inference']){
      if(kind!=='inference'||data.inferred)category.add(new Option(memoryTerms[kind],kind));
    }
    category.value=item.category;
    node('p',tr('Save independently of the source conversation. Inferences stay tentative.',
                '独立保存，删除原始对话后仍保留。推测未经确认。'),form);
  }
  if(op==='approve'&&item.conflicts?.length){
    const compare=node('section',undefined,form);
    node('strong',tr('Compare before saving','保存前请对比'),compare);
    for(const row of data.rows.filter(r=>item.conflicts.includes(r.id))){
      node('p','#'+row.id+' · '+row.text,compare);
    }
    node('p',tr('To replace a record, cancel and edit the original, then dismiss this suggestion.',
                '如需替换，请取消操作、编辑原记录，再忽略此建议。'),compare);
    const check=node('input',undefined,node('label',tr('Keep both','同时保留'),compare));
    check.type='checkbox';check.required=true;
  }
  if(op==='forget')node('p',tr('Forget this memory? Source conversations remain.','忘记这条记忆？原始对话仍会保留。'),form);
  if(op==='confirm')node('p',tr('Make this available as a fact to saved-memory readers?','确认为事实并允许有权读取已保存记忆的设备查看？'),form);
  const count=node('small','',form);
  const bar=node('section',undefined,form,'replyBar');
  button(bar,tr('Cancel','取消'),()=>{form.remove();trigger.focus()},'quiet');
  const save=node('button',op==='confirm'?label:tr('Confirm','确认')+' · '+label,bar);
  save.type='submit';
  if(input){
    input.value=item.text;
    input.rows=3;
    input.required=true;
    input.oninput=()=>{
      const bytes=utf8.encode(input.value.trim()).length;
      count.textContent=bytes+'/512 '+tr('UTF-8 bytes · one line','UTF-8 字节 · 仅限单行');
      save.disabled=!bytes||bytes>512||/[\r\n]/.test(input.value);
    };
    input.oninput();
  }
  form.onsubmit=e=>{
    e.preventDefault();
    if(!form.isConnected||save.disabled)return;
    save.disabled=true;
    loadMemory({op,confirm:op,rev:data.rev,grant:data.grant,id:item.id,
      text:input?input.value:item.text,category:category?category.value:item.category});
  };
  (input||bar.firstChild).focus({preventScroll:true});
  form.scrollIntoView({block:form.offsetHeight>el('memoryPanel').clientHeight-90?'start':'nearest'});
}
async function loadMemory(change=null,last=''){
  const id=++memorySerial, rows=el('memoryRows'), status=el('memoryStatus');
  clearTimeout(memoryTimer);
  if(change||!last){
    el('memorySearch').oninput=null;
    rows.replaceChildren();
    status.textContent=tr('Checking…','正在检查…');
  }
  try{
    if(change)await signed('/memory',change);
    if(id!==memorySerial)return;
    const data=await signed('/memory',{op:'list',known:last});
    if(id!==memorySerial)return;
    const current=data.stamp||'';
    memoryTimer=setTimeout(()=>loadMemory(null,current),5000);
    if(data.unchanged)return;
    rows.replaceChildren();
    status.textContent=(change?tr('Updated. ','已更新。 '):'')+(data.writable?
      tr('Approval saves a separate copy. Deleting a memory keeps past messages.','确认后将单独保存。删除记忆不会清除历史对话。'):
      tr('Read only','只读'));
    if(data.usage){
      const {count,used,limit,budget}=data.usage;
      node('p',tr('Visible entries','可见记录')+' '+count+'/'+limit+' · '+used+'/'+budget+
        tr(' UTF-8 bytes. Check remaining capacity on Mac.',' UTF-8 字节。请在 Mac 查看剩余容量。'),rows);
    }
    const search=el('memorySearch');
    const saved=data.rows.sort((a,b)=>(b.state==='pending')-(a.state==='pending')||b.updated-a.updated);
    const results=node('section',undefined,rows);
    function filter(limit=20){
      results.replaceChildren();
      const query=search.value.trim().toLowerCase();
      const matches=saved.filter(row=>!query||row.text.toLowerCase().includes(query)||'#'+row.id===query);
      if(!matches.length)node('p',tr('Nothing to review','暂无记录'),results);
      for(const item of matches.slice(0,limit))entry(item);
      if(matches.length>limit)button(results,tr('Show more','显示更多'),()=>filter(limit+20),'quiet');
    }
    search.oninput=()=>filter();
    filter();
    function entry(item){
      const pending=item.state==='pending', card=node('article',undefined,results);
      node('small',(pending?'':'#'+item.id+' · ')+tr('Category: ','类别：')+memoryTerms[item.category]+
        ' · '+tr('Status: ','状态：')+memoryTerms[item.source]+' · '+memoryTerms[item.origin]+
        ' · '+dateLabel(item.updated),card);
      node('p',item.text,card);
      if(item.conflicts?.length)node('p',tr('Compare with ','对比 ')+item.conflicts.map(k=>'#'+k).join(', '),card);
      if(!data.writable)return;
      const actions=node('section',undefined,card,'replyBar');
      function action(op,label,edit=false){
        const trigger=button(actions,label,()=>reviewEntry(card,item,data,op,label,edit,trigger),'quiet');
      }
      if(pending){
        action('approve',tr('Edit & remember','编辑并记住'),true);
        action('dismiss',tr('Dismiss','忽略'));
      }else{
        if(item.source==='inferred')action('confirm',tr('Confirm as fact','确认为事实'));
        if(!item.docs)action('edit',tr('Edit','编辑'),true);
        action('forget',tr('Forget','忘记'));
      }
    }
  }catch(error){
    if(id!==memorySerial)return;
    rows.replaceChildren();
    el('memorySearch').oninput=null;
    el('memorySearch').value='';
    if(['413','422'].includes(error.message)){
      status.textContent=error.message==='413'?tr('Over 65,536 UTF-8 bytes. Shorten an entry.','超过 65,536 个 UTF-8 字节。请缩短内容。'):
        tr('All 500 entries are used. Edit or forget one first.','已满 500 条。请先编辑或删除一条。');
      button(rows,tr('Refresh','刷新'),()=>loadMemory());
      return;
    }
    status.textContent=tr('Access or records changed. Reopen after checking Memory on Mac.','权限或内容有变化。请在 Mac 上检查记忆后重新打开。');
  }
}
function reset(){
  clearTimeout(reconnectTimer);
  el('settings').close();
  el('device').textContent='';
  for(const id of ['settingsButton','welcome','composer','newChat','navMemory','update'])el(id).hidden=true;
  closeMemory();
  el('memoryButton').hidden=true;
  clearState();grants=[];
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
  el('checkTrust').hidden=true;
  el('pair').hidden=false;
  el('pair').querySelector('button').disabled=false;
  statusMessage(message);
}
function display(reply){
  permissions=fingerprint(reply);
  later();
  el('composer').hidden=el('settingsButton').hidden=el('newChat').hidden=false;
  el('wallOption').hidden=!reply.wallpaper;
  el('navMemory').hidden=!reply.memory;
  el('update').hidden=!reply.updates;
  el('modelSettings').hidden=!!reply.legacyPackage;
  legacyPackage=!!reply.legacyPackage;
  grants=reply.history||[];
  el('memoryButton').hidden=!reply.memory;
  el('name').textContent=reply.name;
  el('device').textContent=reply.device?tr('This browser: ','当前浏览器：')+reply.device+' · '+tr('Expires ','到期 ')+dateLabel(reply.expires):'';
  el('tools').hidden=false;
  if(reply.updates&&sessionStorage.getItem('lemma-result')){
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
  controls();
  showHint();sizeComposer();
  statusMessage(tr('Connected to Mac','已连接 Mac'));
}
async function knownBrowser(id){
  // Older clients may have lost the pairing response before promoting pending.
  // Retain either identity in its original slot. No post-enrollment writes.
  for(const [index,publicID] of slots.entries()){
    if(!publicID||id!==view)continue;
    activeSlot=index;
    try{return await signed('/resume',{device:true})}
    catch(error){if(error.message!=='401')throw error}
  }
}
async function resume(){
  if(enrolling)return;
  reset();
  const id=view;
  agent?.close();
  slots=null;
  try{
    agent=keyAgent();
    const loaded=await agent.request('load');
    if(id!==view)return;
    slots=loaded;
    const result=await knownBrowser(id);
    if(id!==view)return;
    if(!result)return invite(slots.some(Boolean)?
      tr('No active pairing found. Check this browser on your Mac before using a fresh code.',
         '未找到有效配对。请先在 Mac 上检查此浏览器，再使用新的配对码。'):
      tr('Authorization required','需要授权'));
    let pending;
    try{pending=sessionStorage.getItem(cleanupKey)}catch{}
    if(pending&&id===view)await discard(pending);
    if(id===view)display(result);
  }catch(e){
    if(id!==view)return;
    if(e instanceof KeyFailure)return keyProblem(e);
    statusMessage(tr('Reconnecting · Check Tailscale and your Mac','重新连接中 · 请检查 Tailscale 和 Mac'));
    later(5000);
  }
}
el('checkTrust').onclick=resume;
el('pair').onsubmit=async e=>{
  e.preventDefault();
  if(enrolling||el('pairing').hidden||el('pair').hidden||!slots)return;
  const code=el('code').value;
  if(!/^[0-9]{10}$/.test(code))return;
  el('code').value='';
  const button=e.target.querySelector('button');
  enrolling=button.disabled=true;
  const id=view;
  let sent=false;
  try{
    if(slots.some(Boolean)){
      const resolved=await knownBrowser(id);
      if(id!==view)return;
      if(resolved)return display(resolved);
      if(!confirm(tr('This browser has an inactive key. Replace it only after checking the device list on your Mac.',
                     '此浏览器有未启用的密钥。请先检查 Mac 上的设备列表，再确认替换。')))return;
    }
    // Show recovery guidance before entering browser code that may block even the page timer.
    statusMessage(tr('Checking secure key storage… If this freezes, close the tab and check the device list on your Mac before retrying.',
                     '正在检查安全密钥存储… 若页面卡住，请关闭标签页，先查看 Mac 上的设备列表再重试。'));
    const expected=await agent.request('create',{expected:slots});
    if(id!==view)return;
    // A separate worker and connection must read and prove the committed key.
    agent.close();
    agent=keyAgent();
    const loaded=await agent.request('load');
    if(id!==view)return;
    if(!expected||loaded[0]!==expected||loaded[1])throw new KeyFailure('verify');
    slots=loaded;
    activeSlot=0;
    statusMessage(tr('Contacting your Mac…','正在联系 Mac…'));
    const submit=await preparePost('/pair',{code});
    if(id!==view)return;
    sent=true;
    const reply=await submit();
    if(id===view)display(reply);
  }catch(error){
    if(id!==view)return;
    if(error instanceof KeyFailure)return keyProblem(error);
    if(sent&&error.message==='403'){
      checkAgain(tr('Code or device rejected. Check pairing on your Mac before retrying. [rejected]',
                    '配对码或设备被拒绝。请先在 Mac 上检查配对。 [rejected]'));
    }else if(sent){
      checkAgain(tr('Pairing result unknown. Check this browser before requesting another code. [response]',
                    '配对结果未知。请先检查此浏览器，再申请新配对码。 [response]'));
    }else{
      checkAgain(tr('Could not reach your Mac. Check Tailscale and try again. [challenge]',
                    '无法连接 Mac。请检查 Tailscale 后重试。 [challenge]'));
    }
  }finally{
    enrolling=button.disabled=false;
    el('code').value='';
  }
};
// Saved data stays in this page's memory. The Mac owns order, status and permissions.
const uid=()=>crypto.randomUUID();
const main=document.querySelector('main');
const sendButton=el('chat').querySelector('button');
const dateLabel=t=>new Date(t*1000).toLocaleString(document.documentElement.lang,{dateStyle:'medium',timeStyle:'short'});
const allowed=right=>grants.includes(right);
const strings={
  waiting:tr('Waiting for or loading local model…','正在等待或加载本地模型…'),
  unavailable:tr('Model unavailable · Check Ollama or switch modes','模型不可用 · 请检查 Ollama 或切换模式'),
  translation_failed:tr('Translation check failed · Shorten the source or try Quality','翻译检查失败 · 请缩短原文或尝试高质量'),
  incomplete:tr('Translation may omit text · Select Quality and retry','译文可能有遗漏 · 请选择高质量后重试'),
  polarity:tr('Negation may have changed · Select Quality and retry','否定含义可能有误 · 请选择高质量后重试'),
  preservation:tr('Protected text or layout changed · Select Quality and retry','受保护的文字或格式有变化 · 请选择高质量后重试'),
  format_failed:tr('Output language or format check failed · Select Quality and retry','输出语言或格式检查失败 · 请选择高质量后重试'),
  context_limit:tr('Context too large · Shorten the source','上下文过长 · 请缩短原文'),
  busy:tr('Local model busy · Retry shortly','本地模型正忙 · 请稍后重试'),
  generating:tr('Generating…','生成中…'),completed:tr('Completed','已完成'),
  failed:tr('Failed · Check Ollama','失败 · 请检查 Ollama'),stopped:tr('Stopped','已停止'),
  interrupted:tr('Interrupted','已中断')
};
const sources={
  '':tr('No sources','不读取资料'),profile:tr('Profile','个人资料'),documents:tr('Documents','文档'),
  notes:tr('Reference notes','参考笔记'),memories:tr('Confirmed memories','已确认的记忆'),
  inferred:tr('Unconfirmed inferences','未经确认的推测')
};
let lastTemporary=null, pendingSend=null, legacyPackage=false, grants=[], selected=null, timeline=[], page=0, timer, liveKey=null, submitting=false;
let listTimer, listSerial=0, archive=false, target=null, previous=false, syncSerial=0;
function node(tag,text,container,style){
  const item=document.createElement(tag);
  if(text!==undefined)item.textContent=text;
  if(style)item.className=style;
  container.append(item);
  return item;
}
function button(where,label,fn,style){
  const b=node('button',label,where,style);
  b.type='button';
  b.onclick=fn;
  return b;
}
function copyButton(parent,text,label=tr('Copy','复制')){
  button(parent,label,async()=>{
    try{await navigator.clipboard.writeText(text);statusMessage(tr('Copied','已复制'))}
    catch{statusMessage(tr('Select text to copy','请选择文字进行复制'))}
  },'quiet');
}
// Only construct text nodes and allow-listed elements. No generated HTML or media.
function inline(parent,text){
  const pattern=/(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\))/g;
  for(const part of text.split(pattern)){
    const link=part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if(link){
      const a=node('a',link[1],parent);
      a.href=link[2];a.rel='noreferrer noopener';a.target='_blank';
    }else if(part.startsWith('`')&&part.endsWith('`')&&part.length>1)node('code',part.slice(1,-1),parent);
    else if(part.startsWith('**')&&part.endsWith('**')&&part.length>4)node('b',part.slice(2,-2),parent);
    else if(part.startsWith('*')&&part.endsWith('*')&&part.length>2)node('i',part.slice(1,-1),parent);
    else parent.append(document.createTextNode(part));
  }
}
function format(parent,text){
  text.split('```').forEach((part,n)=>{
    if(n%2){
      const code=part.replace(/^[^\n]*\n/,'');
      const pre=node('pre',undefined,parent);
      node('code',code,pre);
      copyButton(parent,code,tr('Copy code','复制代码'));
      return;
    }
    let group;
    for(const line of part.split('\n')){
      if(/^\|.*\|\s*$/.test(line)){
        if(/^[| :\-]+$/.test(line))continue;
        if(group?.tagName!=='TABLE')group=node('table',undefined,node('section',undefined,parent,'tableScroll'));
        const row=node('tr',undefined,group);
        for(const cell of line.trim().slice(1,-1).split('|'))inline(node('td',undefined,row),cell.trim());
        continue;
      }
      const list=line.match(/^\s*([-*]|\d+\.)\s+(.+)/);
      if(list){
        const tag=list[1].endsWith('.')?'OL':'UL';
        if(group?.tagName!==tag)group=node(tag,undefined,parent);
        inline(node('li',undefined,group),list[2]);
        continue;
      }
      group=null;
      const tag=/^#{1,6} /.test(line)?'h3':line.startsWith('> ')?'blockquote':'p';
      if(line)inline(node(tag,undefined,parent),line.replace(/^(#{1,6}|>) /,''));
    }
  });
}
const modelModes={quality:tr('Quality','高质量'),fast:tr('Fast','快速'),automatic:tr('Automatic','自动')};
function defaultModel(){
  try{
    const value=localStorage.getItem('lemma-default-mode');
    if(Object.hasOwn(modelModes,value))return value;
  }catch{}
  return 'quality';
}
let temporaryModel=defaultModel();
el('saveDefault').onclick=()=>{
  try{
    localStorage.setItem('lemma-default-mode',el('preference').value);
    statusMessage(tr('Default saved for this browser','已保存此浏览器的默认模型'));
  }catch{statusMessage(tr('Browser storage unavailable','无法使用浏览器存储'))}
};
el('preference').onchange=async event=>{
  const preference=event.target.value;
  if(!selected){temporaryModel=preference;controls();return}
  const id=view;
  submitting=true;controls();
  try{
    await signed('/history',{op:'select',id:selected.id,rev:selected.rev,preference});
  }catch(e){if(id===view)errorMessage(e)}
  finally{
    if(id===view){submitting=false;await syncChat();controls()}
  }
};
// Preferences contain only display choices, never conversation drafts or source data.
const appearance=['theme','size','accent','wallpaper'];
function paint(){
  for(const id of appearance){
    const control=el(id);
    document.documentElement.dataset[id]=control.type==='checkbox'?String(control.checked):control.value;
  }
}
for(const id of appearance){
  const control=el(id);
  try{
    const saved=localStorage.getItem('lemma-ui-'+id);
    if(control.type==='checkbox')control.checked=saved!=='false';
    else if([...control.options].some(o=>o.value===saved))control.value=saved;
  }catch{}
  control.onchange=()=>{
    paint();
    try{localStorage.setItem('lemma-ui-'+id,document.documentElement.dataset[id])}catch{}
  };
}
paint();
function settings(){
  el('drawer').close();
  el('models').open=false;
  el('settings').showModal();
}
el('settingsButton').onclick=el('navSettings').onclick=settings;
el('closeSettings').onclick=()=>el('settings').close();
el('navMemory').onclick=()=>{el('drawer').close();el('memoryButton').click()};
el('modelSettings').onclick=()=>{
  el('settings').close();
  el('models').open=true;
  el('preference').focus();
};
function newTemporary(){
  if((el('question').value||!selected&&el('log').childElementCount)&&
    !confirm(tr('Clear the temporary messages and draft?','清空临时消息和草稿？')))return;
  el('settings').close();
  temporary();
}
el('newTemp').onclick=newTemporary;
el('newChat').onclick=()=>{
  if(allowed('read')&&allowed('write'))el('historyButton').click();
  else newTemporary();
};
const question=el('question');
let composing=false;
function sizeComposer(){
  if(question.closest('[hidden]'))return;
  const stick=main.scrollHeight-main.scrollTop-main.clientHeight<65;
  question.style.height='auto';
  question.style.height=(question.scrollHeight+2)+'px';
  if(stick)main.scrollTop=main.scrollHeight;
}
question.addEventListener('input',sizeComposer);
question.addEventListener('compositionstart',()=>{composing=true});
question.addEventListener('compositionend',()=>{composing=false});
question.addEventListener('keydown',e=>{
  if(composing||e.isComposing||e.keyCode===229)return;
  if(e.key==='Escape')question.blur();
  if(e.key==='Enter'&&(e.metaKey||e.ctrlKey)&&!e.shiftKey){
    e.preventDefault();
    if(!e.repeat)el('chat').requestSubmit();
  }
});
document.addEventListener('keydown',e=>{
  if(e.defaultPrevented||composing||e.isComposing||e.repeat||e.keyCode===229||
     el('composer').hidden||document.querySelector('dialog[open]'))return;
  if((e.metaKey||e.ctrlKey)&&!e.altKey&&!e.shiftKey){
    if(e.key.toLowerCase()==='k'&&!el('historyButton').hidden){
      e.preventDefault();
      el('historyButton').click();
      el('find').focus();
    }else if(e.key===','){
      e.preventDefault();
      settings();
    }
  }else if(e.altKey&&e.code==='Slash'&&!question.disabled){
    e.preventDefault();
    question.focus();
  }else if(e.key==='Escape'&&!el('stop').hidden){
    e.preventDefault();
    el('stop').click();
  }
});
main.addEventListener('click',e=>{
  if(!e.target.closest('a,button,summary')&&!composing)question.blur();
});
let viewportFrame;
function viewport(){
  cancelAnimationFrame(viewportFrame);
  viewportFrame=requestAnimationFrame(()=>{
    const v=window.visualViewport;
    if(v&&v.scale===1){
      document.body.style.height=v.height+'px';
      document.body.style.top=v.offsetTop+'px';
    }
    sizeComposer();
  });
}
window.visualViewport?.addEventListener('resize',viewport);
window.visualViewport?.addEventListener('scroll',viewport);
window.addEventListener('resize',viewport);
viewport();
function showHint(){
  el('welcome').hidden=el('log').hidden||!!el('log').childElementCount;
  el('hint').textContent=selected?tr('Saved on your Mac. Continue here or on desktop.','保存在 Mac 上，可随时跨设备继续。'):
    tr('Temporary chat · Each question stands alone.','临时聊天 · 每次提问相互独立。');
}
let reconnectTimer, permissions='', checking=false;
function fingerprint(r){
  return JSON.stringify([r.history,r.access,r.memory,r.updates,r.revision]);
}
function later(delay=30000){
  clearTimeout(reconnectTimer);
  if(!document.hidden&&navigator.onLine)reconnectTimer=setTimeout(reconnect,delay);
}
async function reconnect(){
  if(document.hidden||!el('pairing').hidden||!navigator.onLine||checking)return;
  if(el('log').hidden)return resume();
  const id=view;
  checking=true;
  try{
    const rights=await signed('/resume',{permissions:true});
    if(view!==id){later();return}
    if(fingerprint(rights)!==permissions)return resume();
    if(selected)await syncChat();
    else if(!liveKey)statusMessage(tr('Connected to Mac','已连接 Mac'));
    later();
  }catch(e){
    if(view===id){
      if(e instanceof KeyFailure)return keyProblem(e);
      if(['401','403'].includes(e.message))return errorMessage(e);
      statusMessage(tr('Reconnecting to Mac…','正在重新连接 Mac…'));
      later(5000);
    }
  }finally{checking=false}
}
window.addEventListener('offline',()=>{
  closeMemory();
  clearTimeout(timer);
  clearTimeout(reconnectTimer);
  statusMessage(tr('Offline · Check Tailscale and your connection','离线 · 请检查 Tailscale 和网络连接'));
});
window.addEventListener('online',reconnect);

function clearState(){
  composing=false;
  temporaryModel=defaultModel();
  el('models').open=false;
  el('models').hidden=true;
  cleanupPost=null;liveReply=null;
  clearTimeout(timer);clearTimeout(listTimer);
  ++listSerial;++syncSerial;
  if(el('drawer').open)el('drawer').close();
  lastTemporary=null;pendingSend=null;selected=null;timeline=[];submitting=false;liveKey=null;previous=false;target=null;
  el('matches').replaceChildren();
  el('find').value='';
  el('stop').hidden=el('historyButton').hidden=el('titleBar').hidden=true;
  el('titleBar').replaceChildren();
  sendButton.disabled=false;
  el('question').disabled=false;
}
function controls(){
  const active=timeline.at(-1);
  const running=active?.status==='generating'||liveKey!==null;
  el('historyButton').hidden=!allowed('read');
  const choice=selected?.preference||temporaryModel;
  el('models').hidden=legacyPackage;
  el('preference').value=choice;
  el('chosen').textContent=modelModes[choice];
  el('preference').disabled=submitting||running||!!(selected&&!allowed('write'));
  el('stop').hidden=legacyPackage||!running||!!(selected&&!allowed('write'));
  el('source').hidden=!!selected||el('mode').length<2||running;
  el('titleBar').hidden=false;
  el('titleBar').replaceChildren();
  const heading=node('span',selected?tr('Saved on Mac · ','已保存在 Mac · ')+(selected.title||tr('New chat','新对话')):
      tr('Temporary · Not saved','临时对话 · 不保存'),el('titleBar'));
  if(selected){
    heading.title=heading.textContent;
    button(el('titleBar'),tr('New temporary chat','新临时对话'),newTemporary,'quiet');
    el('note').textContent=tr('Personal · Saved on Mac · ','个人 · 保存在 Mac 上 · ')+sources[selected.source];
  }else el('note').textContent=tr('Each question stands alone · Sources reset after sending','每次提问相互独立 · 发送后重置资料');
  if(legacyPackage)el('note').textContent=tr('Legacy package · Update from Mac to enable saved chats','旧安装包 · 请从 Mac 更新以启用已保存的对话');
  el('clear').hidden=!!selected;
  el('question').disabled=!!(selected&&(!allowed('write')||target));
  sendButton.disabled=el('question').disabled||running||submitting;
}
function temporary(){
  if(lastTemporary)discard(lastTemporary);
  ++view;
  clearState();
  el('log').replaceChildren();
  el('question').value='';
  el('mode').value='';
  controls();
  showHint();sizeComposer();
  statusMessage(tr('Connected to Mac','已连接 Mac'));
}
function errorMessage(e){
  if(e instanceof KeyFailure)return keyProblem(e);
  if(e.message==='401')return invite(tr('Pair again on your Mac.','请在 Mac 上重新配对。'));
  if(e.message==='403'){
    closeMemory();
    temporary();
    grants=[];
    controls();
    el('mode').length=1;
    statusMessage(tr('Chat unavailable or access changed. Reload to refresh.','对话不可用或权限已更改。请刷新。'));
    return;
  }
  statusMessage(e.message==='409'?tr('Update required to read this history.','请更新后读取历史记录。'):
    e.message==='429'?tr('Model busy. Try again soon.','模型正忙，请稍后重试。'):
    tr('Request unconfirmed. Check the latest messages before retrying.','请求未确认。请检查最新消息后重试。'));
}
function renderAnswer(container,turn){
  container.replaceChildren();
  if(turn.status==='generating')node('span',turn.answer,container);
  else format(container,turn.answer);
  for(const citation of turn.refs||[]){
    node('small',citation,container,'citation');
    if(!el('memoryButton').hidden&&/^(Memories supplied|提供给模型的记忆) · /.test(citation)){
      for(const id of citation.match(/#\d+/g)||[]){
        button(container,tr('Review memory ','查看记忆 ')+id,()=>{
          el('memorySearch').value=id;
          el('memoryButton').click();
        },'quiet');
      }
    }
  }
  const bar=node('section',undefined,container,'replyBar');
  const state=turn.status==='generating'&&!turn.answer?'waiting':turn.status;
  const actual=modelModes[turn.choice]||turn.model;
  const label=turn.superseded?tr('Earlier answer','先前的回答'):strings[state];
  node('small',actual?label+' · '+actual:label,bar);
  if(turn.answer)copyButton(bar,turn.answer);
}
function renderTimeline(initial=false){
  const log=el('log'), stick=main.scrollHeight-main.scrollTop-main.clientHeight<75;
  const top=main.scrollTop;
  const latest=timeline.at(-1);
  if(!initial&&latest?.status==='generating'&&log.lastElementChild?.id==='turn-'+latest.seq
      &&log.querySelector('article')?.id==='turn-'+timeline[0].seq){
    const reply=log.lastElementChild.querySelector('.reply');
    renderAnswer(reply,latest);
    if(stick)main.scrollTop=main.scrollHeight;
    return;
  }
  log.replaceChildren();
  if(target)button(log,tr('Back to latest','回到最新消息'),()=>openChat(selected),'quiet');
  if(previous)button(log,tr('Earlier messages','更早消息'),()=>syncChat(true),'quiet');
  for(const turn of timeline){
    const article=node('article',undefined,log);
    article.id='turn-'+turn.seq;
    node('small',dateLabel(turn.created),article);
    node('div',turn.question,article,'user');
    renderAnswer(node('div',undefined,article,'reply'),turn);
  }
  if(timeline.length&&timeline.at(-1).status!=='generating'&&allowed('write')&&!target)
    button(log,tr('Retry / regenerate','重试 / 重新生成'),()=>submitSaved(true),'quiet');
  controls();
  showHint();sizeComposer();
  if(initial&&target)el('turn-'+target)?.scrollIntoView({block:'start'});
  else main.scrollTop=initial||stick?main.scrollHeight:top;
}
function schedule(delay=3400){
  clearTimeout(timer);
  if(selected&&!document.hidden&&navigator.onLine)timer=setTimeout(()=>syncChat(),delay);
}
async function syncChat(older=false,initial=false){
  if(!selected)return;
  const serial=++syncSerial;
  clearTimeout(timer);
  const args={op:'read',id:selected.id};
  if(older)args.before=timeline[0].seq;
  else if(target)args.before=target+1;
  else if(timeline.length&&!initial)args.after=timeline.at(-1).seq;
  if(!older&&!initial&&timeline.length)args.known=selected.rev;
  try{
    const result=await signed('/history',args);
    if(serial!==syncSerial)return;
    if(result.turns){
      if(older){
        const anchor=el('turn-'+timeline[0].seq), oldY=anchor.getBoundingClientRect().top;
        timeline=[...result.turns,...timeline];previous=result.more;
        renderTimeline();
        main.scrollTop+=el(anchor.id).getBoundingClientRect().top-oldY;
      }else{
        if(initial||target||result.more||!timeline.length){
          timeline=result.turns;previous=result.more;
        }else if(result.turns.length){
          timeline=timeline.filter(t=>t.seq<result.turns[0].seq).concat(result.turns);
        }
        if(pendingSend&&timeline.some(turn=>turn.id===pendingSend.token)){
          if(el('question').value.trim()===pendingSend.text)el('question').value='';
          pendingSend=null;
        }
        selected=result;
        renderTimeline(initial);
      }
    }
    const running=timeline.at(-1)?.status==='generating';
    statusMessage(running?(timeline.at(-1).answer?strings.generating:strings.waiting):tr('Connected to Mac','已连接 Mac'));
    schedule(running?650:3400);
  }catch(e){
    if(serial!==syncSerial)return;
    if(['401','403','409'].includes(e.message))return errorMessage(e);
    statusMessage(tr('Reconnecting to Mac…','正在重新连接 Mac…'));
    schedule();
  }
}
async function openChat(item){
  temporary();
  selected=item;
  target=item.match||null;
  controls();
  await syncChat(false,true);
}
async function submitSaved(retry){
  if(submitting||!selected||target||!allowed('write'))return;
  const id=view, text=el('question').value.trim();
  submitting=true;controls();
  const data={op:retry?'retry':'send',id:selected.id,rev:selected.rev,token:uid()};
  if(!retry){
    data.text=text;
    pendingSend=data;
  }
  let failure;
  try{
    await signed('/history',data);
    if(view===id&&!retry&&el('question').value.trim()===text)el('question').value='';
  }catch(e){
    if(view===id){
      failure=e;
      errorMessage(e);
    }
  }finally{
    if(view===id){
      submitting=false;controls();await syncChat();
      if(view===id&&failure?.message==='429')errorMessage(failure);
    }
  }
}
async function manage(item,op){
  const id=view;
  const data={op,id:item.id,rev:item.rev};
  if(op==='rename'){
    data.title=item.newTitle;
    if(!data.title)return;
  }
  if(op==='delete'||op==='clear'){
    if(!confirm(op==='clear'?tr('Delete ALL saved Personal chats including archived chats? Memories stay.','删除全部个人对话（包括归档）？记忆将保留。'):
      tr('Delete this chat on all devices? Memories stay.','在所有设备上删除此对话？记忆将保留。')+'\n'+item.title))return;
    data.confirm=op==='clear'?'personal':item.id;
  }
  if(op==='create'){
    data.token=uid();
    data.source=el('newSource').value;
    data.preference=defaultModel();
  }
  try{
    const result=await signed('/history',data);
    if(id!==view)return;
    if(op==='create')return openChat(result);
    if(op==='export'){
      const url=URL.createObjectURL(new Blob([result.text],{type:'text/plain;charset=utf-8'}));
      const link=document.createElement('a');
      link.download='Conversation.txt';link.href=url;link.click();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
    }
    if(op==='clear'||(op==='delete'&&selected?.id===item.id))return temporary();
    await listChats();
  }catch(e){
    if(view===id){
      el('drawer').close();
      errorMessage(e);
    }
  }
}
async function listChats(){
  const serial=++listSerial;
  clearTimeout(listTimer);
  try{
    const reply=await signed('/history',{op:'list',query:el('find').value,archived:archive,offset:page*32});
    if(serial!==listSerial||!el('drawer').open)return;
    const list=el('matches');
    list.replaceChildren();
    if(!reply.items.length)node('p',tr('No conversations','暂无对话'),list);
    let prior;
    for(const item of reply.items){
      const day=new Date(item.updated*1000).toDateString();
      const group=item.pinned?tr('Pinned','置顶'):day===new Date().toDateString()?tr('Today','今天'):tr('Earlier','更早');
      if(group!==prior)node('h3',group,list);
      prior=group;
      const card=node('article',undefined,list);
      const open=button(card,(item.pinned?'★ ':'')+(item.title||tr('New chat','新对话')),()=>openChat(item),'openChat');
      if(item.preview)node('small',item.preview,open);
      node('small',dateLabel(item.updated)+' · '+sources[item.source],open);
      const menu=node('details',undefined,card);
      node('summary',tr('Manage','管理'),menu);
      const action=(label,op)=>button(menu,label,()=>manage(item,op),'quiet');
      if(allowed('organize')){
        const rename=tr('Rename','重命名');
        button(menu,rename,()=>{
          if(menu.querySelector('form'))return;
          const form=node('form',undefined,menu);
          const input=node('input',undefined,form);
          input.setAttribute('aria-label',tr('Conversation title','对话标题'));
          input.autocomplete='off';input.value=item.title;input.maxLength=80;
          node('button',rename,form).type='submit';
          button(form,tr('Cancel','取消'),()=>form.remove(),'quiet');
          form.onsubmit=e=>{
            e.preventDefault();
            if(input.value.trim())manage({...item,newTitle:input.value.trim()},'rename');
          };
          input.focus();
        },'quiet');
        action(item.pinned?tr('Unpin','取消置顶'):tr('Pin','置顶'),'pin');
        action(item.archived?tr('Unarchive','取消归档'):tr('Archive','归档'),'archive');
      }
      if(allowed('export'))action(tr('Export','导出'),'export');
      if(allowed('delete'))action(tr('Delete','删除'),'delete');
      menu.hidden=menu.children.length===1;
    }
    if(page)button(list,tr('Back','上一页'),()=>{page--;listChats()},'quiet');
    if(reply.more)button(list,tr('More','下一页'),()=>{page++;listChats()},'quiet');
    listTimer=setTimeout(()=>{if(!list.querySelector('details[open]'))listChats();else scheduleList()},5500);
  }catch(e){
    if(serial===listSerial){el('drawer').close();errorMessage(e)}
  }
}
function scheduleList(){
  clearTimeout(listTimer);
  listTimer=setTimeout(()=>el('matches').querySelector('details[open]')?scheduleList():listChats(),5500);
}
el('historyButton').onclick=()=>{
  page=0;archive=false;
  el('archived').checked=false;
  el('createRow').hidden=!allowed('write');
  el('deleteAll').hidden=!allowed('delete');
  el('newSource').replaceChildren();
  for(const option of el('mode').options)el('newSource').add(new Option(sources[option.value],option.value));
  el('drawer').showModal();listChats();
};
el('drawer').onclose=()=>{clearTimeout(listTimer);++listSerial;el('matches').replaceChildren();el('find').value=''};
el('closeDrawer').onclick=()=>el('drawer').close();
el('newSaved').onclick=()=>manage({},'create');
el('deleteAll').onclick=()=>manage({},'clear');
el('archived').onchange=e=>{archive=e.target.checked;page=0;listChats()};
el('find').oninput=()=>{el('matches').replaceChildren();page=0;clearTimeout(listTimer);++listSerial;listTimer=setTimeout(listChats,250)};
el('stop').onclick=async()=>{
  try{
    if(liveKey){
      const token=liveKey,id=++view;
      liveKey=lastTemporary=cleanupPost=null;
      liveReply?.replaceChildren();
      if(liveReply)liveReply.textContent=strings.stopped;
      liveReply=null;
      controls();
      statusMessage(strings.stopped);
      if(!await discard(token,'stop')&&id===view){
        statusMessage(tr('Stopped here. Mac cleanup unconfirmed.','本页已停止，尚未确认 Mac 清理状态。'));
      }
    }
    else if(selected&&timeline.length){
      await signed('/history',{op:'stop',id:selected.id,turn:timeline.at(-1).id});
      await syncChat();
    }
  }catch(e){errorMessage(e)}
};
async function temporaryQuestion(text,source){
  const id=view, key=uid();
  if(el('log').children.length>=40){
    el('log').firstElementChild.remove();
    el('log').firstElementChild.remove();
  }
  cleanupPost=null;
  if(!legacyPackage){
    lastTemporary=key;
    rememberCleanup(key);
    preparePost('/live',{op:'clear',token:key}).then(send=>{
      if(id===view&&lastTemporary===key)cleanupPost=send;
    }).catch(()=>{});
  }
  liveKey=key;controls();
  const log=el('log');
  node('div',text,log,'user');
  const reply=node('div',undefined,log,'reply');
  liveReply=reply;
  el('question').value='';
  showHint();sizeComposer();
  el('mode').value='';
  statusMessage(strings.waiting);
  let failures=0, data={op:'start',token:key,text,source,preference:temporaryModel};
  try{
    for(;;){
      let result;
      if(legacyPackage){
        result=source?await signed('/context',{mode:source,text}):await signed('/chat',{action:'chat',text});
        result.status='completed';result.refs=result.sources;
      }else{
        try{
          result=await signed('/live',data);
          failures=0;
        }catch(e){
          // Recover a lost acknowledgment by polling the same RAM job only.
          if(id!==view||!(e instanceof TypeError)||++failures>4)throw e;
          statusMessage(tr('Reconnecting to Mac…','正在重新连接 Mac…'));
          data={op:'poll',token:key};
          await new Promise(resolve=>setTimeout(resolve,1200));
          if(id!==view)return;
          continue;
        }
      }
      if(id!==view)return;
      const stick=data.op==='start'||main.scrollHeight-main.scrollTop-main.clientHeight<75;
      renderAnswer(reply,result);
      if(result.answer)statusMessage(strings.generating);
      if(stick)main.scrollTop=main.scrollHeight;
      if(result.status!=='generating'){
        statusMessage(strings[result.status]);
        if(result.choice==='fast'&&['translation_failed','incomplete','polarity','preservation','format_failed'].includes(result.status)){
          button(reply,tr('Retry with Quality','使用高质量重试'),()=>{
            if(id===view&&!liveKey){
              temporaryModel='quality';
              temporaryQuestion(text,source);
            }
          },'quiet');
        }
        button(reply,tr('Retry / regenerate','重试 / 重新生成'),()=>{
          if(!liveKey)temporaryQuestion(text,source)
        },'quiet');
        break;
      }
      data={op:'poll',token:key};
      await new Promise(resolve=>setTimeout(resolve,600));
      if(id!==view)return;
    }
  }catch(e){if(id===view)errorMessage(e)}
  finally{if(id===view){liveKey=liveReply=null;controls()}}
}
el('chat').onsubmit=event=>{
  event.preventDefault();
  const text=el('question').value.trim();
  if(composing||event.isComposing||!navigator.onLine||!text||sendButton.disabled)return;
  if(text.startsWith('/')||utf8.encode(text).length>1000){
    statusMessage(tr('Use plain text up to 1,000 UTF-8 bytes.','请使用最多 1000 个 UTF-8 字节的纯文本。'));return;
  }
  el('models').open=false;
  if(selected)submitSaved(false);
  else temporaryQuestion(text,el('mode').value);
};
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){clearTimeout(timer);clearTimeout(reconnectTimer);el('drawer').close()}
  else reconnect();
});
el('end').onclick=async()=>{
  if(!confirm(tr('Revoke this browser? You’ll need another code from the Mac.','要取消此浏览器的配对吗？再次连接时需要在 Mac 上获取新的配对码。')))return;
  reset();
  try{
    await signed('/end',{});
    try{sessionStorage.removeItem(cleanupKey)}catch{}
    await agent.request('forget',{expected:slots});
    slots=[null,null];
    invite(tr('This browser was revoked.','已取消此浏览器的配对。'));
  }catch(e){
    if(e instanceof KeyFailure)return keyProblem(e);
    checkAgain(tr('Could not confirm revocation. Check Remote access on your Mac.',
                  '无法确认是否已取消配对。请在 Mac 上检查远程访问。'));
  }
};
window.addEventListener('pagehide',leavePage);
window.addEventListener('pageshow',resume);

el('clear').onclick=()=>{
  el('settings').close();
  if(!confirm(tr('Delete the messages and draft in this tab? Pairing stays active.',
                 '删除本页的对话和草稿？配对将保留。')))return;
  temporary();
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
    if(info.busy){statusMessage(tr('Update in progress','正在更新'));sessionStorage.setItem('lemma-updating','1')}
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
el('update').onclick=()=>{el('settings').close();panel.showModal();software()};
