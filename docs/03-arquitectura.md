# Arquitectura da solução — proposta
## C4: contexto e contentores
```mermaid
flowchart LR
  C[Cliente] --> M[App React Native / Expo]
  P[Profissional] --> M
  O[Operações e finanças] --> A[Portal React]
  M --> API[Django REST Framework]
  A --> API
  API --> DB[(PostgreSQL)]
  API --> Q[Outbox / worker]
  API --> S[Armazenamento privado de documentos]
  Q --> PSP[Adaptadores M-Pesa / e-Mola]
  Q --> SMS[SMS / Push]
  Q --> R[Reconciliação e alertas]
```
## Decisões (ADRs)
- ADR-001: monorepo, por simplicidade de revisão e contratos partilhados. Separar deployments; não microserviços no MVP.
- ADR-002: Django/DRF modular monolith; domínios identity, catalogue, providers, availability, bookings, billing, messaging, reviews, support, audit. Cada domínio expõe serviços; regras transaccionais no backend.
- ADR-003: PostgreSQL fonte de verdade; usar constraints, transacções e locks; Redis/worker opcional para tarefas, nunca saldo/ciclo como fonte exclusiva.
- ADR-004: Expo/React Native app única com navegação condicionada por papel; portal React isolado. Segredos apenas no servidor; token em armazenamento seguro do dispositivo.
- ADR-005: adaptador PSP abstrato com mock em dev; não escolher endpoints/credenciais antes do onboarding comercial. Webhook e reconciliação independentes.
- ADR-006: ambientes dev/staging/prod separados; cloud AWS ou Azure pendente. IaC, rede privada da BD, armazenamento privado, HTTPS, WAF/rate limit e backup.
- ADR-007: outbox transaccional para notificações e eventos; consumidores idempotentes; retry exponencial limitado e fila de erro. Sem exatamente-uma-vez presumida.
- ADR-008: contratos OpenAPI versionados; clientes gerados ou tipados; evitar dependência directa do schema da BD.
## Sequência de reserva
```mermaid
sequenceDiagram
 participant U as Cliente
 participant API
 participant DB
 participant W as Worker
 participant P as Profissional
 U->>API: Criar cotação
 API->>DB: Validar preço e disponibilidade
 API-->>U: Cotação com expiração
 U->>API: Criar reserva + Idempotency-Key
 API->>DB: Transacção, reservar slot, criar evento/outbox
 API-->>U: Pedido recebido
 W->>P: Notificar pedido
 P->>API: Aceitar
 API->>DB: Validar estado, lock e confirmar
 API-->>P: Reserva confirmada
```
## Limites
A comunicação móvel é HTTPS JSON; uploads com URLs temporários, tamanho/tipo limitados e quarentena. Portal tem acesso às mesmas regras de domínio; operações sensíveis via API auditada, não edição SQL. Pagamento não bloqueia transacção externa; outbox, compensação e reconciliar. Timestamps UTC na BD e ISO 8601 na API; frontend Africa/Maputo. Cache apenas dados públicos ou com isolamento por utilizador. Valores em centavos MZN; inteiros e sem float.
