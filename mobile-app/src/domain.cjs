const ROUTES = ['welcome','login','register','verify','home','categories','professionals','professional','service','schedule','address','payment','confirmation','bookings','messages','profile','dashboard','jobs','wallet','providerProfile'];
const CATEGORIES = [];
const PROFESSIONALS = [];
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
function slots(year,month) {
 const first=new Date(year,month,1), offset=(first.getDay()+6)%7, count=new Date(year,month+1,0).getDate();
 return [...Array(offset).fill(null),...Array.from({length:count},(_,i)=>i+1)];
}
function findCategories(query, categories=CATEGORIES) {
 const q=query.trim().toLocaleLowerCase('pt');
 return categories.filter(c=>(c.name+' '+c.service).toLocaleLowerCase('pt').includes(q));
}
const STATUS={REQUESTED:'Pedido recebido',CONFIRMED:'Confirmada',IN_PROGRESS:'Em curso',COMPLETED:'Concluída',DECLINED:'Recusada',CANCELLED:'Cancelada'};
module.exports={ROUTES,CATEGORIES,PROFESSIONALS,TRANSITIONS,transition,quote,money,slots,findCategories,STATUS};
