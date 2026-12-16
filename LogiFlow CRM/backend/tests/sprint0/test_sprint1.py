"""
Sprint 1 — Completar isolamento + venda.

Cobre:
- TenantMiddleware com validação REAL (tenant inexistente/inativo = 403)
  e isenções corretas (webhook/checkout/plans sem tenant).
- crm_enterprise escopado por tenant (oportunidades, métricas).
- dashboard com agregados reais somente do tenant.
- Nova escada de preços no billing (MEI 79,90 · Pequena 199,90 ·
  Pro 399,90 · Frota 599,90) e o ciclo completo do plano MEI.
- Onboarding sem pré-requisito fiscal + primeiro pedido em 1 chamada.
- Write-through: ocorrência e pedido criados pela API persistem no
  banco com tenant_id.
"""
import pytest

from models import Lead, Ocorrencia, Pedido, Subscription, Tenant
from routers import billing
from services.tenant_provisioning import provision_tenant_from_payment as real_provision


# ---------------------------------------------------------------- fake MP
class FakeMP:
    def __init__(self):
        self.payments = {}

    def create_customer(self, email, first_name, last_name, phone=None):
        return {"success": True, "customer_id": "cust-fake-1", "data": {"id": "cust-fake-1"}}

    def create_subscription_plan(self, reason, auto_recurring, back_url):
        return {"success": True, "plan_id": "plan-fake-1", "init_point": "https://fake/checkout"}

    def create_subscription(self, preapproval_plan_id, payer_email, card_token_id=None, back_url=None):
        return {"success": True, "subscription_id": "sub-fake-1",
                "init_point": "https://fake/checkout/sub", "data": {"id": "sub-fake-1"}}

    def create_pix_payment(self, **kwargs):
        pid = "pay-pix-mei"
        self.payments[pid] = {
            "id": pid, "status": "pending",
            "external_reference": kwargs.get("external_reference"),
            "transaction_amount": kwargs["transaction_amount"],
            "metadata": {}, "payer": {"id": "cust-fake-1"},
            "payment_method_id": "pix",
        }
        return {"success": True, "payment_id": pid, "qr_code": "pix-fake",
                "qr_code_base64": "ZmFrZQ==", "ticket_url": "https://fake/pix"}

    def cancel_subscription(self, subscription_id):
        return {"success": True}

    def process_webhook(self, webhook_data):
        pid = webhook_data.get("data", {}).get("id")
        return {"type": "payment", "payment": {"data": self.payments[pid]}}


@pytest.fixture()
def fake_mp(db, monkeypatch):
    fake = FakeMP()
    monkeypatch.setattr(billing, "mp_service", fake)
    monkeypatch.setattr(billing, "send_welcome_email", lambda **kw: None)
    monkeypatch.setattr(billing, "send_payment_confirmation", lambda **kw: None)
    monkeypatch.setattr(
        billing, "provision_tenant_from_payment",
        lambda **kw: real_provision(db=db, **kw),
    )
    return fake


# ------------------------------------------------------- middleware real
class TestMiddlewareValidacaoReal:
    def test_tenant_inexistente_403(self, client, world):
        r = client.get("/api/v1/clientes", headers={"X-Tenant-ID": "99999"})
        assert r.status_code == 403

    def test_tenant_inativo_403(self, client, world, db):
        from tests.sprint0.conftest import make_tenant

        t = make_tenant(db, "suspensa", "Empresa Suspensa LTDA")
        t.status = "suspended"
        db.commit()
        r = client.get("/api/v1/clientes", headers={"X-Tenant-ID": str(t.id)})
        assert r.status_code == 403

    def test_webhook_sem_tenant_nao_e_bloqueado_pelo_middleware(self, client, fake_mp, db):
        # Sem nenhum header de tenant: se o middleware não isentasse a
        # rota, a resposta seria 400 "Tenant não identificado".
        r = client.post(
            "/api/v1/billing/webhooks/mercadopago",
            json={"action": "payment.updated", "data": {"id": "inexistente"}},
        )
        assert r.status_code != 400 or "Tenant" not in r.text

    def test_plans_publico_sem_tenant(self, client):
        r = client.get("/api/v1/billing/plans")
        assert r.status_code == 200


# ------------------------------------------------------------- dashboard
class TestDashboard:
    def test_stats_somente_do_tenant(self, client, world):
        r = client.get("/api/v1/dashboard/stats", headers=world["headersA"])
        assert r.status_code == 200, r.text[:300]
        data = r.json()["data"]
        assert data["tenant_id"] == world["A"]["tenant"].id
        assert data["total_entregas"] == 1
        assert data["total_pedidos"] == 1
        codigos = [e["codigo"] for e in data["entregas_recentes"]]
        assert codigos == ["ENT-A-001"]

    def test_stats_b_nao_ve_a(self, client, world):
        r = client.get("/api/v1/dashboard/stats", headers=world["headersB"])
        assert r.status_code == 200
        codigos = [e["codigo"] for e in r.json()["data"]["entregas_recentes"]]
        assert codigos == ["ENT-B-001"]


# --------------------------------------------------------- crm enterprise
class TestCRMEnterprise:
    def test_lista_oportunidades_somente_do_tenant(self, client, world):
        r = client.get("/api/v1/crm/opportunities", headers=world["headersA"])
        assert r.status_code == 200, r.text[:300]
        nomes = [o["nome"] for o in r.json()]
        assert nomes == ["Oportunidade Secreta A"]

    def test_detalhe_de_b_404(self, client, world):
        r = client.get(
            f"/api/v1/crm/opportunities/{world['B']['oportunidade'].id}",
            headers=world["headersA"],
        )
        assert r.status_code == 404

    def test_update_de_b_404_e_intacto(self, client, world, db):
        r = client.put(
            f"/api/v1/crm/opportunities/{world['B']['oportunidade'].id}",
            headers=world["headersA"],
            json={"nome": "INVADIDO"},
        )
        assert r.status_code == 404
        db.expire_all()
        from models import Opportunity

        assert db.query(Opportunity).get(world["B"]["oportunidade"].id).nome == "Oportunidade Secreta B"

    def test_criar_oportunidade_em_cliente_de_b_404(self, client, world):
        r = client.post(
            "/api/v1/crm/opportunities",
            headers=world["headersA"],
            json={"cliente_id": str(world["B"]["cliente"].id), "nome": "Invasão"},
        )
        assert r.status_code == 404

    def test_criar_oportunidade_no_proprio_cliente(self, client, world):
        r = client.post(
            "/api/v1/crm/opportunities",
            headers=world["headersA"],
            json={"cliente_id": str(world["A"]["cliente"].id), "nome": "Opp Nova A",
                  "valor_estimado": 5000.0},
        )
        assert r.status_code == 201, r.text[:300]
        assert r.json()["nome"] == "Opp Nova A"

    def test_pipeline_value_somente_do_tenant(self, client, world):
        r = client.get("/api/v1/crm/metrics/pipeline-value", headers=world["headersA"])
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert body["total_pipeline"] == 10000.0
        assert body["open_opportunities"] == 1

    def test_cliente_360_de_b_404(self, client, world):
        r = client.get(f"/api/v1/crm/cliente-360/{world['B']['cliente'].id}",
                       headers=world["headersA"])
        assert r.status_code == 404

    def test_health_score_de_b_404(self, client, world):
        r = client.get(f"/api/v1/crm/health-score/{world['B']['cliente'].id}",
                       headers=world["headersA"])
        assert r.status_code == 404


# ------------------------------------------------------------ preços novos
class TestNovaEscada:
    def test_planos_e_precos(self, client):
        r = client.get("/api/v1/billing/plans")
        assert r.status_code == 200
        plans = r.json()["plans"]
        assert set(plans) == {"mei", "pequena", "pro", "frota"}
        assert plans["mei"]["amount"] == 79.90
        assert plans["pequena"]["amount"] == 199.90
        assert plans["pro"]["amount"] == 399.90
        assert plans["frota"]["amount"] == 599.90

    def test_sem_residuo_de_valores_antigos(self, client):
        r = client.get("/api/v1/billing/plans")
        amounts = {p["amount"] for p in r.json()["plans"].values()}
        assert 299.00 not in amounts
        assert 1499.00 not in amounts


# ------------------------------------------------------------- ciclo MEI
class TestCicloMEI:
    @pytest.fixture()
    def lead(self, db):
        ld = Lead(
            name="João MEI",
            email="joao@mei.test",
            phone="21977776666",
            company="João Entregas MEI",
            status="novo",
        )
        db.add(ld)
        db.commit()
        db.refresh(ld)
        return ld

    def _assinar_mei(self, client, fake_mp, lead):
        r = client.post(
            "/api/v1/billing/checkout/pix",
            json={"lead_id": lead.id, "plan": "mei", "payment_method": "pix"},
        )
        assert r.status_code == 200, r.text[:300]
        assert r.json()["amount"] == 79.90
        pid = r.json()["payment_id"]
        fake_mp.payments[pid]["status"] = "approved"
        fake_mp.payments[pid]["metadata"] = {"plan": "mei"}
        r = client.post(
            "/api/v1/billing/webhooks/mercadopago",
            json={"action": "payment.updated", "data": {"id": pid}},
        )
        assert r.status_code == 200, r.text[:300]

    def test_ciclo_completo_mei(self, client, fake_mp, lead, db):
        # 1) assina
        self._assinar_mei(client, fake_mp, lead)
        db.expire_all()
        tenant = db.query(Tenant).filter(Tenant.contact_email == lead.email).one()
        assert tenant.status == "active"
        assert tenant.plan == "mei"
        assert tenant.max_users == 3
        sub = db.query(Subscription).filter(Subscription.tenant_id == tenant.id).one()
        assert sub.status == "active"
        assert sub.amount == 79.90

        headers = {"X-Tenant-ID": str(tenant.id)}

        # 2) usa: primeiro pedido pelo onboarding, sem nada fiscal
        r = client.post(
            "/api/v1/onboarding/primeiro-pedido",
            headers=headers,
            json={"cliente_nome": "Loja do João", "cidade": "Rio de Janeiro", "uf": "RJ"},
        )
        assert r.status_code == 201, r.text[:300]
        assert r.json()["data"]["codigo_rastreio"]

        # 3) renova de plano (upgrade MEI -> Pequena) e cancela
        r = client.post(
            f"/api/v1/billing/subscriptions/{sub.id}/upgrade?new_plan=pequena",
            headers=headers,
        )
        assert r.status_code == 200, r.text[:300]
        assert r.json()["new_amount"] == 199.90

        r = client.post(f"/api/v1/billing/subscriptions/{sub.id}/cancel", headers=headers)
        assert r.status_code == 200, r.text[:300]
        db.expire_all()
        assert db.query(Subscription).get(sub.id).status in ("cancelled", "canceled")


# -------------------------------------------------------------- onboarding
class TestOnboarding:
    def test_etapas_mei_sem_fiscal(self, client, world, db):
        from tests.sprint0.conftest import make_tenant

        t = make_tenant(db, "mei-onb", "MEI Onboarding")
        t.plan = "mei"
        db.commit()
        r = client.get("/api/v1/onboarding/etapas", headers={"X-Tenant-ID": str(t.id)})
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert body["requer_fiscal"] is False
        ids = [e["id"] for e in body["etapas"]]
        assert "conectar_focusnfe" not in ids

    def test_etapas_pro_inclui_focus_opcional(self, client, world):
        r = client.get("/api/v1/onboarding/etapas", headers=world["headersA"])
        assert r.status_code == 200, r.text[:300]
        etapas = {e["id"]: e for e in r.json()["etapas"]}
        assert "conectar_focusnfe" in etapas
        assert etapas["conectar_focusnfe"]["obrigatoria"] is False

    def test_primeiro_pedido_escopado(self, client, world, db):
        r = client.post(
            "/api/v1/onboarding/primeiro-pedido",
            headers=world["headersA"],
            json={"cliente_nome": "Cliente Onboarding A"},
        )
        assert r.status_code == 201, r.text[:300]
        pid = r.json()["data"]["pedido_id"]
        db.expire_all()
        pedido = db.query(Pedido).get(pid)
        assert pedido.tenant_id == world["A"]["tenant"].id


# ------------------------------------------------------------ write-through
class TestWriteThrough:
    def test_ocorrencia_persiste_com_tenant(self, client, world, db):
        r = client.post(
            "/api/v1/ocorrencias",
            headers=world["headersA"],
            json={
                "pedido_id": "123",
                "tipo": "atraso",
                "titulo": "Atraso na coleta",
                "descricao": "Descrição detalhada da ocorrência de teste",
            },
        )
        assert r.status_code == 200, r.text[:300]
        db.expire_all()
        rows = db.query(Ocorrencia).filter(
            Ocorrencia.tenant_id == world["A"]["tenant"].id
        ).all()
        assert len(rows) == 1
        assert rows[0].titulo == "Atraso na coleta"

    def test_pedido_criado_aparece_na_listagem_db(self, client, world, db):
        from tests.sprint0.test_tenant_isolation import PEDIDO_PAYLOAD

        antes = client.get("/api/v1/pedidos", headers=world["headersA"]).json()["pagination"]["total"]
        r = client.post("/api/v1/pedidos", headers=world["headersA"], json=PEDIDO_PAYLOAD)
        assert r.status_code == 200, r.text[:300]
        depois = client.get("/api/v1/pedidos", headers=world["headersA"]).json()["pagination"]["total"]
        assert depois == antes + 1
        # e o status muda também no banco ao confirmar
        pid = r.json()["data"]["id"]
        client.post(f"/api/v1/pedidos/{pid}/confirmar", headers=world["headersA"])
        db.expire_all()
        row = db.query(Pedido).filter(
            Pedido.tenant_id == world["A"]["tenant"].id, Pedido.status == "confirmado"
        ).first()
        assert row is not None

    def test_veiculo_disponivel_vem_do_banco(self, client, world):
        r = client.get("/api/v1/veiculos/disponiveis", headers=world["headersA"])
        assert r.status_code == 200, r.text[:300]
        placas = [v["placa"] for v in r.json()["data"]]
        assert placas == ["AAA-A1"]

    def test_manutencao_persiste_e_lista(self, client, world, db):
        vid = world["A"]["veiculo"].id
        r = client.post(
            f"/api/v1/veiculos/{vid}/manutencao",
            headers=world["headersA"],
            json={
                "tipo": "preventiva", "data": "2026-12-16", "km_atual": 50000,
                "descricao": "Troca de óleo", "valor": 450.0,
            },
        )
        assert r.status_code == 200, r.text[:300]
        r = client.get(f"/api/v1/veiculos/{vid}/manutencoes", headers=world["headersA"])
        assert r.status_code == 200
        assert r.json()["pagination"]["total"] == 1
        # outro tenant não registra manutenção no veículo de A
        r = client.post(
            f"/api/v1/veiculos/{vid}/manutencao",
            headers=world["headersB"],
            json={
                "tipo": "corretiva", "data": "2026-12-16", "km_atual": 1,
                "descricao": "Invasão", "valor": 1.0,
            },
        )
        assert r.status_code == 404
