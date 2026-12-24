// Run against an exported app served by HTTP; WEB_URL defaults to local server.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const screenshots=process.env.SCREENSHOTS;
 if(screenshots)fs.mkdirSync(screenshots,{recursive:true});
 const take=async(n,t)=>{await page.getByText(t,{exact:true}).first().waitFor({state:'visible',timeout:15000});if(screenshots)await page.screenshot({path:path.join(screenshots,n+'.png')});console.log('PASS screen',n,t);};
 const click=async(t)=>page.getByText(t,{exact:true}).first().click();
 const clickButton=async(t)=>page.getByRole('button',{name:t,exact:true}).first().click();
 try{
 await page.goto(process.env.WEB_URL||'http://127.0.0.1:8765');await take('01','A sua casa, em boas mãos');
 await clickButton('Começar');await take('02','Entrar na sua conta');
 await clickButton('Criar conta');await take('03','Criar conta');
 await page.getByLabel('Telefone +258').fill('840000000');await page.getByLabel('Palavra-passe').fill('demo-only');await clickButton('Criar conta');
 await take('04','Verifique o seu número');await click('Usar código de demonstração');await clickButton('Confirmar');
 await take('05','Olá, Nurdine'); await click('Ver tudo');await take('06','Categorias');await click('Limpeza');
 await take('07','Profissionais de limpeza em Maputo');await clickButton('Ver perfil');await take('08','Amélia M.');
 await clickButton('Reservar agora');await take('09','Limpeza doméstica');await clickButton('Continuar');await take('10','Data e hora');await clickButton('Continuar');
 await take('11','Morada');await clickButton('Continuar');await take('12','Pagamento');await clickButton('Confirmar reserva');await take('13','Pedido recebido');
 await clickButton('Ver reserva');await take('14','Minhas reservas');await page.getByRole('tab',{name:'Mensagens'}).click();await take('15','Mensagens');
 await page.getByRole('tab',{name:'Perfil'}).click();await take('16','A minha conta');await clickButton('Área do profissional (demo)');await take('17','Ganhos totais');
 await page.getByRole('tab',{name:'Trabalhos'}).click();await take('18','Pedidos de trabalho');
 await clickButton('Aceitar');await click('Agendados');await clickButton('Iniciar serviço');await clickButton('Concluir serviço');await click('Histórico');await page.getByText('Concluída',{exact:true}).first().waitFor();
 await page.getByRole('tab',{name:'Carteira'}).click();await take('19','Carteira');
 await page.getByRole('tab',{name:'Perfil'}).click();await take('20','Perfil profissional');
 await clickButton('Área do cliente (demo)');await page.getByRole('tab',{name:'Reservas'}).click();await click('Concluídas');await page.getByText('Concluída',{exact:true}).first().waitFor();
 assert.deepEqual(errors,[]);console.log('PASS complete: 20 screens, booking → accept → start → complete → customer history; no runtime errors.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
