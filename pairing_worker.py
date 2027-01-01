"""Same-origin dedicated worker asset. The 0.7.3 packager supports new Python
modules but has a fixed static file list. Keep this out of native controllers.
"""

SCRIPT = rb"""
'use strict';
// No network or application data storage. A CryptoKey never crosses postMessage.
const algorithm={name:'ECDSA',namedCurve:'P-256'};
const signing={name:'ECDSA',hash:'SHA-256'};
const encode=buffer=>btoa(String.fromCharCode(...new Uint8Array(buffer)));
let identity;
function stage(id,phase){postMessage({id,phase})}
function transaction(id,operation,record){
  stage(id,'open');
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open('lemma-trust',1);
    let blocked=false;
    request.onupgradeneeded=()=>{
      if(blocked)request.transaction.abort();
      else request.result.createObjectStore('keys');
    };
    request.onblocked=()=>{blocked=true;reject()};
    request.onerror=()=>reject();
    request.onsuccess=()=>{
      const db=request.result;
      if(blocked){db.close();return}
      let tx;
      try{
        const read=operation==='read';
        tx=db.transaction('keys',read?'readonly':'readwrite');
        const keys=tx.objectStore('keys');
        let primary,pending;
        tx.onabort=()=>reject();
        tx.oncomplete=()=>resolve(read?[primary.result,pending.result]:null);
        stage(id,operation);
        if(read){
          primary=keys.get('browser');
          pending=keys.get('pending');
        }else{
          if(operation==='write')keys.put(record,'browser');
          else keys.delete('browser');
          keys.delete('pending');
          stage(id,'commit');
        }
      }catch{
        try{tx?.abort()}catch{}
        reject();
      }finally{db.close()}
    };
  });
}
async function prove(id,record){
  if(record===undefined)return null;
  stage(id,'verify');
  const secret=record.privateKey;
  if(secret?.type!=='private'||secret.extractable!==false||secret.algorithm.name!=='ECDSA'||
     secret.algorithm.namedCurve!=='P-256'||!secret.usages.includes('sign'))throw Error();
  // Original releases persisted both CryptoKeys. New records clone only the
  // nonexportable signing key and keep the public point as ordinary bytes.
  const point=record.publicBytes??await crypto.subtle.exportKey('raw',record.publicKey);
  const pub=await crypto.subtle.importKey('raw',point,algorithm,false,['verify']);
  const challenge=crypto.getRandomValues(new Uint8Array(32));
  const signature=await crypto.subtle.sign(signing,secret,challenge);
  if(!await crypto.subtle.verify(signing,pub,signature,challenge))throw Error();
  return {secret,publicID:encode(point)};
}
async function load(id){
  const records=await transaction(id,'read');
  identity=await Promise.all(records.map(record=>prove(id,record)));
  return identity.map(k=>k?.publicID??null);
}
async function run({id,op,index,bytes,expected}){
  if(op==='load')return load(id);
  if(op==='sign'){
    stage(id,'sign');
    const entry=identity[index];
    if(!entry||entry.publicID!==expected)throw Error();
    return encode(await crypto.subtle.sign(signing,entry.secret,bytes));
  }
  if(op!=='create'&&op!=='forget')throw Error();
  // Serialize browser tabs and recheck the snapshot before replacing a slot.
  stage(id,'support');
  if(!navigator.locks?.request)throw Error();
  stage(id,'lock');
  return navigator.locks.request('lemma-trust-write',{ifAvailable:true},async lock=>{
    if(!lock)throw Error();
    const actual=await load(id);
    stage(id,'changed');
    if(JSON.stringify(actual)!==JSON.stringify(expected))throw Error();
    if(op==='forget'){
      await transaction(id,'delete');
      identity=null;
      return null;
    }
    stage(id,'generate');
    const pair=await crypto.subtle.generateKey(algorithm,false,['sign','verify']);
    const publicBytes=await crypto.subtle.exportKey('raw',pair.publicKey);
    await transaction(id,'write',{privateKey:pair.privateKey,publicBytes});
    return encode(publicBytes);
  });
}
self.onmessage=({data})=>{
  const id=data.id;
  run(data).then(value=>postMessage({id,value}),()=>postMessage({id,failed:true}));
};
"""
