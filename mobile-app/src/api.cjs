const BASE=(process.env.EXPO_PUBLIC_API_URL||'').replace(/\/$/,'');
const CONNECTED=Boolean(BASE);
async function request(path,{token,method='GET',body,key,form}={}){
  if(!CONNECTED)throw Error('API não configurada.');
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),18000);
  try{
    const response=await fetch(BASE+path,{method,signal:controller.signal,headers:{
      Accept:'application/json',...(body!==undefined?{'Content-Type':'application/json'}:{}),
      ...(token?{Authorization:'Bearer '+token}:{}),...(key?{'Idempotency-Key':key}:{})
    },...(form?{body:form}:body!==undefined?{body:JSON.stringify(body)}:{})});
    const result=response.status===204?null:await response.json();
    if(!response.ok){const e=Error(result?.detail||Object.entries(result||{}).map(([k,v])=>k+': '+v).join('; ')||'Erro '+response.status);e.status=response.status;throw e}
    return result;
  }catch(e){if(e.name==='AbortError')throw Error('Ligação excedeu o tempo limite. Tente novamente.');throw e;}
  finally{clearTimeout(timeout)}
}
// Access and rotating refresh credentials stay only in memory. Single-flight refresh prevents accidental replay.
function createSessionClient(send=request){
 let session=null,flight=null,generation=0;
 return {
   set(credentials){generation++;session=credentials?{access:credentials.access,refresh:credentials.refresh}:null;flight=null},
   clear(){generation++;session=null;flight=null},
   async call(path,opts={}){
     const before=session,epoch=generation;if(!before)throw Error('Inicie sessão.');
     try{return await send(path,{...opts,token:before.access})}
     catch(e){
       if(e.status!==401||!session||epoch!==generation)throw e;
       if(session===before){
         if(!flight){
           flight=send('/auth/refresh',{method:'POST',body:{refresh:before.refresh}}).then(next=>{if(session===before&&epoch===generation)session={access:next.access,refresh:next.refresh};return session}).catch(err=>{if(session===before)session=null;throw err}).finally(()=>{flight=null});
         }
         await flight;
       }
       if(!session||epoch!==generation)throw Error('Sessão expirada. Inicie sessão novamente.');
       return send(path,{...opts,token:session.access});
     }
   }
 }
}
module.exports={CONNECTED,request,createSessionClient};
