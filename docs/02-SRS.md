# SRS — Software Requirements Specification
Versão 0.1 | Proposta | IDs estáveis

## Requisitos funcionais e critérios de aceitação
| ID | Requisito | Critério de aceitação |
|---|---|---|
| FR-01 | Registo por telefone +258, nome e papel; termos/privacidade | telefone normalizado único; consentimento versionado; dados mínimos |
| FR-02 | OTP de verificação, login, recuperação e logout | OTP expira e é de uso único; tentativas limitadas; logout revoga sessão; erros genéricos |
| FR-03 | Conta, perfil, moradas, preferências | proprietário edita; terceiros não lêem; acesso à morada somente após confirmação |
| FR-04 | Catálogo pesquisável por zona e categoria | só serviços activos; paginação e preço indicativo; sem localização obrigatória |
| FR-05 | Perfil profissional público, competências e avaliação | apenas dados públicos e aprovados; documentos nunca expostos |
| FR-06 | Verificação documental e aprovação manual | estados pendente/aprovado/rejeitado/suspenso; motivo privado e auditoria |
| FR-07 | Disponibilidade | horários não sobrepostos, zona e fuso Africa/Maputo; bloquear reserva concorrente |
| FR-08 | Cotação | servidor calcula moeda MZN em unidades menores, preço congelado, expiração e discriminação |
| FR-09 | Criar reserva com idempotência | cliente confirmado, quote válida, morada própria, horário livre; duplicação retorna mesma reserva |
| FR-10 | Aceitar/recusar pedido | só profissional destinatário verificado; prazo; concorrência não permite duplo aceite |
| FR-11 | Iniciar/concluir serviço | transições autorizadas, timestamp e registo de eventos; estado inválido retorna 409 |
| FR-12 | Cancelar/expirar e reatribuir manualmente | motivo, ator e política versionada; evento e compensação financeira aplicáveis |
| FR-13 | Pagamento simulado; depois provedores | referências únicas; estados separados da reserva; webhook validado; sem cobrança real no dev |
| FR-14 | Carteira contabilística e levantamentos | saldo derivado do ledger; sem saldo negativo; dupla aprovação de levantamento |
| FR-15 | Reembolso e reconciliação | conciliar montante e referência; discrepâncias em fila manual; idempotência |
| FR-16 | Listar reservas por estado | apenas próprias ou escopo operacional autorizado; paginação |
| FR-17 | Mensagens entre partes | participantes autorizados por reserva; limite de abuso; retenção definida |
| FR-18 | Notificações | preferência para marketing; mensagens transaccionais sem dados sensíveis no push |
| FR-19 | Avaliação após conclusão | uma avaliação por cliente/reserva concluída; moderação e denúncia; sem manipulação |
| FR-20 | Portal administrativo | RBAC, MFA, auditar operações, filtros e vistas de exceção |
| FR-21 | Reclamação e suporte | caso ligado à reserva, estado, responsável, evidência, prazo operacional |
| FR-22 | Privacidade e eliminação | exportar/corrigir dados e pedido de eliminação; retenção legal a validar |
| FR-23 | Relatórios e monitorização | indicadores agregados, acesso por papel; logs sem PII desnecessária |
| FR-24 | Localização e acessibilidade | português de Moçambique; MZN/MT; alternativa de morada manual; leitores de ecrã |

## Requisitos não funcionais (metas iniciais, sujeitas a testes)
| ID | Meta | Verificação |
|---|---|---|
| NFR-01 | API p95 < 500 ms para leitura típica, 100 clientes concorrentes no ambiente de carga, sem PSP | teste de carga com dataset sintético; documentar ambiente |
| NFR-02 | disponibilidade mensal 99,5% para API após piloto | monitor externo; excluir janela apenas se acordada |
| NFR-03 | RPO ≤ 1 h, RTO ≤ 4 h, metas | restauração comprovada; backups cifrados separados |
| NFR-04 | TLS, acesso mínimo, segredos fora do repo, revisão RBAC | testes negativos; revisão de configuração |
| NFR-05 | redes instáveis | retry seguro, timeout, feedback; nenhuma duplicação financeira |
| NFR-06 | WCAG 2.2 AA como meta aplicável; contraste, fonte escalável e alvos táctis | auditoria e testes manuais; não reivindicar conformidade |
| NFR-07 | observabilidade | IDs de correlação, métricas de erro/latência, alertas e logs com retenção |
| NFR-08 | manutenção | API versionada, migrations reversíveis ou plano de recuperação, CI e documentação |
| NFR-09 | compatibilidade | versões mínimas Android/iOS a decidir após validar Expo SDK e dispositivos-alvo |
| NFR-10 | privacidade por desenho | minimização, retenção explícita, segregação e auditoria |

## Permissões
Cliente: ler catálogo/perfis públicos; gerir conta, moradas, reservas, mensagens e avaliação próprias. Profissional: gerir perfil/horário próprios; ver pedidos atribuídos, aceitar/recusar e actualizar estado; consultar ledger próprio. Operações: ver apenas casos e reservas necessários, validar profissionais, gerir exceções. Finanças: reconciliação e liquidação; sem alterar perfil/roles. Administrador de identidade: papéis e configuração; ações sensíveis auditadas. Política default-deny e testes de object-level authorisation.
