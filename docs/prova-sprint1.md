# Prova Sprint 1 — Isolamento completo + Venda (segmento de entrada)

**Data:** 2026-12-16 · **Branch:** `sprint-1-venda` (a partir de `sprint-0-prova`) · **Repo:** `LeonardoRFragoso/LogiFlow`
**Ambiente da prova:** mesmo harness da Sprint 0 (routers e middleware reais sobre SQLite em memória).

## Resultado — números reais

| Suíte | Testes | Verdes | Vermelhos |
|---|---|---|---|
| Sprint 0 (`test_tenant_isolation.py` + `test_billing.py`) | 48 | **48** | 0 |
| Sprint 1 (`test_sprint1.py`) | 24 | **24** | 0 |
| **Total** | **72** | **72** | **0** |

Comando: `pytest tests/sprint0` (backend) — 72 passed.

## Etapa 1 — Isolamento completo (achados da Sprint 0 fechados)

1. **`crm_enterprise` (23 endpoints) escopado por tenant.** `Opportunity`/`CustomerInteraction` não têm `tenant_id` — o escopo vem do **Cliente dono**: guardas `_cliente_do_tenant`/`_oportunidade_do_tenant` no router (recurso de outro tenant = 404) e `tenant_id` injetado nos 5 serviços (métricas, alertas, health score, forecast, SLA), com queries filtradas via join no Cliente. Cache do dashboard de métricas agora é **por tenant**.
2. **`dashboard` real e escopado.** Os endpoints retornavam números **aleatórios** (`random.randint`) iguais para todos. Foram reescritos com agregados reais das tabelas do tenant (entregas, pedidos, motoristas, veículos, ocorrências).
3. **`TenantMiddleware._validate_tenant` deixou de ser mock.** Consulta real ao banco: tenant inexistente → 403; tenant inativo/suspenso → 403; falha de consulta → fail-closed (403). Testado nos três casos.
4. **Isenções do middleware corrigidas:** `/billing/webhooks/`, `/billing/checkout` e `/billing/plans` são pré-tenant por desenho (quem assina ainda não tem tenant; o webhook do gateway nunca carrega tenant). Sem isso, o webhook seria bloqueado com 400 em produção.
5. **`Ocorrencia.tenant_id`** criado (modelo + migration `014`), e as ocorrências criadas pela API agora **persistem no banco** com o tenant, com sincronização de status.
6. **Stores duplos tratados** (banco = fonte única; memória = read-model operacional sincronizado na escrita):
   - **Pedidos:** criação e mudanças de status fazem write-through para a tabela `pedidos` — pedido criado pela API agora aparece na listagem (que lê o banco) e o status confirmado reflete no banco.
   - **Veículos:** endpoints auxiliares (disponíveis, estatísticas, documentos vencendo, manutenção pendente) liam um dict que o CRUD nunca alimentava — foram reescritos sobre o banco. Manutenções ganharam tabela própria (`veiculo_manutencoes`, migration `014`) e endpoints persistidos por tenant.
   - **Ocorrências:** idem pedidos (persistência + sync de status).

## Etapa 2 — Nova tabela de preços no billing

- `LOGIFLOW_PLANS` e `PLAN_FEATURES` substituídos pela escada aprovada: **MEI R$ 79,90 · Pequena R$ 199,90 · Pro R$ 399,90 · Frota R$ 599,90**, com limites (usuários 3/10/25/ilimitado; veículos 5/20/60/ilimitado; pedidos 300/1.500/5.000/ilimitado) e a lógica da escada: **fiscal (Focus NFe BYOK) e GPS só do Pro para cima**.
- Aliases legados (`starter→mei`, `professional→pro`, `enterprise→frota`) mantidos na leitura para tenants antigos não quebrarem.
- Telas atualizadas sem resíduo dos valores antigos: checkout do app, modal de upgrade, pricing e seções do site de divulgação, modal de conversão de lead, dashboard de uso. (Os `299.00` restantes no repo são valores fictícios em scripts/testes de e-mail e gateway — não são preços de plano.)
- **Ciclo completo do MEI testado:** checkout Pix R$ 79,90 → webhook aprovado → tenant ativo (plano MEI, limites do plano) → primeiro pedido pelo onboarding → upgrade para Pequena (R$ 199,90) → cancelamento.

## Etapa 3 — Onboarding simplificado

- Novo router `routers/onboarding.py`:
  - `GET /onboarding/etapas` — etapas do plano do tenant; `requer_fiscal: false` sempre; a etapa **"conectar sua conta Focus NFe"** só aparece nos planos com fiscal (Pro/Frota) e é **opcional**.
  - `POST /onboarding/primeiro-pedido` — uma única chamada cria cliente (se preciso) + pedido escopados ao tenant e devolve o código de rastreio. Nenhum campo fiscal é aceito ou exigido.
- Registrado no `main.py` (`/api/v1/onboarding`).

## Etapa 4 — Desenho da integração Mercado Livre

Documento em `docs/desenho-integracao-mercadolivre.md` (sem código): OAuth por tenant no modelo "traga sua chave", importação idempotente de vendas → pedidos, devolução de status, etiquetas do Mercado Envios, endpoints previstos, modelo de dados, riscos e esforço estimado (9–16 dias).

## Correções colaterais encontradas pela bateria

- `crm_enterprise`: `OpportunityResponse`/`InteractionResponse` quebravam com os IDs inteiros do banco (schema pedia `str`) — os endpoints de oportunidades retornavam 500 com dados reais; corrigido com conversão explícita.
- `cliente-360` chamava `self._construir_timeline` num contexto sem `self` (500 garantido); corrigido.

## O que continua fora (registrado, não escondido)

- Routers fora desta rodada (`erp`, `notifications`, `rastreamento` público) seguem com a varredura estática da Sprint 0 pendente de bateria própria.
- O payload rico do pedido (itens/endereços/histórico) ainda vive no read-model em memória — o banco guarda o núcleo (status/cliente/valores) sincronizado na escrita; a migração completa do payload é refactor separado.
- Gateway de produção do billing segue sendo a Pagar.me (decisão do plano); os testes desta sprint são provider-neutros com gateway fake, como na Sprint 0.
