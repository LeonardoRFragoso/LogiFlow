"""
Sprint 0.2 — Testes mínimos de billing (provider-neutros, fake/sandbox).

O gateway real (Mercado Pago hoje; Pagar.me será o provider de produção)
é substituído por um FakeMP em memória com o mesmo contrato de retorno
dos métodos usados por routers/billing.py. Nenhum dinheiro real.
"""
import pytest

from models import Lead, Subscription, Tenant
from routers import billing
from services.tenant_provisioning import provision_tenant_from_payment as real_provision


class FakeMP:
    """Contrato mínimo usado pelo router de billing."""

    def __init__(self):
        self.payments = {}

    def create_customer(self, email, first_name, last_name, phone=None):
        return {"success": True, "customer_id": "cust-fake-1", "data": {"id": "cust-fake-1"}}

    def create_subscription_plan(self, reason, auto_recurring, back_url):
        return {"success": True, "plan_id": "plan-fake-1", "init_point": "https://fake/checkout"}

    def create_subscription(self, preapproval_plan_id, payer_email, card_token_id=None, back_url=None):
        return {
            "success": True,
            "subscription_id": "sub-fake-1",
            "init_point": "https://fake/checkout/sub",
            "data": {"id": "sub-fake-1"},
        }

    def create_pix_payment(self, **kwargs):
        pid = "pay-pix-1"
        self.payments[pid] = {
            "id": pid,
            "status": "pending",
            "external_reference": kwargs.get("external_reference"),
            "transaction_amount": kwargs["transaction_amount"],
            "metadata": {},
            "payer": {"id": "cust-fake-1"},
            "payment_method_id": "pix",
        }
        return {
            "success": True,
            "payment_id": pid,
            "qr_code": "pix-copia-e-cola-fake",
            "qr_code_base64": "ZmFrZQ==",
            "ticket_url": "https://fake/pix",
        }

    def process_webhook(self, webhook_data):
        pid = webhook_data.get("data", {}).get("id")
        return {"type": "payment", "payment": {"data": self.payments[pid]}}


@pytest.fixture()
def fake_mp(db, monkeypatch):
    fake = FakeMP()
    monkeypatch.setattr(billing, "mp_service", fake)
    monkeypatch.setattr(billing, "send_welcome_email", lambda **kw: None)
    monkeypatch.setattr(billing, "send_payment_confirmation", lambda **kw: None)
    # provisioning roda na MESMA sessão de teste
    monkeypatch.setattr(
        billing,
        "provision_tenant_from_payment",
        lambda **kw: real_provision(db=db, **kw),
    )
    return fake


@pytest.fixture()
def lead(db):
    ld = Lead(
        name="Maria Compradora",
        email="maria@compradora.test",
        phone="21988887777",
        company="Compradora Transportes LTDA",
        status="novo",
    )
    db.add(ld)
    db.commit()
    db.refresh(ld)
    return ld


HDR = {"X-Tenant-ID": "1"}  # contexto exigido pelo TenantMiddleware (mock de validação)


class TestCheckout:
    def test_checkout_cartao_aprovado(self, client, fake_mp, lead):
        r = client.post(
            "/api/v1/billing/checkout",
            headers=HDR,
            json={
                "lead_id": lead.id,
                "plan": "professional",
                "payment_method": "credit_card",
                "card_token": "tok_fake_aprovado",
            },
        )
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert body["success"] is True
        assert body["subscription_id"] == "sub-fake-1"
        assert body["plan"]["amount"] == 599.0

    def test_checkout_pix_gerado(self, client, fake_mp, lead):
        r = client.post(
            "/api/v1/billing/checkout/pix",
            headers=HDR,
            json={"lead_id": lead.id, "plan": "starter", "payment_method": "pix"},
        )
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert body["success"] is True
        assert body["qr_code"] == "pix-copia-e-cola-fake"
        assert body["amount"] == 299.0

    def test_checkout_lead_inexistente_404(self, client, fake_mp):
        r = client.post(
            "/api/v1/billing/checkout",
            headers=HDR,
            json={"lead_id": 99999, "plan": "starter", "payment_method": "pix"},
        )
        assert r.status_code == 404

    def test_planos_listados(self, client, fake_mp):
        r = client.get("/api/v1/billing/plans", headers=HDR)
        assert r.status_code == 200
        assert set(r.json()["plans"]) >= {"starter", "professional", "enterprise"}


class TestWebhookProvisioning:
    def _pagar_e_disparar(self, client, fake_mp, lead, status="approved"):
        r = client.post(
            "/api/v1/billing/checkout/pix",
            headers=HDR,
            json={"lead_id": lead.id, "plan": "professional", "payment_method": "pix"},
        )
        pid = r.json()["payment_id"]
        fake_mp.payments[pid]["status"] = status
        fake_mp.payments[pid]["metadata"] = {"plan": "professional"}
        return client.post(
            "/api/v1/billing/webhooks/mercadopago",
            headers=HDR,
            json={"action": "payment.updated", "data": {"id": pid}},
        )

    def test_webhook_aprovado_provisiona_tenant(self, client, fake_mp, lead, db):
        r = self._pagar_e_disparar(client, fake_mp, lead)
        assert r.status_code == 200, r.text[:300]
        db.expire_all()
        tenants = db.query(Tenant).filter(Tenant.contact_email == lead.email).all()
        assert len(tenants) == 1
        tenant = tenants[0]
        assert tenant.status == "active"
        assert tenant.plan == "professional"
        subs = db.query(Subscription).filter(Subscription.tenant_id == tenant.id).all()
        assert len(subs) == 1
        assert subs[0].status == "active"
        assert subs[0].amount == 599.0
        lead_db = db.query(Lead).get(lead.id)
        assert lead_db.tenant_id == tenant.id

    def test_webhook_duplicado_e_idempotente(self, client, fake_mp, lead, db):
        self._pagar_e_disparar(client, fake_mp, lead)
        r2 = self._pagar_e_disparar(client, fake_mp, lead)
        assert r2.status_code == 200
        db.expire_all()
        assert db.query(Tenant).filter(Tenant.contact_email == lead.email).count() == 1
        assert db.query(Subscription).count() == 1  # nenhuma subscription duplicada/órfã

    def test_webhook_rejeitado_nao_provisiona(self, client, fake_mp, lead, db):
        r = self._pagar_e_disparar(client, fake_mp, lead, status="rejected")
        assert r.status_code == 200
        db.expire_all()
        assert db.query(Tenant).filter(Tenant.contact_email == lead.email).count() == 0
        assert db.query(Lead).get(lead.id).tenant_id is None

    def test_webhook_pendente_nao_provisiona(self, client, fake_mp, lead, db):
        r = self._pagar_e_disparar(client, fake_mp, lead, status="pending")
        assert r.status_code == 200
        db.expire_all()
        assert db.query(Tenant).filter(Tenant.contact_email == lead.email).count() == 0
