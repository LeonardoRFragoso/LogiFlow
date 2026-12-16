# Desenho técnico — Integração Mercado Livre / Mercado Envios

**Data:** 2026-12-16 · **Sprint:** 1.4 (somente desenho — implementação é a primeira frente pós-lançamento)
**Produto:** LogiFlow (CRM+TMS multi-tenant) · **Segmento-alvo:** vendedores de Mercado Livre com entrega própria e pequenas transportadoras que atendem vendedores ML

---

## 1. Objetivo e escopo do MVP

Permitir que o tenant (vendedor ML) conecte a própria conta do Mercado Livre e:

1. **Importe vendas** do ML como pedidos no LogiFlow (entrega própria e Mercado Envios).
2. **Opere a entrega** no LogiFlow (atribuir motorista, acompanhar, concluir).
3. **Devolva o status** da entrega ao ML (postagem, em trânsito, entregue, ocorrência).
4. **Sincronize etiqueta/dados de envio** do Mercado Envios quando a venda usar Envios.

Fora do MVP: anúncios/estoque/preço, mensagens pós-venda, Mercado Pago, reputação, Full (envio pelo ML).

## 2. Modelo de credenciais — "traga sua chave" (BYOK), igual ao fiscal

Decisão de desenho herdada do padrão Focus NFe do LogiFlow:

- Cada tenant conecta a **própria conta ML** via OAuth 2.0 (authorization code + refresh token).
- A LogiFlow mantém **um único app** registrado no ML Developers (client_id/client_secret da plataforma — segredo de infraestrutura, não de billing).
- Os tokens de cada tenant (access + refresh, com expiração) ficam **criptografados por tenant**, no mesmo cofre usado pelas credenciais de integração existentes (`TenantCredentials`, `integration_type="mercadolivre"`).
- O tenant pode desconectar a qualquer momento (revoga o refresh token e apaga a credencial local).
- Nenhum custo de API do ML recai sobre a LogiFlow; limites de taxa são por app — ver §7.

## 3. Fluxo de conexão (OAuth)

```
Tenant (painel LogiFlow)                ML Developers / auth.mercadolivre.com.br
        |  "Conectar Mercado Livre"                 |
        |------------------------------------------>|  GET /authorization
        |                                           |  ?response_type=code
        |                                           |  &client_id=<APP_ID>
        |                                           |  &redirect_uri=<callback>
        |  vendedor autoriza                        |
        |<------------------------------------------|
        |  GET /integracoes/mercadolivre/callback?code=...
        |------------------------------------------>|  POST /oauth/token
        |                                           |  (code -> access+refresh)
        |  tokens criptografados por tenant         |
        |  GET /users/me -> grava ml_user_id        |
```

- Callback por ambiente (produção/homologação), HTTPS obrigatório.
- Renovação automática do access token via refresh token (job periódico + renovação sob demanda em 401).
- Estado (state) assinado com o tenant_id para impedir CSRF e vínculo cruzado entre tenants.

## 4. Fluxos de dados

### 4.1 Importação de vendas → pedidos

```
ML Notificações (webhook /orders, /shipments)
        |
        v
Fila de importação (idempotente por ml_order_id + ml_pack_id)
        |
        v
Pedido LogiFlow (origem="mercadolivre", external_id=ml_order_id)
  - comprador -> Cliente (dedupe por ml_user_id/documento)
  - itens -> itens do pedido (título, quantidade, SKU)
  - endereço de entrega -> destino do pedido
  - shipment (se Envios) -> dados de envio + etiqueta (URL/PDF)
```

- Webhook é o caminho principal; **polling de reconciliação** a cada 15 min cobre notificações perdidas (busca por `orders/search?seller=<ml_user_id>&order.date_created.from=<última sync>`).
- **Idempotência:** chave única `(tenant_id, ml_order_id)`; reimportar a mesma venda atualiza o pedido, nunca duplica.
- **Cancelamento/devolução no ML:** pedido é marcado `cancelado`/`devolvido` com motivo; se já houver entrega em rota, gera ocorrência automática para o operador decidir.

### 4.2 Devolução de status ao ML

| Evento LogiFlow | Ação no ML |
|---|---|
| Pedido criado a partir da venda | (nenhuma — só leitura) |
| Coleta realizada | `POST /shipments/{id}/...` status handling (quando Envios) |
| Saiu para entrega | Atualização de status do shipment |
| Entrega concluída | Marcar entregue (shipment status + data) |
| Ocorrência (atraso/avaria/recusa) | Nota/status intermediário quando a API permitir; caso contrário, apenas registro interno + alerta ao vendedor |

> Ponto de atenção: para **entrega própria** (fora do Envios), o ML limita o que pode ser atualizado via API — o MVP devolve o que a API de shipments permitir e registra o restante internamente. Validar na homologação do app ML quais transições são aceitas por tipo de envio.

### 4.3 Etiquetas (Mercado Envios)

- `GET /shipments/{shipment_id}/labels` (PDF/ZPL) → armazenar referência no pedido e expor no painel e no app do motorista.
- Impressão é responsabilidade do tenant; o LogiFlow só guarda e serve o arquivo.

## 5. Endpoints previstos

**Do ML (consumidos):**

| Método | Endpoint | Uso |
|---|---|---|
| GET | `auth.mercadolivre.com.br/authorization` | Início do OAuth |
| POST | `api.mercadolivre.com/oauth/token` | Troca code/refresh por access token |
| GET | `api.mercadolivre.com/users/me` | Identidade do vendedor (ml_user_id) |
| GET | `api.mercadolivre.com/orders/search?seller={id}` | Reconciliação/polling de vendas |
| GET | `api.mercadolivre.com/orders/{order_id}` | Detalhe da venda |
| GET | `api.mercadolivre.com/shipments/{shipment_id}` | Dados/status do envio |
| GET | `api.mercadolivre.com/shipments/{shipment_id}/labels` | Etiqueta PDF/ZPL |
| POST | `api.mercadolivre.com/shipments/{shipment_id}/...` | Atualizações de status permitidas |

**Do LogiFlow (novos):**

| Método | Rota | Uso |
|---|---|---|
| GET | `/api/v1/integracoes/mercadolivre/conectar` | Redireciona ao OAuth (tenant autenticado) |
| GET | `/api/v1/integracoes/mercadolivre/callback` | Recebe `code`, grava credencial do tenant (isento de tenant no middleware — entra pelo `state` assinado) |
| POST | `/api/v1/integracoes/mercadolivre/webhook` | Notificações do ML (isento de tenant; resolve o tenant pelo `user_id` da notificação) |
| POST | `/api/v1/integracoes/mercadolivre/sincronizar` | Força reconciliação manual do tenant |
| DELETE | `/api/v1/integracoes/mercadolivre/conexao` | Desconecta (apaga credencial do tenant) |

## 6. Modelo de dados

- `TenantCredentials` (existente): `integration_type="mercadolivre"`, payload criptografado `{access_token, refresh_token, ml_user_id, expires_at}`.
- `Pedido` (existente): `origem="mercadolivre"` — requer coluna de origem/external_id se ainda não houver (avaliar na implementação; alternativa: tabela de vínculo).
- Nova tabela de vínculo (proposta): `mercadolivre_vinculos(id, tenant_id, ml_order_id, ml_pack_id, ml_shipment_id, pedido_id, ultimo_status_ml, atualizado_em)` com **unique (tenant_id, ml_order_id)** — é a âncora da idempotência e do polling incremental.
- Isolamento: todo vínculo e toda importação carregam `tenant_id`; webhook resolve o tenant pelo `ml_user_id` → credencial, nunca por parâmetro da requisição.

## 7. Limites, riscos e dependências externas

- **Aprovação do app** no ML Developers e conformidade com os termos da API (dependência externa nº 1 — sem app aprovado, nada roda em produção).
- **Rate limits** por app/usuário: importação em fila com backoff; polling de reconciliação com janela incremental.
- **Webhooks do ML não garantem entrega ordenada nem única** → idempotência e reconciliação são obrigatórias, não opcionais.
- **Tipos de envio heterogêneos** (Envios, coleta, entrega própria, Full): o MVP cobre Envios + entrega própria; Full fica fora (a logística é do ML).
- Ambiente de teste do ML é limitado — prever conta de vendedor real de homologação do próprio Léo/Codeiro para validar ponta a ponta.

## 8. Esforço estimado

| Frente | Otimista | Realista |
|---|---|---|
| Registro/aprovação do app ML + OAuth + cofre de tokens | 2 dias | 4 dias |
| Importação (webhook + polling + idempotência + vínculo) | 3 dias | 5 dias |
| Devolução de status + etiquetas | 2 dias | 4 dias |
| Painel (conectar/status/sincronizar) + testes de isolamento | 2 dias | 3 dias |
| **Total** | **9 dias** | **16 dias** |

Pré-requisitos internos: Sprint 1 concluída (isolamento + billing) — este desenho assume o middleware validando tenant de verdade e o modelo de credenciais por tenant já provados.

## 9. Critério de aceite da implementação (futura)

1. Tenant conecta a conta ML em ≤ 2 minutos, sem ajuda.
2. Venda nova no ML vira pedido no LogiFlow em ≤ 1 minuto (webhook) ou ≤ 15 min (polling).
3. Reenvio da mesma notificação não duplica pedido (teste automatizado).
4. Entrega concluída no app do motorista reflete no ML (Envios) ou fica registrada como limitação conhecida (entrega própria).
5. Tenant A jamais importa enxerga vendas do tenant B (bateria de cruzamento, mesmo padrão das Sprints 0/1).
