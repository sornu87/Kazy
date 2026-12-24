const BASE=(process.env.EXPO_PUBLIC_API_URL||'').replace(/\/$/,'');
const CONNECTED=Boolean(BASE);
async function request(path,{token,method='GET',body,key}={}){
  if(!CONNECTED)throw Error('API não configurada.');
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),12000);
  try{
    const response=await fetch(BASE+path,{method,signal:controller.signal,headers:{
      Accept:'application/json',...(body!==undefined?{'Content-Type':'application/json'}:{}),
      ...(token?{Authorization:'Token '+token}:{}),...(key?{'Idempotency-Key':key}:{})
    },...(body!==undefined?{body:JSON.stringify(body)}:{})});
    const result=response.status===204?null:await response.json();
    if(!response.ok)throw Error(result?.detail||Object.entries(result||{}).map(([k,v])=>k+': '+v).join('; ')||'Erro '+response.status);
    return result;
  }catch(e){if(e.name==='AbortError')throw Error('Ligação excedeu o tempo limite. Tente novamente.');throw e;}
  finally{clearTimeout(timeout)}
}
module.exports={CONNECTED,request};
