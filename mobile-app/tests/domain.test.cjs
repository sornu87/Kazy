const test=require('node:test'),assert=require('node:assert/strict');
const D=require('../src/domain.cjs');
test('20 approved screens, unique routes',()=>{assert.equal(D.ROUTES.length,20);assert.equal(new Set(D.ROUTES).size,20)});
test('quote computes in minor MZN units',()=>assert.equal(D.quote(450,3).totalMinor,135000));
test('invalid price/hours rejected',()=>{assert.throws(()=>D.quote(-5,3));assert.throws(()=>D.quote(450,1))});
test('client cannot confirm; provider valid flow',()=>{let b={status:'REQUESTED'};assert.throws(()=>D.transition(b,'CONFIRMED','client'));b=D.transition(b,'CONFIRMED','provider');b=D.transition(b,'IN_PROGRESS','provider');b=D.transition(b,'COMPLETED','provider');assert.equal(b.status,'COMPLETED');assert.throws(()=>D.transition(b,'CONFIRMED','provider'));});
test('cancel and decline are terminal',()=>{assert.equal(D.transition({status:'REQUESTED'},'CANCELLED','client').status,'CANCELLED');assert.throws(()=>D.transition({status:'CANCELLED'},'CONFIRMED','provider'));assert.throws(()=>D.transition({status:'CONFIRMED'},'COMPLETED','provider'));});
test('January 2027 calendar includes all days aligned to Friday',()=>{const s=D.slots(2027,0);assert.equal(s.indexOf(1),4);assert.equal(s.at(-1),31)});
test('catalogue search uses provided rows',()=>{const rows=[{id:'clean',name:'Limpeza',service:'Limpeza'}];assert.equal(D.findCategories('limpeza',rows)[0].id,'clean');assert.equal(D.findCategories('zz',rows).length,0);assert.deepEqual(D.findCategories('limpeza'),[])});
