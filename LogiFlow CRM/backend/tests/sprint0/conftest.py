"""
Sprint 0 — Harness de prova (isolamento multi-tenant + billing).

Monta uma FastAPI mínima com os MESMOS routers e o MESMO TenantMiddleware
da aplicação real (main.py), sobre SQLite em memória, sem Redis/Celery.
O tenant é resolvido exatamente como em produção: claim `tenant_id` do JWT
ou header X-Tenant-ID (middleware.tenant.TenantMiddleware).
"""
import os
import sys
import uuid
from datetime import datetime, timedelta

os.environ.setdefault("USE_SQLITE", "true")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401  (registra todas as tabelas, incl. notifications)
import models_crm_enterprise  # noqa: F401  (tabelas do CRM enterprise)
import database
from database import Base, get_db
from middleware.tenant import TenantMiddleware
from routers import (
    auth,
    billing,
    clientes,
    cotacoes,
    crm_enterprise,
    dashboard,
    entregas,
    fiscal,
    motoristas,
    ocorrencias,
    onboarding,
    pedidos,
    tenant_credentials,
    tenants,
    veiculos,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _build_app() -> FastAPI:
    app = FastAPI(title="LogiFlow Sprint0 Harness")
    app.add_middleware(TenantMiddleware)
    app.include_router(auth.router, prefix="/api/v1/auth")
    app.include_router(clientes.router, prefix="/api/v1/clientes")
    app.include_router(cotacoes.router, prefix="/api/v1/cotacoes")
    app.include_router(pedidos.router, prefix="/api/v1/pedidos")
    app.include_router(entregas.router, prefix="/api/v1/entregas")
    app.include_router(motoristas.router, prefix="/api/v1/motoristas")
    app.include_router(veiculos.router, prefix="/api/v1/veiculos")
    app.include_router(ocorrencias.router, prefix="/api/v1/ocorrencias")
    app.include_router(fiscal.router, prefix="/api/v1/fiscal")
    app.include_router(tenant_credentials.router, prefix="/api/v1/tenant-credentials")
    app.include_router(tenants.router, prefix="/api/v1/api/tenants")
    app.include_router(billing.router, prefix="/api/v1")
    app.include_router(crm_enterprise.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1/dashboard")
    app.include_router(onboarding.router, prefix="/api/v1/onboarding")
    return app


app = _build_app()


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # Sprint 1: middleware e write-through usam database.get_session_local()
    # — apontar a factory global para o banco de teste (restaurada ao fim).
    _prev_session_local = database._SessionLocal
    database._SessionLocal = TestingSessionLocal
    # stores em memória dos routers legados começam vazios
    pedidos.pedidos_db.clear()
    ocorrencias.ocorrencias_db.clear()
    veiculos.veiculos_db.clear()
    veiculos.manutencoes_db.clear()
    session = TestingSessionLocal()
    yield session
    session.close()
    database._SessionLocal = _prev_session_local


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------- seed
def make_tenant(db, subdomain, company):
    from models import Tenant

    t = Tenant(
        subdomain=subdomain,
        company_name=company,
        contact_name=f"Contato {company}",
        contact_email=f"contato@{subdomain}.test",
        contact_phone="11999990000",
        db_name=f"logiflow_{subdomain}",
        db_user=f"user_{subdomain}",
        db_password="x" * 16,
        status="active",
        plan="pro",
        max_users=15,
        max_vehicles=30,
        max_orders_per_month=-1,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def make_user(db, tenant_id, email, tipo="admin"):
    from models import User
    from routers.auth import _hash_senha

    u = User(
        email=email,
        nome=f"Usuario {email}",
        senha_hash=_hash_senha("Senha123!"),
        tipo=tipo,
        status="ativo",
        tenant_id=tenant_id,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def token_for(user):
    from routers.auth import criar_access_token

    return criar_access_token(
        {
            "sub": str(user.id),
            "email": user.email,
            "tipo": user.tipo,
            "tenant_id": user.tenant_id,
        }
    )


@pytest.fixture()
def world(db):
    """Dois tenants completos (A e B) com dados realistas e marcadores únicos."""
    from models import (
        Cliente,
        ConfiguracaoFiscal,
        Cotacao,
        CTe,
        Entrega,
        Lead,
        Motorista,
        Opportunity,
        Pedido,
        Subscription,
        TenantCredentials,
        Veiculo,
    )

    tA = make_tenant(db, "empresa-a", "Empresa A Transportes")
    tB = make_tenant(db, "empresa-b", "Empresa B Logistica")
    adminA = make_user(db, tA.id, "admin@a.test")
    adminB = make_user(db, tB.id, "admin@b.test")
    userB = make_user(db, tB.id, "operador@b.test", tipo="operador")

    def seed(t, tag):
        cli = Cliente(razao_social=f"Cliente Secreto {tag}", tenant_id=t.id, ativo=True)
        mot = Motorista(nome=f"Motorista {tag}", tenant_id=t.id, status="ativo")
        vei = Veiculo(placa=f"AAA-{tag}1" if tag == "A" else "BBB-2002", tenant_id=t.id, status="ativo")
        db.add_all([cli, mot, vei])
        db.commit()
        ped = Pedido(
            cliente_id=cli.id,
            cliente_nome=cli.razao_social,
            status="confirmado",
            tenant_id=t.id,
        )
        ent = Entrega(
            codigo=f"ENT-{tag}-001",
            cliente_id=cli.id,
            cliente_nome=cli.razao_social,
            endereco_entrega=f"Rua Secreta {tag}, 100",
            cidade="São Paulo",
            uf="SP",
            status="em_transito",
            data_entrega=datetime.utcnow() + timedelta(days=1),
            tenant_id=t.id,
        )
        cot = Cotacao(
            numero=f"COT-{tag}-001",
            cliente_id=cli.id,
            cliente_nome=cli.razao_social,
            status="rascunho",
            tenant_id=t.id,
        )
        db.add_all([ped, ent, cot])
        db.commit()
        cfg = ConfiguracaoFiscal(
            id=str(uuid.uuid4()),
            tenant_id=str(t.id),
            emitente_cnpj=f"00.000.000/0001-0{tag}",
            emitente_razao_social=f"Emitente {tag}",
            emitente_ie="123456789",
            emitente_endereco="Rua Fiscal, 1",
            emitente_numero="1",
            emitente_bairro="Centro",
            emitente_cidade="São Paulo",
            emitente_uf="SP",
            emitente_cep="01000-000",
            focusnfe_token=f"TOKEN-SECRETO-{tag}",
        )
        cte = CTe(
            id=str(uuid.uuid4()),
            tenant_id=str(t.id),
            numero=100 + (1 if tag == "A" else 2),
            valor_total=1500.0,
            valor_receber=1500.0,
            peso_kg=100.0,
            tomador_tipo="0",
            tomador_cnpj="11.111.111/1111-11",
            tomador_nome=f"Tomador {tag}",
            remetente_cnpj="22.222.222/2222-22",
            remetente_nome=f"Remetente {tag}",
            destinatario_cnpj="33.333.333/3333-33",
            destinatario_nome=f"Destinatario {tag}",
            veiculo_placa="AAA-1001" if tag == "A" else "BBB-2002",
            veiculo_uf="SP",
        )
        cred = TenantCredentials(
            tenant_id=str(t.id),
            integration_type="erp",
            provider="omie",
            encrypted_credentials=TenantCredentials.encrypt_credentials(
                {"app_key": f"KEY-{tag}", "app_secret": f"SECRET-{tag}"}
            ),
            is_active=True,
        )
        sub = Subscription(
            tenant_id=t.id,
            plan="pro",
            status="active",
            amount=599.0,
            current_period_start=datetime.utcnow(),
            current_period_end=datetime.utcnow() + timedelta(days=30),
            payment_gateway="mercadopago",
            gateway_subscription_id=f"sub-{tag}",
        )
        opp = Opportunity(
            cliente_id=cli.id,
            nome=f"Oportunidade Secreta {tag}",
            valor_estimado=10000.0 if tag == "A" else 77777.0,
            probabilidade=50,
            sales_stage="lead",
        )
        db.add_all([cfg, cte, cred, sub, opp])
        db.commit()
        db.refresh(opp)
        return {
            "tenant": t,
            "cliente": cli,
            "motorista": mot,
            "veiculo": vei,
            "pedido": ped,
            "entrega": ent,
            "cotacao": cot,
            "cte": cte,
            "credencial": cred,
            "subscription": sub,
            "oportunidade": opp,
        }

    A = seed(tA, "A")
    B = seed(tB, "B")
    return {
        "A": A,
        "B": B,
        "adminA": adminA,
        "adminB": adminB,
        "userB": userB,
        "headersA": {"Authorization": f"Bearer {token_for(adminA)}", "X-Tenant-ID": str(tA.id)},
        "headersB": {"Authorization": f"Bearer {token_for(adminB)}", "X-Tenant-ID": str(tB.id)},
    }
