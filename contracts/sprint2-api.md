# Kazy API de desenvolvimento — contrato implementado
Base /api/v1. JSON; Authorization: Token <token>. 401 sem sessão, 403 papel não autorizado, 404 recurso indisponível ou fora de escopo, 409 conflito, 400 validação. 201 criação; 204 logout. Não enviar credenciais reais.
| Método | Caminho | Entrada / saída principal |
|---|---|---|
| GET | /health | status, service |
| POST | /auth/login | phone, password → token, user |
| POST | /auth/register | phone, name, password, consent, code → token,user; DEV_SIGNUP apenas cliente |
| POST | /auth/logout | revoga token |
| GET | /me | id, name, role, phone, verified, provider_id |
| GET/POST | /addresses | lista própria / label,text → id,label,text |
| GET | /categories | id,name,image,service,serviceId,rate,services |
| GET | /services?category=clean | id,category,name,rate,rate_minor |
| GET | /providers?category=clean | id,name,description,zone,image,thumb,rating,reviews,experience,available |
| GET | /providers/{id} | perfil aprovado |
| GET/PATCH | /me/availability | available boolean; profissional |
| POST | /quotes | service (id), provider (id),hours → id,currency,rateMinor,totalMinor,hours,expires_at |
| GET/POST | /bookings | lista própria / quote_id,address_id,date YYYY-MM-DD,time HH:MM,notes,method mock/cash; header Idempotency-Key obrigatório |
| GET | /bookings/{uuid} | estado, serviço, horário, cotação, participantes autorizados |
| POST | /bookings/{uuid}/accept | profissional atribuído, REQUESTED → CONFIRMED |
| POST | /bookings/{uuid}/decline | profissional atribuído, REQUESTED → DECLINED |
| POST | /bookings/{uuid}/start | profissional atribuído, CONFIRMED → IN_PROGRESS |
| POST | /bookings/{uuid}/complete | profissional atribuído, IN_PROGRESS → COMPLETED |
| POST | /bookings/{uuid}/cancel | cliente dono, REQUESTED/CONFIRMED → CANCELLED |
| GET/POST | /bookings/{uuid}/messages | lista / body; participantes depois de confirmar |
Preço calculado exclusivamente no servidor; MZN unidades menores. Pagamento apenas status SIMULATED ou PENDING_CASH, sem dinheiro real. Datas interpretadas Africa/Maputo. Repetição com a mesma chave e os mesmos dados retorna a reserva existente; dados diferentes causam 409. Não há mudanças de estado via PUT/PATCH arbitrário.
