"""
Router para dashboard principal

Sprint 1: estatísticas REAIS e escopadas por tenant. A versão anterior
retornava números aleatórios (random) iguais para todos os tenants —
além de não servir para operar, misturava a noção de dados entre
empresas. Agora tudo é agregado das tabelas do próprio tenant.
"""
from fastapi import APIRouter, Depends, Request
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import get_db
from middleware.tenant import get_current_tenant_id
from models import Entrega, Motorista, Ocorrencia, Pedido, Veiculo

router = APIRouter()


def _entregas(db: Session, tenant_id: int):
    return db.query(Entrega).filter(Entrega.tenant_id == tenant_id)


@router.get("/stats")
async def obter_estatisticas_dashboard(request: Request, db: Session = Depends(get_db)):
    """Estatísticas do dashboard principal — somente do tenant atual."""
    tenant_id = get_current_tenant_id(request)
    hoje = datetime.utcnow().date()

    entregas = _entregas(db, tenant_id)
    em_transito = entregas.filter(Entrega.status == "em_transito").count()
    entregas_hoje = (
        entregas.filter(Entrega.status == "entregue")
        .filter(Entrega.data_entrega >= datetime.combine(hoje, datetime.min.time()))
        .filter(Entrega.data_entrega < datetime.combine(hoje, datetime.min.time()) + timedelta(days=1))
        .count()
    )
    atrasados = (
        entregas.filter(Entrega.status != "entregue")
        .filter(Entrega.data_entrega < datetime.utcnow())
        .count()
    )

    recentes = (
        entregas.order_by(Entrega.data_entrega.desc()).limit(5).all()
    )
    ocorrencias = (
        db.query(Ocorrencia)
        .filter(Ocorrencia.tenant_id == tenant_id, Ocorrencia.status == "aberta")
        .order_by(Ocorrencia.criado_em.desc())
        .limit(5)
        .all()
    )

    stats = {
        "tenant_id": tenant_id,
        "em_transito": em_transito,
        "entregas_hoje": entregas_hoje,
        "atrasados": atrasados,
        "total_entregas": entregas.count(),
        "total_pedidos": db.query(Pedido).filter(Pedido.tenant_id == tenant_id).count(),
        "entregas_recentes": [
            {
                "id": e.id,
                "codigo": e.codigo,
                "cliente": e.cliente_nome,
                "destino": f"{e.cidade}/{e.uf}" if e.cidade else None,
                "status": e.status,
                "previsao": e.data_entrega.isoformat() if e.data_entrega else None,
            }
            for e in recentes
        ],
        "ocorrencias_abertas": [
            {
                "id": o.id,
                "tipo": o.tipo,
                "descricao": o.descricao,
                "status": o.status,
                "criado_em": o.criado_em.isoformat() if o.criado_em else None,
            }
            for o in ocorrencias
        ],
        "motoristas_disponiveis": db.query(Motorista).filter(
            Motorista.tenant_id == tenant_id, Motorista.status == "ativo"
        ).count(),
        "veiculos_disponiveis": db.query(Veiculo).filter(
            Veiculo.tenant_id == tenant_id,
            Veiculo.status == "ativo",
            Veiculo.disponibilidade == "disponivel",
        ).count(),
    }

    return {"data": stats}


@router.get("/graficos/entregas-mes")
async def obter_grafico_entregas_mes(request: Request, db: Session = Depends(get_db)):
    """Entregas por dia no mês atual — somente do tenant atual."""
    tenant_id = get_current_tenant_id(request)
    agora = datetime.utcnow()
    inicio_mes = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    entregas = (
        _entregas(db, tenant_id)
        .filter(Entrega.data_entrega >= inicio_mes)
        .all()
    )
    por_dia = {}
    for e in entregas:
        if not e.data_entrega:
            continue
        dia = e.data_entrega.day
        por_dia.setdefault(dia, {"dia": dia, "entregas": 0, "atrasadas": 0})
        por_dia[dia]["entregas"] += 1
        if e.status != "entregue" and e.data_entrega < agora:
            por_dia[dia]["atrasadas"] += 1

    return {"data": [por_dia[d] for d in sorted(por_dia)]}


@router.get("/graficos/faturamento-trimestre")
async def obter_grafico_faturamento_trimestre(request: Request, db: Session = Depends(get_db)):
    """Faturamento do trimestre a partir dos pedidos do tenant.

    Sem fonte de faturamento real por pedido além de `valor_mercadoria`,
    o gráfico soma esse valor dos pedidos criados em cada mês do
    trimestre corrente — somente do tenant atual.
    """
    tenant_id = get_current_tenant_id(request)
    agora = datetime.utcnow()
    meses = []
    for delta in (2, 1, 0):
        ano = agora.year
        mes = agora.month - delta
        while mes <= 0:
            mes += 12
            ano -= 1
        meses.append((ano, mes))

    dados = []
    for ano, mes in meses:
        inicio = datetime(ano, mes, 1)
        fim = datetime(ano + (1 if mes == 12 else 0), 1 if mes == 12 else mes + 1, 1)
        total = (
            db.query(Pedido)
            .filter(
                Pedido.tenant_id == tenant_id,
                Pedido.criado_em >= inicio,
                Pedido.criado_em < fim,
            )
            .all()
        )
        dados.append({
            "mes": inicio.strftime("%B"),
            "faturamento": round(sum(p.valor_mercadoria or 0 for p in total), 2),
            "pedidos": len(total),
        })

    return {"data": dados}


@router.get("/graficos/status-entregas")
async def obter_grafico_status_entregas(request: Request, db: Session = Depends(get_db)):
    """Distribuição de status das entregas — somente do tenant atual."""
    tenant_id = get_current_tenant_id(request)
    entregas = _entregas(db, tenant_id).all()

    dados = {}
    for e in entregas:
        dados[e.status or "desconhecido"] = dados.get(e.status or "desconhecido", 0) + 1

    return {"data": dados}
