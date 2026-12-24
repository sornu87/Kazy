# Modelo de dados — ERD lógico
O ficheiro [schema.sql](../contracts/schema.sql) é um modelo conceptual PostgreSQL, não uma migration pronta. A implementação Django deve concretizar constraints, índices e autorização.

```mermaid
erDiagram
 ACCOUNT ||--o{ ADDRESS : possui
 ACCOUNT ||--o| PROVIDER : perfil
 PROVIDER ||--o{ PROVIDER_DOCUMENT : apresenta
 CATEGORY ||--o{ SERVICE : agrupa
 PROVIDER ||--o{ PROVIDER_SERVICE : oferece
 SERVICE ||--o{ PROVIDER_SERVICE : pertence
 PROVIDER ||--o{ AVAILABILITY : declara
 ACCOUNT ||--o{ QUOTE : solicita
 PROVIDER_SERVICE ||--o{ QUOTE : precifica
 QUOTE ||--o| BOOKING : origina
 BOOKING ||--o{ BOOKING_EVENT : regista
 BOOKING ||--o{ PAYMENT : associa
 PAYMENT ||--o{ PAYMENT_EVENT : recebe
 PROVIDER ||--o{ LEDGER_ENTRY : contabiliza
 PROVIDER ||--o{ PAYOUT : solicita
 BOOKING ||--o{ MESSAGE : contém
 BOOKING ||--o| REVIEW : recebe
 BOOKING ||--o{ SUPPORT_CASE : associa
 ACCOUNT ||--o{ AUDIT_EVENT : executa
```
## Classificação e retenção
Público: categoria, oferta publicada, nome de apresentação e avaliação agregada. Interno: reservas, eventos, valores, disponibilidade. Confidencial: contacto, endereço exacto, mensagem, documentos de identificação; acesso apenas conforme finalidade e fase. Segredos/credenciais em gestor dedicado. Retenção por categoria, eliminação e anonimização a definir com jurídico e financeiro; não manter cópias desnecessárias. Dados financeiros e evidências de disputa podem precisar de retenção obrigatória; decisão formal antes do piloto.
## Invariantes
Cada cotação gera no máximo uma reserva; preço/duração/moeda imutáveis após criação (alterações via evento e nova cotação); slots activos não sobrepostos por profissional; PSP event id único; ledger append-only e deduplicado; não editar directamente saldo; review única e após conclusão; endereço congelado como snapshot protegido; timestamps e actor em todos eventos.
