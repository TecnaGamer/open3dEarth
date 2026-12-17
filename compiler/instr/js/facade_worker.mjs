// Format 1 uses the same Rust reader as merged objects.
import {classic,reader} from "./classic.mjs";
let ready;
self.onmessage=async({data:msg})=>{
  try{
    if(msg.type==="init"){
      ready=reader(msg);
      await ready();
      self.postMessage({type:"ready"});
      return;
    }
    const [out,transfer]=classic(await ready(),{...msg,facOrigin:msg.origin});
    if(out.geo)throw Error("unexpected geometry");
    self.postMessage({type:"tile",id:msg.id,...out.fac},transfer);
  }catch(e){
    self.postMessage({type:"error",id:msg.id,error:String(e.message??e)});
  }
};
