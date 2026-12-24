const ROUTES = ['welcome','login','register','verify','home','categories','professionals','professional','service','schedule','address','payment','confirmation','bookings','messages','profile','dashboard','jobs','wallet','providerProfile'];
const CATEGORIES = [
  {id:'clean',name:'Limpeza',image:'catClean',service:'Limpeza doméstica',rate:450},
  {id:'laundry',name:'Lavandaria',image:'catLaundry',service:'Lavagem e engomadoria',rate:300},
  {id:'garden',name:'Jardinagem',image:'catGarden',service:'Manutenção de jardim',rate:400},
  {id:'plumb',name:'Canalização',image:'catPlumb',service:'Reparação de canalização',rate:650},
  {id:'electric',name:'Electricidade',image:'catElectric',service:'Reparação eléctrica',rate:650},
  {id:'paint',name:'Pintura',image:'catPaint',service:'Pintura doméstica',rate:500},
];
const PROFESSIONALS = [
  {id:'amelia',name:'Amélia M.',image:'proAmelia',thumb:'proDulce',rating:'4.9',reviews:214,experience:5,description:'Limpeza geral, pós-obra e organização da casa.',zone:'Maputo'},
  {id:'mateus',name:'Mateus C.',image:'proMateus',thumb:'proMateus',rating:'4.8',reviews:87,experience:4,description:'Limpeza residencial e de escritórios.',zone:'Maputo'},
  {id:'albertina',name:'Albertina M.',image:'proAlbertina',thumb:'proAlbertina',rating:'4.8',reviews:63,experience:3,description:'Limpeza profunda, vidros e áreas externas.',zone:'Maputo'},
];
const TRANSITIONS = {REQUESTED:['CONFIRMED','DECLINED','CANCELLED'],CONFIRMED:['IN_PROGRESS','CANCELLED'],IN_PROGRESS:['COMPLETED'],COMPLETED:[],DECLINED:[],CANCELLED:[]};
function transition(booking,next,actor) {
  if (!booking || !TRANSITIONS[booking.status]?.includes(next)) throw Error('Transição inválida.');
  if (next==='CANCELLED' && actor!=='client') throw Error('Apenas o cliente pode cancelar nesta demonstração.');
  if (next!=='CANCELLED' && actor!=='provider') throw Error('Apenas o profissional pode efectuar esta acção.');
  return {...booking,status:next};
}
function quote(rateMt,hours) {
  if (!Number.isInteger(rateMt) || rateMt<0 || ![2,3,4,5].includes(hours)) throw Error('Cotação inválida.');
  return {currency:'MZN',totalMinor:rateMt*100*hours,hours,rateMinor:rateMt*100};
}
function money(minor) { return (minor/100).toLocaleString('pt-PT',{maximumFractionDigits:2})+' MT'; }
function createBooking(input,id='KZY-DEMO-001') {
  if (!input.service || !input.date || !input.time || !input.address?.trim() || !['mock','cash'].includes(input.method)) throw Error('Preencha todos os dados da reserva.');
  const q=quote(input.rate,input.hours);
  return {...input,id,quote:q,status:'REQUESTED',paymentStatus:input.method==='mock'?'SIMULATED':'PENDING_CASH'};
}
function slots(year,month) {
 const first=new Date(year,month,1), offset=(first.getDay()+6)%7, count=new Date(year,month+1,0).getDate();
 return [...Array(offset).fill(null),...Array.from({length:count},(_,i)=>i+1)];
}
function findCategories(query) {
 const q=query.trim().toLocaleLowerCase('pt');
 return CATEGORIES.filter(c=>(c.name+' '+c.service).toLocaleLowerCase('pt').includes(q));
}
const STATUS={REQUESTED:'Pedido recebido',CONFIRMED:'Confirmada',IN_PROGRESS:'Em curso',COMPLETED:'Concluída',DECLINED:'Recusada',CANCELLED:'Cancelada'};
module.exports={ROUTES,CATEGORIES,PROFESSIONALS,TRANSITIONS,transition,quote,money,createBooking,slots,findCategories,STATUS};
