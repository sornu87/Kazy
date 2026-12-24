# Portal administrativo Kazy — Sprint 5

Interface web responsiva em português, HTML/CSS/JavaScript sem dependências externas. O Docker Compose inclui o portal no mesmo Nginx que serve o Expo Web; abra http://localhost:8080/admin/. Não é Django Admin nem requer um servidor Node adicional.

O login usa o mesmo fluxo palavra-passe + OTP do Sprint 3, e credenciais Bearer apenas em memória. O servidor aplica permissões a cada endpoint. Consulte [Sprint 5](../docs/18-sprint-5.md) e [contrato API](../contracts/sprint5-api.md) para provisionamento, funções e limites.

Não há pagamentos reais. A interface de finanças usa exclusivamente os emuladores do Sprint 4. Nunca use dados/identificações de pessoas reais neste ambiente.
