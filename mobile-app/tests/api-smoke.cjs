// Against seeded development stack; never run against production.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const click=async(t)=>page.getByText(t,{exact:true}).first().click();
 const button=async(t)=>page.getByRole('button',{name:t,exact:true}).first().click();
 const visible=async(t)=>page.getByText(t,{exact:true}).first().waitFor({timeout:15000});
 const login=async(number)=>{await page.getByLabel('Telefone +258').fill(number);await page.getByLabel('Palavra-passe').fill(process.env.KAZY_DEMO_PASSWORD||'test-password-123');await button('Entrar');await visible('Verifique o seu número');await click('Usar código de demonstração');await button('Confirmar')};
 try{
  await page.goto(process.env.WEB_URL||'http://127.0.0.1:8765');await button('Começar');await login('840000001');await visible('Olá, Nurdine');
  const street='Rua fictícia '+Date.now();await page.getByRole('tab',{name:'Perfil'}).click();await click('Moradas');await page.getByLabel('Bairro / Zona').fill('Bairro fictício');await page.getByLabel('Rua / Avenida').fill(street);await button('Guardar morada');await visible('Gerir as suas moradas');await page.getByRole('tab',{name:'Início'}).click();
  await click('Ver tudo');await click('Limpeza');await visible('Profissionais de limpeza em Maputo');await button('Ver perfil');await visible('Albertina M.');await button('Reservar agora');await button('Continuar');await button('Continuar');await button('Continuar');await visible('Pagamento');await button('Confirmar reserva');await visible('Pedido recebido');await button('Simular pagamento');await visible('Pagamento confirmado (sandbox)');
  await button('Ver reserva');await visible('Minhas reservas');await page.getByRole('tab',{name:'Perfil'}).click();await button('Terminar sessão');await visible('Entrar na sua conta');
  await login('840000004');await visible('Serviços concluídos');await page.getByRole('tab',{name:'Trabalhos'}).click();await button('Aceitar');await click('Agendados');await button('Iniciar serviço');await button('Concluir serviço');await click('Histórico');await visible('Concluída');await page.getByRole('tab',{name:'Carteira'}).click();await visible('Saldo disponível (sandbox)');await page.getByLabel('Montante em MT').fill('100');await button('Solicitar levantamento');await visible('REQUESTED · 0/2');
  await page.getByRole('tab',{name:'Perfil'}).click();await button('Terminar sessão');await visible('Entrar na sua conta');await page.waitForTimeout((Number(process.env.KAZY_DEV_OTP_COOLDOWN||60)+1)*1000);await page.reload();await button('Começar');await login('840000001');await visible('Olá, Nurdine');await page.getByRole('tab',{name:'Perfil'}).click();await click('Moradas');await page.getByText(street,{exact:false}).first().waitFor({timeout:15000});await button('Voltar');await page.getByRole('tab',{name:'Reservas'}).click();await click('Concluídas');await visible('Concluída');
  await button('Avaliar serviço');await page.getByLabel('Comentário (opcional)').fill('Serviço fictício de teste');await button('Enviar avaliação');await visible('Avaliação registada');await button('Fechar');
  await button('Reclamação');await page.getByLabel('Descreva a reclamação').fill('Reclamação fictícia para teste');await button('Submeter reclamação');await visible('OPEN');await button('Fechar');
  assert.deepEqual(errors,[]);console.log('PASS Expo → API → database: separate client/provider logins, booking, accept, start, complete and persisted history.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
