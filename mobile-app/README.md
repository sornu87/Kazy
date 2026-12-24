# Kazy Mobile — Expo v0.1
React Native / Expo SDK 54, React 19.1, React Native 0.81.5. App cliente/profissional com 20 rotas baseadas no Figma aprovado, 33 fotografias locais dos mockups, português e MT. Sem servidor de negócio, sem SMS, sem pagamento ou transferências reais, sem geolocalização, sem persistência de dados. Dados e rostos ilustrativos; usar somente informação fictícia.

## Executar (Windows, macOS, Linux)
1. Instalar Node.js >=20.19 (recomendado Node 22), Git e ferramentas de desenvolvimento Expo.
2. No repositório privado, obter a branch `feature/KZY-015-mobile-20-screens`.
3. Em `mobile-app`:
```sh
npm ci
npm test
npm start
```
Para Android/iOS, usar ambiente Expo compatível com SDK 54 (Expo Go compatível ou development build em dispositivo/emulador). A versão do Expo Go na loja pode não suportar SDK 54; confirmar a compatibilidade ou preparar development build. iOS simulator necessita de macOS/Xcode. Para visualização web, `npm run web` ou `npx expo export --platform web` e servir a pasta dist por HTTP. `npx expo export --platform all` valida bundles, não gera APK/IPA instaláveis.

## Demonstração
- Começar → Entrar (usar dados fictícios ou Explorar demonstração); Criar conta → código 123456.
- Categoria → profissional → serviço → duração → calendário → morada → método simulado → pedido recebido → reservas.
- Perfil cliente → Área do profissional (demo) → Trabalhos → Aceitar → Agendados → Iniciar → Concluir. Voltar ao cliente para ver o histórico actualizado.
- Mensagens, disponibilidade e levantamento simulado funcionam localmente. Carteira/ratings/valores históricos são fixtures, não um ledger.
- Apenas transições de reserva autorizadas pelo actor em memória; não é segurança de produção. Reiniciar a app limpa estado.

## Telas
01 boas-vindas; 02 entrar; 03 criar conta; 04 verificação; 05 início; 06 categorias; 07 profissionais; 08 perfil público; 09 serviço; 10 data/hora; 11 morada; 12 pagamento; 13 pedido/estado; 14 reservas; 15 mensagens; 16 perfil cliente; 17 painel; 18 pedidos/trabalhos; 19 carteira; 20 perfil profissional.
Componentes partilhados em src/ui.js, lógica testável em src/domain.cjs, recursos em assets/ e configuração native/web em app.json.
Design responsivo em vez de pixel fixo: scroll/áreas seguras, ícones nativos e estados reais de demonstração; não é pixel-perfect. Perfis profissionais fictícios, sem fotos de pessoas reais identificadas.
## Testes
`npm test`: oito testes de domínio, regras, calendário e catálogo. `npx expo install --check` verifica dependências. Export all valida bundles web, Android, iOS. `tests/visual-smoke.cjs` é um smoke test Playwright das 20 rotas e jornada cliente-profissional; instalar Chromium via `npx playwright install chromium` e servir export web em http://127.0.0.1:8765. CI executa estas etapas.
## Limitações
Autenticação demonstração apenas. Abordagem UX não substitui implementação de FRs em Django, matching/pagamentos, disponibilidade real, regras de privacidade, revisão de assets e testes físicos. Não usar credenciais reais. Não reivindicar conformidade de acessibilidade ou prontidão para produção.

## Modo ligado (Sprint 2)
Defina EXPO_PUBLIC_API_URL antes de iniciar o Expo (exemplo em .env.example). Login, catálogo, profissionais, cotação, reservas, estados, moradas e mensagens utilizam o backend. Não há troca de papel local neste modo: logout e login da outra conta seed. Consulte ../docs/14-sprint-2.md. Sem configuração mantém-se o protótipo visual offline.
Ao alternar entre modo ligado e offline, reinicie Metro com `npx expo start --clear`. Para export, use `npx expo export --clear` e defina ou remova explicitamente a variável: Metro pode reutilizar cache de ambiente de outra compilação.

## Sprint 3 — autenticação e verificação
Modo ligado usa OTP, login de dois passos, refresh token rotativo em memória, recuperação e logout. Profissionais podem enviar três documentos fictícios privados e submeter à revisão. Configure backend de desenvolvimento explicitamente conforme docs/15-sprint-3.md. Modo offline não autentica no servidor.
