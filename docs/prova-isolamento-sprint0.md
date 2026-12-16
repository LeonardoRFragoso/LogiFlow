# Prova Sprint 0 — Isolamento multi-tenant + Billing

**Data:** 2026-12-15 (noite) · **Branch:** `sprint-0-prova` · **Repo:** `LeonardoRFragoso/LogiFlow`
**Ambiente da prova:** harness FastAPI com os mesmos routers e o mesmo `TenantMiddleware` de `main.py`, sobre SQLite em memória (Docker indisponível na máquina de execução; comandos equivalentes em `LogiFlow CRM/backend/tests/sprint0/`). Nenhum dinheiro real: gateway substituído por fake em memória.

## Resultado — números reais

| Suíte | Testes | Verdes | Vermelhos |
|---|---|---|---|
| Isolamento multi-tenant (`test_tenant_isolation.py`) | 40 | **40** | 0 |
| Billing (`test_billing.py`) | 8 | **8** | 0 |
| **Total Sprint 0** | **48** | **48** | **0** |

Comando: `pytest tests/sprint0` (backend) — 48 passed.

> Importante: a bateria **não passava no código original**. Os vazamentos abaixo foram encontrados pela prova e corrigidos nesta branch (ver "Correções"). Sem as correções, entregas, pedidos (detalhe/mutações), ocorrências, usuários, tenants info/usage e subscriptions vazavam ou quebravam entre tenants.

## 0.1 — Isolamento: resultado por recurso

Dois tenants completos (A e B) com clientes, motoristas, veículos, pedidos, entregas, cotações, CT-e, configuração fiscal, credenciais, usuários e subscription. Toda tentativa de A sobre B esperava 403/404 + dado de B intacto.

| Recurso (router) | Lista | Detalhe | Edição | Exclusão | Extra | Resultado |
|---|---|---|---|---|---|---|
| Clientes (`clientes`) | ✅ sem B | ✅ 404 | ✅ 404 + intacto | ✅ 404 + intacto | — | **ISOLADO** (já era) |
| Cotações (`cotacoes`) | ✅ | ✅ 404 | ✅ 404 | ✅ 404 | aprovar ✅ 404 | **ISOLADO** (já era) |
| Motoristas (`motoristas`) | ✅ | ✅ 404 | ✅ 404 + intacto | ✅ 404 | — | **ISOLADO** (já era) |
| Veículos (`veiculos`) | ✅ | ✅ 404 | ✅ 404 + intacto | ✅ 404 + intacto | — | **ISOLADO após correção** (DELETE era em memória e sempre falhava; auxiliares sem filtro) |
| Pedidos (`pedidos`) | ✅ (DB) | ✅ 404 | ✅ 404 | via cancelar ✅ 404 | em-andamento ✅ vazio p/ B; dono acessa ✅ | **ISOLADO após correção** (detalhe/mutações eram globais em memória, sem tenant) |
| Entregas (`entregas`) | ✅ | ✅ 404 | ✅ 404 + intacto | ✅ 404 + intacto | stats ✅ só do tenant | **ISOLADO após correção** (detalhe/criar/editar/excluir eram mock global sem tenant; reescritos sobre o DB) |
| Ocorrências (`ocorrencias`) | ✅ | ✅ 404 | ✅ 404 | — | resolver ✅ 404; dono acessa ✅ | **ISOLADO após correção** (store global sem tenant) |
| Fiscal (`fiscal`) | CT-e ✅ só do tenant | config ✅ só do próprio | — | — | `to_dict()` não expõe token Focus ✅ | **ISOLADO** (já era) |
| Credenciais (`tenant_credentials`) | ✅ só do tenant | — | ✅ 404 | ✅ 404 | — | **ISOLADO após correção** (404 virava 500 pelo `except` genérico) |
| Usuários (`auth /usuarios`) | ✅ só do tenant | — | status ✅ 404 + intacto | ✅ 404 | criar herda tenant do admin ✅ | **ISOLADO após correção** (lista retornava TODOS os usuários; `get_current_admin` quebrava com `current_user["tipo"]`) |
| Tenants info/usage (`tenants`) | — | info ✅ 403 | usage ✅ 403 | — | próprio ✅ 200 | **ISOLADO após correção** (qualquer tenant lia info/uso de outro) |
| Financeiro (`billing` subscriptions) | — | GET ✅ 403 | upgrade ✅ 404 | cancel ✅ 404 + intacta | — | **ISOLADO após correção** (nenhuma checagem de tenant existia) |

### Varredura estática dos demais routers (sem bateria executável nesta sprint)

| Router | Endpoints | Refs. a `tenant_id` | Leitura |
|---|---|---|---|
| `crm_enterprise` | 23 | **0** | ⚠️ **RISCO ALTO não coberto** — CRM enterprise sem nenhuma referência a tenant no código; requer bateria própria antes de vender |
| `dashboard` | 4 | **0** | ⚠️ Não coberto — agregações podem somar dados de todos os tenants |
| `erp` | 9 | **0** | ⚠️ Não coberto |
| `notifications` | 5 | **0** | ⚠️ Não coberto (provável escopo por usuário, conferir) |
| `rastreamento` | 12 | **0** | Rastreio público por código é por desenho (cliente final), mas o código de rastreio é a única barreira — auditar força do código |
| `maps`, `features`, `admin/quota` | 15 | 0 | Provavelmente globais por desenho (proxy de mapas, feature flags, admin) — confirmar papéis de acesso |
| `gps_tracking`, `nps`, `whatsapp`, `health_score`, `integrations`, `gps_self_service`, `cotacao_automatica`, `plan_info`, `leads`, `melhor_envio`, `admin/leads` | — | >0 | Têm filtro de tenant no código; **não executados** nesta bateria — entram na próxima rodada da prova |

## 0.2 — Billing: resultado

Provider-neutro (FakeMP em memória com o contrato do gateway; produção será Pagar.me — Sprint 1):

| Teste | Resultado |
|---|---|
| Checkout cartão aprovado → checkout criado (plano Professional, R$ 599) | ✅ |
| Checkout PIX gerado (QR + valor do plano Starter, R$ 299) | ✅ |
| Checkout com lead inexistente → 404 | ✅ |
| Listagem de planos | ✅ |
| Webhook pagamento **aprovado** → tenant provisionado **ativo**, subscription **ativa** vinculada, lead convertido | ✅ |
| Webhook **duplicado** → idempotente: 1 tenant, 1 subscription, nenhuma órfã | ✅ |
| Webhook **rejeitado** → nada provisiona, lead sem tenant | ✅ |
| Webhook **pendente** → nada provisiona | ✅ |

### Bugs de billing encontrados pela prova e corrigidos

1. `process_approved_payment` criava `Subscription` **órfã** (sem `tenant_id`, que é NOT NULL) e com kwarg inexistente `gateway=` (a coluna é `payment_gateway`) — o fluxo **nunca** provisionava.
2. O mesmo fluxo fazia `await` numa função síncrona de provisioning e tratava o `dict` de retorno como objeto `Tenant`.
3. `TenantProvisioningService.create_subscription` usava o mesmo kwarg errado `gateway=`.
4. `TenantProvisioningService.__del__` fechava **qualquer** sessão, inclusive uma injetada por quem chamou.
Correção: provisioning primeiro (tenant + subscription nascem vinculados), IDs do gateway vinculados depois, idempotência pela guarda `lead.tenant_id`, sessão injetável com ownership explícito.

## Correções de isolamento aplicadas nesta branch

- `routers/entregas.py` — detalhe/criar/atualizar/excluir/stats reescritos sobre o DB com filtro de tenant (antes: lista mock global).
- `routers/pedidos.py` — `tenant_id` gravado na criação e guarda `_pedido_do_tenant` em detalhe, edição, confirmar, atribuir, coleta, entrega, cancelar, status, em-andamento e estatísticas.
- `routers/ocorrencias.py` — idem: criação carimba tenant; lista/abertas/estatísticas filtram; detalhe e mutações com guarda.
- `routers/veiculos.py` — DELETE passou a operar no DB com filtro de tenant (antes: store em memória disjunto, sempre 404); auxiliares (`disponiveis`, manutenção, documentos, estatísticas, manutenções) filtrados por tenant; HTTPException não vira mais 500.
- `routers/auth.py` — `/usuarios` lista só o tenant do admin, criar herda o tenant, status/excluir só no próprio tenant; bug `current_user["tipo"]` → `.tipo` em `get_current_admin`/`get_current_gerente_ou_admin`.
- `routers/tenants.py` — `/{id}/info` e `/{id}/usage` exigem tenant do request == tenant do caminho (403).
- `routers/billing.py` — GET/cancel/upgrade de subscription exigem o próprio tenant.
- `routers/tenant_credentials.py` — `except HTTPException: raise` (404 real em vez de 500).

## Achados estruturais (não corrigidos — decisão/roadmap)

1. **`TenantMiddleware._validate_tenant` é mock**: qualquer `X-Tenant-ID`/claim é aceito como tenant válido e ativo, sem consultar o banco. O isolamento provado aqui é **por recurso** (cada router filtra), mas a autenticação do tenant em si não é verificada — e vários routers confiam no header. Endurecer o middleware é pré-requisito de produção.
2. **`Ocorrencia` (modelo DB) não tem `tenant_id`** — a guarda aplicada vale para o store em memória que o router usa hoje; se ocorrências forem persistidas, a coluna precisa nascer.
3. **Stores duplos**: pedidos/ocorrências/veículos têm CRUD parcialmente em memória e parcialmente em DB (ex.: pedido criado via API não aparece na listagem DB). Funciona para a prova de isolamento, mas é dívida técnica antes de escalar.
4. **Webhook e checkout de billing não estão nas rotas isentas do `TenantMiddleware`** — em produção, o webhook do gateway (sem tenant) tende a ser bloqueado com 400. Revisar isenções ao ligar o Pagar.me.
5. `database_provisioning.create_tenant_database` lança `NotImplementedError` (legado MySQL) — o provisioning cai para banco compartilhado, o que torna o isolamento por `tenant_id` ainda mais crítico.

## Critério de aceite da Sprint 0 (plano de conclusão)

- Isolamento: ✅ 100% das tentativas cruzadas nos recursos cobertos retornam 403/404 e nenhum dado de B aparece para A — **após as correções desta branch** (no código original, a bateria reprova).
- Billing: ✅ suíte verde de ponta a ponta; pagamento aprovado provisiona tenant ativo; webhook repetido não duplica; rejeitado/pendente não ativa.
- Pendente para "provado" completo: bateria dos routers restantes (destaque para `crm_enterprise` e `dashboard`, hoje com zero referências a tenant) e o endurecimento do `TenantMiddleware`.
