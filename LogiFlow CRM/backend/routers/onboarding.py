"""
LogiFlow CRM - Onboarding simplificado (Sprint 1.3)
====================================================
Segmento de entrada (MEI/pequena transportadora) entra e opera no
mesmo dia:

- NENHUM pré-requisito fiscal: CNPJ de transportadora, certificado
  digital e dados fiscais NÃO são pedidos no fluxo de entrada.
- A etapa "conectar sua conta Focus NFe" (modelo traga-sua-chave)
  só existe nos planos com fiscal (Pro/Frota) e é OPCIONAL — nunca
  bloqueia o primeiro pedido.
- Primeiro pedido em UMA chamada: cria o cliente (se preciso) e o
  pedido já escopados ao tenant, e devolve o código de rastreio.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import secrets

from sqlalchemy.orm import Session

from database import get_db
from middleware.tenant import get_current_tenant_id
from middleware.plan_authorization import PLAN_FEATURES, normalize_plan
from models import Cliente, Pedido, Tenant

router = APIRouter(tags=["Onboarding"])


def _etapas_do_plano(plan: str) -> list:
    plan = normalize_plan(plan)
    etapas = [
        {
            "id": "cadastro",
            "titulo": "Crie sua conta",
            "obrigatoria": True,
            "descricao": "Nome, e-mail e telefone. Sem dado fiscal nesta etapa.",
        },
        {
            "id": "pagamento",
            "titulo": "Escolha o plano e pague",
            "obrigatoria": True,
            "descricao": "Pix ou cartão. A conta é ativada na confirmação do pagamento.",
        },
        {
            "id": "primeiro_pedido",
            "titulo": "Crie seu primeiro pedido",
            "obrigatoria": True,
            "descricao": "Cliente, endereço de entrega e pronto: o pedido já nasce com link de rastreio.",
        },
    ]
    # Fiscal só existe onde o plano tem a feature — e mesmo lá é opcional.
    features = PLAN_FEATURES.get(plan, {}).get("features", [])
    if "fiscal_focusnfe" in features:
        etapas.append({
            "id": "conectar_focusnfe",
            "titulo": "Conectar sua conta Focus NFe (opcional)",
            "obrigatoria": False,
            "descricao": (
                "Só para emitir CT-e/MDF-e: cole o token da SUA conta Focus NFe "
                "nas configurações fiscais. Você contrata e paga a Focus "
                "diretamente; a LogiFlow só integra. Pode fazer depois, quando precisar."
            ),
        })
    return etapas


@router.get("/etapas")
async def etapas_onboarding(
    request: Request,
    plan: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Etapas do onboarding para o plano do tenant (ou o informado)."""
    tenant_id = get_current_tenant_id(request)
    if not plan:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        plan = tenant.plan if tenant else "mei"
    plan = normalize_plan(plan)
    return {
        "success": True,
        "plan": plan,
        "plan_name": PLAN_FEATURES.get(plan, {}).get("name", plan),
        "requer_fiscal": False,
        "etapas": _etapas_do_plano(plan),
    }


class PrimeiroPedidoRequest(BaseModel):
    cliente_nome: str = Field(..., min_length=2, max_length=255)
    cliente_id: Optional[int] = None
    endereco_entrega: Optional[str] = None
    cidade: Optional[str] = None
    uf: Optional[str] = None
    valor_mercadoria: Optional[float] = 0
    peso_total_kg: Optional[float] = None


@router.post("/primeiro-pedido", status_code=201)
async def primeiro_pedido(
    payload: PrimeiroPedidoRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Cria o primeiro pedido do tenant em uma única chamada.

    Sem nenhuma exigência fiscal: se o cliente não existir, é criado
    com o mínimo (nome). Retorna o pedido e o código de rastreio.
    """
    tenant_id = get_current_tenant_id(request)

    cliente = None
    if payload.cliente_id:
        cliente = db.query(Cliente).filter(
            Cliente.id == payload.cliente_id, Cliente.tenant_id == tenant_id
        ).first()
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente não encontrado")

    if cliente is None:
        cliente = Cliente(
            razao_social=payload.cliente_nome,
            tenant_id=tenant_id,
            ativo=True,
        )
        db.add(cliente)
        db.flush()

    codigo_rastreio = "LF" + secrets.token_hex(5).upper()
    pedido = Pedido(
        cliente_id=cliente.id,
        cliente_nome=cliente.razao_social,
        status="aguardando_confirmacao",
        prioridade="normal",
        tipo_frete="entrega",
        peso_total_kg=payload.peso_total_kg,
        valor_mercadoria=payload.valor_mercadoria or 0,
        tenant_id=tenant_id,
        criado_em=datetime.utcnow(),
    )
    db.add(pedido)
    db.commit()
    db.refresh(pedido)

    return {
        "success": True,
        "message": "Primeiro pedido criado. Sua operação já está rodando.",
        "data": {
            "pedido_id": pedido.id,
            "cliente_id": cliente.id,
            "cliente_nome": cliente.razao_social,
            "status": pedido.status,
            "codigo_rastreio": codigo_rastreio,
            "tenant_id": tenant_id,
        },
    }
