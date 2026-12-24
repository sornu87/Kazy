# Implementação mobile — Sprint 0 / início Sprint 1+
Branch feature/KZY-015-mobile-20-screens parte do scaffold backend em revisão. Protótipo React Native / Expo com 20 rotas, assets aprovados, formulários em memória, cliente e profissional, regras locais.
## Rastreabilidade
As 20 rotas correspondem ao Figma e à matriz docs/09-rastreabilidade.md. Reserva confirmada após aceite (pedido recebido inicialmente), conforme FR-09/10; pagamentos apenas mock ou cash simulado. Chat, disponibilidade, gestão perfil e levantamento são simulados, sem rede.
## Critérios de aceitação do incremento
- [x] 20 telas implementadas em React Native.
- [x] 33 imagens do Figma/mocks locais.
- [x] Dependências bloqueadas em package-lock.json; Expo check.
- [x] Testes de domínio e bundles iOS, Android e web exportados.
- [ ] Validação em dispositivos físicos Android/iOS.
- [ ] Integração API de negócio, sessão, autorização, regras transaccionais e persistência.
- [ ] Acesso e lançamento real, aprovação comercial/segurança, testes completos.
## Decisões
SDK 54 seleccionado como baseline compatível Expo/RN para protótipo local; adequação às lojas e upgrade de SDK serão revistos antes de lançamento. App única com navegação por papel fictício, sem acesso real.

## Evidência de validação local — 24/12/2026
- `npm test`: 8/8 testes passaram.
- `npx expo install --check`: dependências compatíveis.
- `npx expo export --platform all`: bundles Android, iOS e Web gerados com sucesso.
- Playwright / Chromium, viewport 390 × 844: todas as 20 rotas alcançadas; registo/OTP fictício, reserva, aceite, início, conclusão e histórico cliente confirmados; sem erros de execução reportados. As 20 capturas foram revistas em conjunto.
- Testes em dispositivos físicos e integração com API ainda não realizados.
