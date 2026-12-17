// Native L-B payloads, already placed in Python truth order. No record
// metadata crosses the pipe. Refuse truncation, duplicate names and tails.
export function results(buffer,count){
  let p=0;
  function word(){p+=4;return buffer.readUInt32LE(p-4);}
  function take(n){p+=n;if(p>buffer.length)throw Error("truncated L-B");return buffer.subarray(p-n,p);}
  function array(n,T=Float64Array){return new T(Uint8Array.from(take(n*T.BYTES_PER_ELEMENT)).buffer);}
  const out=Array.from({length:count},()=>{
    const mats=new Map(),size=word();
    for(let i=0;i<size;i++){
      const name=take(word()).toString("utf8"),nv=word();
      if(mats.has(name))throw Error("duplicate material");
      mats.set(name,{nv,P:array(nv*3),N:array(nv*3),UV:array(nv*2),T:array(word(),Uint32Array)});
    }
    return {mats,rejected:word()};
  });
  if(p!==buffer.length)throw Error("trailing L-B");
  return out;
}
