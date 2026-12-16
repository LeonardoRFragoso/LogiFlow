"""
LogiFlow CRM - Router Entregas
Endpoints para gestão de entregas
"""

from fastapi import APIRouter, HTTPException, Query, Path, Request, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date, timedelta
from enum import Enum
from sqlalchemy.orm import Session
import logging
import uuid

from database import get_db
from models import Entrega
from middleware.tenant import get_current_tenant_id
from loguru import logger

logger = logging.getLogger(__name__)
router = APIRouter()


class EntregaBase(BaseModel):
    codigo: str
    cliente_id: int
    cliente_nome: str
    endereco_entrega: str
    cidade: str
    uf: str
    motorista_id: Optional[int] = None
    motorista_nome: Optional[str] = None
    veiculo_placa: Optional[str] = None
    status: str = "aguardando_coleta"
    previsao_entrega: datetime
    observacoes: Optional[str] = None


class EntregaCreate(EntregaBase):
    pass


class EntregaUpdate(BaseModel):
    status: Optional[str] = None
    motorista_id: Optional[int] = None
    motorista_nome: Optional[str] = None
    veiculo_placa: Optional[str] = None
    observacoes: Optional[str] = None


class EntregaResponse(EntregaBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Mock de dados
entregas_mock = [
    {
        "id": 1,
        "codigo": "ENT-2024-001",
        "cliente_id": 1,
        "cliente_nome": "Alpha Trans",
        "endereco_entrega": "Rua das Entregas, 123",
        "cidade": "São Paulo",
        "uf": "SP",
        "motorista_id": 1,
        "motorista_nome": "João Silva",
        "veiculo_placa": "ABC-1234",
        "status": "em_transito",
        "previsao_entrega": (datetime.now() + timedelta(days=2)).isoformat(),
        "observacoes": "Entregar no período da manhã",
        "created_at": datetime.now().isoformat(),
        "updated_at": None
    },
    {
        "id": 2,
        "codigo": "ENT-2024-002",
        "cliente_id": 2,
        "cliente_nome": "Beta Log",
        "endereco_entrega": "Av. Central, 456",
        "cidade": "Rio de Janeiro",
        "uf": "RJ",
        "motorista_id": 2,
        "motorista_nome": "Maria Santos",
        "veiculo_placa": "DEF-5678",
        "status": "saiu_para_entrega",
        "previsao_entrega": datetime.now().isoformat(),
        "observacoes": None,
        "created_at": datetime.now().isoformat(),
        "updated_at": None
    },
    {
        "id": 3,
        "codigo": "ENT-2024-003",
        "cliente_id": 1,
        "cliente_nome": "Alpha Trans",
        "endereco_entrega": "Rua Comercial, 789",
        "cidade": "Campinas",
        "uf": "SP",
        "motorista_id": None,
        "motorista_nome": None,
        "veiculo_placa": None,
        "status": "aguardando_coleta",
        "previsao_entrega": (datetime.now() + timedelta(days=5)).isoformat(),
        "observacoes": None,
        "created_at": datetime.now().isoformat(),
        "updated_at": None
    }
]


@router.get("")
async def listar_entregas(
    request: Request,
    status: Optional[str] = None,
    cliente_id: Optional[int] = None,
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Lista entregas do tenant atual com filtros"""
    try:
        tenant_id = get_current_tenant_id(request)
        
        # Construir query base filtrando por tenant
        query = db.query(Entrega).filter(Entrega.tenant_id == tenant_id)
        
        # Aplicar filtros adicionais
        if status:
            query = query.filter(Entrega.status == status)
        if cliente_id:
            query = query.filter(Entrega.cliente_id == cliente_id)
        if data_inicio:
            query = query.filter(Entrega.data_entrega >= datetime.combine(data_inicio, datetime.min.time()))
        if data_fim:
            query = query.filter(Entrega.data_entrega <= datetime.combine(data_fim, datetime.max.time()))
        
        # Ordenar por data
        query = query.order_by(Entrega.data_entrega.desc())
        
        # Paginação
        total = query.count()
        entregas = query.offset((page - 1) * per_page).limit(per_page).all()
        
        logger.info(f"✅ Listadas {len(entregas)} entregas do tenant {tenant_id}")
        
        return {
            "success": True,
            "data": entregas,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erro ao listar entregas: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _entrega_response(e: Entrega) -> dict:
    return {
        "id": e.id,
        "codigo": e.codigo,
        "cliente_id": e.cliente_id,
        "cliente_nome": e.cliente_nome,
        "endereco_entrega": e.endereco_entrega,
        "cidade": e.cidade,
        "uf": e.uf,
        "motorista_id": None,
        "motorista_nome": None,
        "veiculo_placa": None,
        "status": e.status,
        "previsao_entrega": e.data_entrega or e.created_at,
        "observacoes": None,
        "created_at": e.created_at,
        "updated_at": None,
    }


@router.get("/stats")
async def obter_estatisticas_entregas(request: Request, db: Session = Depends(get_db)):
    """Obtém estatísticas das entregas do tenant atual"""
    tenant_id = get_current_tenant_id(request)
    entregas = db.query(Entrega).filter(Entrega.tenant_id == tenant_id).all()
    total = len(entregas)
    em_transito = len([e for e in entregas if e.status == "em_transito"])
    entregues = len([e for e in entregas if e.status == "entregue"])
    atrasadas = len([e for e in entregas if e.status in ["atrasada", "pendente"]])

    return {
        "total": total,
        "emTransito": em_transito,
        "entregues": entregues,
        "atrasadas": atrasadas
    }


@router.get("/{entrega_id}", response_model=EntregaResponse)
async def obter_entrega(entrega_id: int, request: Request, db: Session = Depends(get_db)):
    """Obtém detalhes de uma entrega específica (somente do tenant atual)"""
    tenant_id = get_current_tenant_id(request)
    entrega = db.query(Entrega).filter(
        Entrega.id == entrega_id, Entrega.tenant_id == tenant_id
    ).first()

    if not entrega:
        raise HTTPException(status_code=404, detail="Entrega não encontrada")

    return _entrega_response(entrega)


@router.post("/", response_model=EntregaResponse, status_code=201)
async def criar_entrega(entrega: EntregaCreate, request: Request, db: Session = Depends(get_db)):
    """Cria uma nova entrega vinculada ao tenant atual"""
    tenant_id = get_current_tenant_id(request)
    nova = Entrega(
        codigo=entrega.codigo,
        cliente_id=entrega.cliente_id,
        cliente_nome=entrega.cliente_nome,
        endereco_entrega=entrega.endereco_entrega,
        cidade=entrega.cidade,
        uf=entrega.uf,
        status=entrega.status,
        data_entrega=entrega.previsao_entrega,
        tenant_id=tenant_id,
    )
    db.add(nova)
    db.commit()
    db.refresh(nova)
    return _entrega_response(nova)


@router.patch("/{entrega_id}", response_model=EntregaResponse)
async def atualizar_entrega(
    entrega_id: int,
    entrega: EntregaUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Atualiza uma entrega existente (somente do tenant atual)"""
    tenant_id = get_current_tenant_id(request)
    existente = db.query(Entrega).filter(
        Entrega.id == entrega_id, Entrega.tenant_id == tenant_id
    ).first()

    if not existente:
        raise HTTPException(status_code=404, detail="Entrega não encontrada")

    if entrega.status is not None:
        existente.status = entrega.status
    db.commit()
    db.refresh(existente)
    return _entrega_response(existente)


@router.delete("/{entrega_id}", status_code=204)
async def excluir_entrega(entrega_id: int, request: Request, db: Session = Depends(get_db)):
    """Exclui uma entrega (somente do tenant atual)"""
    tenant_id = get_current_tenant_id(request)
    existente = db.query(Entrega).filter(
        Entrega.id == entrega_id, Entrega.tenant_id == tenant_id
    ).first()

    if not existente:
        raise HTTPException(status_code=404, detail="Entrega não encontrada")

    db.delete(existente)
    db.commit()
    return None

