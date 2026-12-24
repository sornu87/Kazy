const {test}=require('node:test');
const assert=require('node:assert/strict');
const {createSessionClient}=require('../src/api.cjs');
test('single refresh even when parallel access tokens expire',async()=>{
 let count=0;const expired=Object.assign(Error('expired'),{status:401});
 const c=createSessionClient(async(path,opts)=>{
  if(path==='/auth/refresh'){count++;await new Promise(r=>setTimeout(r,10));assert.equal(opts.body.refresh,'r0');return {access:'a1',refresh:'r1'}}
  if(opts.token==='a0')throw expired;
  return opts.token;
 });
 c.set({access:'a0',refresh:'r0'});assert.deepEqual(await Promise.all([c.call('/me'),c.call('/bookings')]),['a1','a1']);assert.equal(count,1);
 c.clear();await assert.rejects(c.call('/me'),/Inicie sessão/);
});
test('forbidden request never triggers token refresh',async()=>{
 let count=0;const c=createSessionClient(async()=>{count++;throw Object.assign(Error('forbidden'),{status:403})});
 c.set({access:'a',refresh:'r'});await assert.rejects(c.call('/me'),/forbidden/);assert.equal(count,1);
});
