// Runs only against the disposable seeded Docker stack (or isolated local test fixture).
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const base=process.env.WEB_URL||'http://127.0.0.1:8080';
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1440,height:900},acceptDownloads:true});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const button=name=>page.getByRole('button',{name,exact:true});
 const heading=name=>page.getByRole('heading',{name,exact:true}).first();
 async function login(phone){
  await page.getByLabel('Telefone',{exact:true}).fill(phone);
  await page.getByLabel('Palavra-passe',{exact:true}).fill(process.env.KAZY_DEMO_PASSWORD||'test-password-123');
  await button('Continuar').click();
  await page.locator('#dev-code').waitFor({state:'visible'});
  const code=(await page.locator('#dev-code').textContent()).match(/\d{6}/)[0];
  await page.getByLabel('Código SMS de seis dígitos').fill(code);
  await button('Verificar e entrar').click();await heading('Dashboard').waitFor();
 }
 async function nav(name){await page.getByRole('navigation').getByRole('button',{name,exact:true}).click();await heading(name).waitFor()}
 async function confirm(){await page.locator('#dialog').getByRole('button',{name:'Confirmar',exact:true}).click();await page.locator('#dialog').waitFor({state:'hidden'})}
 try{
  await page.goto(base+'/admin/');
  await login('840000091');await page.getByText('Comissões reconhecidas',{exact:true}).waitFor();
  await nav('Clientes');await page.getByText('Nurdine Demo',{exact:true}).waitFor();
  await nav('Profissionais');await page.getByText('Albertina M.',{exact:true}).waitFor();
  await nav('Reservas');await button('Detalhes').first().click();await heading('Reserva').waitFor();await button('Fechar').click();
  await nav('Pagamentos');await page.getByText('Conciliado',{exact:true}).waitFor();
  await nav('Reclamações');await button('Iniciar análise').first().click();await page.getByLabel('Nota obrigatória').fill('Análise fictícia');await confirm();await button('Resolver').first().click();await page.getByLabel('Nota obrigatória').fill('Resolvida no teste');await confirm();await page.getByRole('table').getByText('Resolvida',{exact:true}).waitFor();
  await nav('Monitorização');await page.getByText('Pedidos HTTP',{exact:true}).waitFor();
  await nav('Levantamentos');await button('Aprovar').first().click();await confirm();await page.getByText('1/2',{exact:true}).waitFor();
  assert.equal(await button('Simular envio').count(),0);
  await button('Sair').click();await login('840000092');
  assert.equal(await page.getByRole('navigation').getByRole('button',{name:'Clientes',exact:true}).count(),0);
  await nav('Levantamentos');await button('Aprovar').first().click();await confirm();await page.getByText('2/2',{exact:true}).waitFor();
  await button('Simular envio').first().click();await confirm();await page.getByRole('table').getByText('Pago',{exact:true}).waitFor();
  await nav('Reconciliação');await button('Executar reconciliação').click();await confirm();await page.getByText('Correspondências',{exact:true}).waitFor();
  await nav('Relatórios');const dl=page.waitForEvent('download');await button('Exportar CSV').click();const file=await dl;assert.equal(file.suggestedFilename(),'kazy-report.csv');
  await button('Sair').click();await heading('Bem-vindo de volta').waitFor();
  assert.deepEqual(errors,[]);console.log('PASS admin OTP, role isolation, client/provider/booking/payment lists, two operators, payout dispatch, reconciliation, CSV and logout.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
