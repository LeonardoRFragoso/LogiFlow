"""
LogiFlow CRM - SQLAlchemy Models
================================
Modelos de dados persistentes
"""

from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, Enum, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from database import Base


def generate_uuid():
    return str(uuid.uuid4())[:8].upper()


# ========================================
# Enums
# ========================================

class StatusEntrega(str, enum.Enum):
    AGUARDANDO_COLETA = "aguardando_coleta"
    COLETADO = "coletado"
    EM_TRANSITO = "em_transito"
    SAIU_PARA_ENTREGA = "saiu_para_entrega"
    ENTREGUE = "entregue"
    DEVOLVIDO = "devolvido"
    CANCELADO = "cancelado"


class StatusPedido(str, enum.Enum):
    AGUARDANDO = "aguardando"
    EM_SEPARACAO = "em_separacao"
    COLETADO = "coletado"
    EM_TRANSITO = "em_transito"
    ENTREGUE = "entregue"
    CANCELADO = "cancelado"


class StatusMotorista(str, enum.Enum):
    DISPONIVEL = "disponivel"
    EM_ROTA = "em_rota"
    INDISPONIVEL = "indisponivel"
    FERIAS = "ferias"


class StatusVeiculo(str, enum.Enum):
    DISPONIVEL = "disponivel"
    EM_USO = "em_uso"
    MANUTENCAO = "manutencao"
    INATIVO = "inativo"


class StatusCotacao(str, enum.Enum):
    PENDENTE = "pendente"
    ENVIADA = "enviada"
    APROVADA = "aprovada"
    RECUSADA = "recusada"
    EXPIRADA = "expirada"


class StatusLead(str, enum.Enum):
    NOVO = "novo"
    CONTATADO = "contatado"
    QUALIFICADO = "qualificado"
    CONVERTIDO = "convertido"
    PERDIDO = "perdido"


class StatusTenant(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    TRIAL = "trial"


class PlanType(str, enum.Enum):
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    TRIAL = "trial"


class PaymentGateway(str, enum.Enum):
    STRIPE = "stripe"
    ASAAS = "asaas"
    MERCADOPAGO = "mercadopago"


class NPSCategory(str, enum.Enum):
    PROMOTOR = "promotor"  # 9-10
    NEUTRO = "neutro"      # 7-8
    DETRATOR = "detrator"  # 0-6


class SurveyStatus(str, enum.Enum):
    ENVIADA = "enviada"
    RESPONDIDA = "respondida"
    EXPIRADA = "expirada"
    CANCELADA = "cancelada"


class ChurnRiskLevel(str, enum.Enum):
    BAIXO = "baixo"        # Verde
    MEDIO = "medio"        # Amarelo
    ALTO = "alto"          # Vermelho
    CRITICO = "critico"    # Roxo


class SalesStage(str, enum.Enum):
    LEAD = "lead"
    QUALIFICADO = "qualificado"
    PROPOSTA = "proposta"
    NEGOCIACAO = "negociacao"
    GANHO = "ganho"
    PERDIDO = "perdido"


class InteractionType(str, enum.Enum):
    CALL = "call"
    EMAIL = "email"
    MEETING = "meeting"
    WHATSAPP = "whatsapp"
    FOLLOW_UP = "follow_up"
    NOTE = "note"


# ========================================
# Auth Models
# ========================================


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False, index=True)
    nome = Column(String(255), nullable=True)
    senha_hash = Column(String(255), nullable=True)
    tipo = Column(String(50), nullable=True)
    status = Column(String(50), default="ativo")
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    tenant = relationship("Tenant", back_populates="users")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    token = Column(String(255), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    expire_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)



# ========================================
# Models
# ========================================

class Cliente(Base):
    __tablename__ = "clientes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    # Dados da Empresa
    razao_social = Column(String(255), nullable=False)
    nome_fantasia = Column(String(255), nullable=True)
    cnpj = Column(String(20), nullable=True, index=True)
    ie = Column(String(20), nullable=True)  # Inscrição Estadual
    
    # Contato
    contato_nome = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    telefone = Column(String(20), nullable=True)
    celular = Column(String(20), nullable=True)
    
    # Endereço
    cep = Column(String(10), nullable=True)
    logradouro = Column(String(255), nullable=True)
    numero = Column(String(20), nullable=True)
    complemento = Column(String(100), nullable=True)
    bairro = Column(String(100), nullable=True)
    cidade = Column(String(100), nullable=True)
    uf = Column(String(2), nullable=True)
    
    # Comercial
    condicao_pagamento = Column(String(50), nullable=True, default="30_dias")
    limite_credito = Column(Float, nullable=True, default=0)
    
    # Status e Observações
    ativo = Column(Boolean, default=True, index=True)
    observacoes = Column(Text, nullable=True)
    
    # Multi-tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pedidos = relationship("Pedido", back_populates="cliente")
    cotacoes = relationship("Cotacao", back_populates="cliente")
    oportunidades = relationship("Opportunity", back_populates="cliente")
    interacoes = relationship("CustomerInteraction", back_populates="cliente")
    
    # Propriedade para compatibilidade com código legado
    @property
    def nome(self):
        return self.nome_fantasia or self.razao_social
    
    @property
    def endereco(self):
        """Retorna endereço formatado para compatibilidade"""
        partes = [self.logradouro]
        if self.numero:
            partes.append(self.numero)
        if self.complemento:
            partes.append(self.complemento)
        return ", ".join(filter(None, partes))


class Motorista(Base):
    __tablename__ = "motoristas"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Dados Pessoais
    nome = Column(String(255), nullable=False)
    cpf = Column(String(20), nullable=True, index=True)
    rg = Column(String(20), nullable=True)
    data_nascimento = Column(String(20), nullable=True)
    
    # CNH - campos planos
    cnh_numero = Column(String(20), nullable=True)
    cnh_categoria = Column(String(5), nullable=True, default="E")
    cnh_validade = Column(String(20), nullable=True)
    
    # Contato
    telefone = Column(String(20), nullable=True)
    celular = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    
    # Endereço
    cep = Column(String(10), nullable=True)
    endereco = Column(String(255), nullable=True)
    cidade = Column(String(100), nullable=True)
    uf = Column(String(2), nullable=True)
    
    # Situação
    status = Column(String(50), nullable=True, default="ativo", index=True)
    disponibilidade = Column(String(50), nullable=True, default="disponivel")
    tipo_contrato = Column(String(50), nullable=True, default="clt")
    data_admissao = Column(String(20), nullable=True)
    
    # Outros
    observacoes = Column(Text, nullable=True)
    foto_url = Column(String(500), nullable=True)
    veiculo_padrao_id = Column(Integer, nullable=True)
    
    # Multi-tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pedidos = relationship("Pedido", back_populates="motorista")
    
    # Propriedade para compatibilidade
    @property
    def cnh(self):
        return self.cnh_numero


class Veiculo(Base):
    __tablename__ = "veiculos"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Identificação
    placa = Column(String(20), nullable=False, unique=True, index=True)
    renavam = Column(String(20), nullable=True)
    chassi = Column(String(50), nullable=True)
    
    # Características
    marca = Column(String(100), nullable=True)
    modelo = Column(String(100), nullable=True)
    ano_fabricacao = Column(Integer, nullable=True)
    ano_modelo = Column(Integer, nullable=True)
    cor = Column(String(50), nullable=True)
    
    # Tipo
    tipo = Column(String(50), nullable=True, default="truck")
    tipo_carroceria = Column(String(50), nullable=True, default="bau")
    tipo_propriedade = Column(String(50), nullable=True, default="proprio")
    
    # Capacidade
    capacidade_kg = Column(Float, nullable=True)
    capacidade_m3 = Column(Float, nullable=True)
    eixos = Column(Integer, nullable=True, default=2)
    km_atual = Column(Integer, nullable=True, default=0)
    
    # Documentação
    rntrc = Column(String(50), nullable=True)
    antt = Column(String(50), nullable=True)
    
    # Propriedade
    proprietario_nome = Column(String(255), nullable=True)
    proprietario_documento = Column(String(20), nullable=True)
    
    # Documentos e Seguro
    licenciamento_validade = Column(String(20), nullable=True)
    seguro_apolice = Column(String(50), nullable=True)
    seguro_validade = Column(String(20), nullable=True)
    seguro_valor = Column(Float, nullable=True)
    
    # Status
    status = Column(String(50), nullable=True, default="ativo", index=True)
    disponibilidade = Column(String(50), nullable=True, default="disponivel")
    
    # Outros
    observacoes = Column(Text, nullable=True)
    foto_url = Column(String(500), nullable=True)
    motorista_padrao_id = Column(Integer, nullable=True)
    
    # Multi-tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Propriedade para compatibilidade com código legado
    @property
    def ano(self):
        return self.ano_fabricacao


class VeiculoManutencao(Base):
    """Manutenções de veículos (Sprint 1).

    Antes viviam apenas num dict em memória (`manutencoes_db` no router),
    disjunto dos veículos persistidos — o store duplo fazia os endpoints
    auxiliares enxergarem uma frota diferente da do CRUD. Agora a
    manutenção é persistida, vinculada ao veículo e ao tenant.
    """
    __tablename__ = "veiculo_manutencoes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    veiculo_id = Column(Integer, ForeignKey("veiculos.id"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    tipo = Column(String(50), nullable=False)
    data = Column(DateTime, nullable=False)
    km_atual = Column(Integer, nullable=True)
    descricao = Column(Text, nullable=True)
    valor = Column(Float, nullable=True)
    oficina = Column(String(255), nullable=True)
    pecas_trocadas = Column(Text, nullable=True)  # JSON serializado (lista de peças)
    proxima_km = Column(Integer, nullable=True)
    proxima_data = Column(DateTime, nullable=True)
    observacoes = Column(Text, nullable=True)
    registrado_em = Column(DateTime, default=datetime.utcnow)


class Pedido(Base):
    __tablename__ = "pedidos"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    cliente_nome = Column(String(255), nullable=True)
    status = Column(String(50), nullable=True)
    prioridade = Column(String(50), nullable=True)
    tipo_frete = Column(String(50), nullable=True)
    peso_total_kg = Column(Float, nullable=True)
    volume_total_m3 = Column(Float, nullable=True)
    valor_mercadoria = Column(Float, nullable=True)
    motorista_id = Column(Integer, ForeignKey("motoristas.id"), nullable=True)
    veiculo_id = Column(Integer, ForeignKey("veiculos.id"), nullable=True)
    criado_em = Column(DateTime, default=datetime.utcnow)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)

    # Relationships
    cliente = relationship("Cliente", back_populates="pedidos")
    motorista = relationship("Motorista", back_populates="pedidos")


class Entrega(Base):
    __tablename__ = "entregas"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo = Column(String(100), nullable=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    cliente_nome = Column(String(255), nullable=True)
    endereco_entrega = Column(Text, nullable=True)
    cidade = Column(String(100), nullable=True)
    uf = Column(String(2), nullable=True)
    status = Column(String(50), nullable=True)
    data_entrega = Column(DateTime, nullable=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)



class Cotacao(Base):
    __tablename__ = "cotacoes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    numero = Column(String(20), unique=True, nullable=True, index=True)
    
    # Cliente
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    cliente_nome = Column(String(255), nullable=True)
    
    # Origem
    origem_cidade = Column(String(100), nullable=True)
    origem_uf = Column(String(2), nullable=True)
    origem_cep = Column(String(10), nullable=True)
    origem_logradouro = Column(String(255), nullable=True)
    
    # Destino
    destino_cidade = Column(String(100), nullable=True)
    destino_uf = Column(String(2), nullable=True)
    destino_cep = Column(String(10), nullable=True)
    destino_logradouro = Column(String(255), nullable=True)
    
    # Carga
    tipo_carga = Column(String(50), nullable=True, default="geral")
    modal = Column(String(50), nullable=True, default="rodoviario")
    peso_kg = Column(Float, default=0)
    cubagem_m3 = Column(Float, nullable=True)
    quantidade_volumes = Column(Integer, default=1)
    valor_mercadoria = Column(Float, default=0)
    
    # Valores e Prazo
    prazo_estimado = Column(Integer, default=5)
    valor_frete = Column(Float, default=0)
    valor_seguro = Column(Float, default=0)
    valor_adicional = Column(Float, default=0)
    validade = Column(String(20), nullable=True)
    
    # Status
    status = Column(String(20), default="rascunho", index=True)
    urgente = Column(Boolean, default=False)
    observacoes = Column(Text, nullable=True)
    
    # Multi-tenant
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    cliente = relationship("Cliente", back_populates="cotacoes")
    
    # Propriedade para compatibilidade
    @property
    def prazo_dias(self):
        return self.prazo_estimado


class Ocorrencia(Base):
    __tablename__ = "ocorrencias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entrega_id = Column(Integer, ForeignKey("entregas.id"), nullable=True)
    # Multi-tenant (Sprint 1): antes a ocorrência persistida não tinha
    # vínculo com o tenant — o isolamento dependia só do store em memória.
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    tipo = Column(String(50))
    titulo = Column(String(200))
    descricao = Column(Text)
    prioridade = Column(String(20), default="media")
    status = Column(String(20), default="aberta")
    data_ocorrencia = Column(DateTime, default=datetime.utcnow)
    
    criado_em = Column(DateTime, default=datetime.utcnow)
    atualizado_em = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ========================================
# SaaS / Multi-Tenant Models
# ========================================

class Lead(Base):
    """Leads capturados - Entrada do funil comercial"""
    __tablename__ = "leads"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), nullable=False, unique=True, index=True)
    phone = Column(String(20), nullable=False)
    company = Column(String(150), nullable=False)
    
    cargo = Column(String(100))
    website = Column(String(255))
    linkedin = Column(String(255))
    
    vehicles = Column(String(20))
    message = Column(Text)
    necessidade_descrita = Column(Text)
    
    status = Column(String(20), default=StatusLead.NOVO.value, index=True)
    source = Column(String(50), default="site", index=True)
    source_details = Column(String(255))
    
    lead_score = Column(Integer, default=0, index=True)
    estagio_maturidade = Column(String(50), default="frio")
    
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    
    primeiro_contato_em = Column(DateTime, nullable=True)
    ultimo_contato_em = Column(DateTime, nullable=True)
    proximo_followup_em = Column(DateTime, nullable=True, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    converted_at = Column(DateTime, nullable=True)
    converted_to_cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    
    motivo_descarte = Column(Text, nullable=True)
    
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True)
    
    # Relationships
    tenant = relationship("Tenant", back_populates="leads")
    assigned_user = relationship("User", foreign_keys=[assigned_to])
    converted_cliente = relationship("Cliente", foreign_keys=[converted_to_cliente_id])
    historico_status = relationship("LeadStatusHistory", back_populates="lead", foreign_keys="LeadStatusHistory.lead_id")


class Tenant(Base):
    """Clientes SaaS (multi-tenant)"""
    __tablename__ = "tenants"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    subdomain = Column(String(50), nullable=False, unique=True, index=True)
    company_name = Column(String(150), nullable=False)
    contact_name = Column(String(150), nullable=False)
    contact_email = Column(String(150), nullable=False, index=True)
    contact_phone = Column(String(20))
    
    # Banco de dados dedicado
    db_name = Column(String(100), nullable=False, unique=True)
    db_user = Column(String(100), nullable=False)
    db_password = Column(String(255), nullable=False)
    
    # Storage
    s3_bucket = Column(String(100))
    
    # Status
    status = Column(String(20), default=StatusTenant.TRIAL.value, index=True)
    trial_ends_at = Column(DateTime, nullable=True)
    
    # Plano e Limites
    plan = Column(String(20), default=PlanType.STARTER.value)
    max_users = Column(Integer, default=5)
    max_vehicles = Column(Integer, default=10)
    max_orders_per_month = Column(Integer, default=500)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    cancelled_at = Column(DateTime, nullable=True)
    
    # Relationships
    users = relationship("User", back_populates="tenant")
    leads = relationship("Lead", back_populates="tenant")
    subscriptions = relationship("Subscription", back_populates="tenant")


class Subscription(Base):
    """Assinaturas e pagamentos recorrentes"""
    __tablename__ = "subscriptions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    
    plan = Column(String(20), nullable=False)
    status = Column(String(20), default=SubscriptionStatus.TRIAL.value, index=True)
    
    # Valores
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="BRL")
    billing_cycle = Column(String(20), default="monthly")
    
    # Datas
    current_period_start = Column(DateTime, nullable=False)
    current_period_end = Column(DateTime, nullable=False, index=True)
    trial_ends_at = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    
    # Gateway de pagamento
    payment_gateway = Column(String(20), default=PaymentGateway.ASAAS.value)
    gateway_subscription_id = Column(String(255))
    gateway_customer_id = Column(String(255))
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    tenant = relationship("Tenant", back_populates="subscriptions")


# ========================================
# NPS e Satisfação
# ========================================

class NPSSurvey(Base):
    """Pesquisas NPS (Net Promoter Score)"""
    __tablename__ = "nps_surveys"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    cliente_id = Column(String(50), nullable=False, index=True)
    
    # Tipo de pesquisa
    tipo = Column(String(20), nullable=False)  # "30_dias" ou "90_dias"
    
    # Pergunta
    pergunta = Column(Text, default="Em uma escala de 0 a 10, quanto você recomendaria o LogiFlow CRM para um amigo ou colega?")
    
    # Resposta
    score = Column(Integer, nullable=True)  # 0-10
    categoria = Column(String(20), nullable=True)  # promotor, neutro, detrator
    feedback_texto = Column(Text, nullable=True)
    
    # Status
    status = Column(String(20), default=SurveyStatus.ENVIADA.value, index=True)
    
    # Datas
    data_criacao = Column(DateTime, default=datetime.utcnow, index=True)
    data_expiracao = Column(DateTime, nullable=False)
    data_resposta = Column(DateTime, nullable=True)
    data_envio_email = Column(DateTime, nullable=True)
    
    # Metadados
    link_pesquisa = Column(String(500), nullable=True)
    ip_resposta = Column(String(50), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CSATSurvey(Base):
    """Pesquisas CSAT (Customer Satisfaction) - Pós-Suporte"""
    __tablename__ = "csat_surveys"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    cliente_id = Column(String(50), nullable=False, index=True)
    ticket_id = Column(String(50), nullable=False, index=True)
    
    # Pergunta
    pergunta = Column(Text, default="Como você avalia o atendimento recebido?")
    
    # Resposta
    score = Column(Integer, nullable=True)  # 1-5
    comentario = Column(Text, nullable=True)
    
    # Status
    status = Column(String(20), default=SurveyStatus.ENVIADA.value, index=True)
    
    # Datas
    data_criacao = Column(DateTime, default=datetime.utcnow, index=True)
    data_expiracao = Column(DateTime, nullable=False)
    data_resposta = Column(DateTime, nullable=True)
    data_envio_email = Column(DateTime, nullable=True)
    
    # Metadados
    link_pesquisa = Column(String(500), nullable=True)
    ip_resposta = Column(String(50), nullable=True)
    atendente_responsavel = Column(String(100), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChurnAlert(Base):
    """Alertas de Risco de Churn"""
    __tablename__ = "churn_alerts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    cliente_id = Column(String(50), nullable=False, index=True)
    
    # Health Score
    health_score = Column(Float, nullable=False, index=True)
    health_score_anterior = Column(Float, nullable=True)
    
    # Risco
    nivel_risco = Column(String(20), nullable=False, index=True)  # baixo, medio, alto, critico
    probabilidade_churn = Column(Float, nullable=False)  # 0-100%
    
    # Motivos
    motivos = Column(Text, nullable=True)  # JSON array de motivos
    metricas_criticas = Column(Text, nullable=True)  # JSON array de métricas problemáticas
    
    # Ações
    acao_requerida = Column(Boolean, default=False, index=True)
    acao_sugerida = Column(Text, nullable=True)
    prazo_acao_dias = Column(Integer, nullable=True)
    
    # Status
    status = Column(String(20), default="ativo", index=True)  # ativo, resolvido, ignorado
    atribuido_a = Column(String(100), nullable=True)  # CS responsável
    
    # Resolução
    data_resolucao = Column(DateTime, nullable=True)
    acoes_tomadas = Column(Text, nullable=True)  # JSON array de ações
    resultado = Column(String(50), nullable=True)  # sucesso, churn_ocorreu, falso_positivo
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    notificado_em = Column(DateTime, nullable=True)


class CustomerSuccessAction(Base):
    """Ações de Customer Success"""
    __tablename__ = "cs_actions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    cliente_id = Column(String(50), nullable=False, index=True)
    
    # Origem
    origem_tipo = Column(String(50), nullable=False)  # nps_detrator, csat_baixo, churn_alert, manual
    origem_id = Column(String(50), nullable=True)  # ID da pesquisa ou alerta
    
    # Ação
    tipo = Column(String(50), nullable=False)  # contato_telefone, email, reuniao, treinamento, etc
    titulo = Column(String(200), nullable=False)
    descricao = Column(Text, nullable=True)
    
    # Responsável
    responsavel = Column(String(100), nullable=False)
    
    # Status
    status = Column(String(20), default="pendente", index=True)  # pendente, em_progresso, concluida, cancelada
    prioridade = Column(String(20), default="media")  # baixa, media, alta, urgente
    
    # Datas
    data_criacao = Column(DateTime, default=datetime.utcnow, index=True)
    prazo = Column(DateTime, nullable=True, index=True)
    data_conclusao = Column(DateTime, nullable=True)
    
    # Resultado
    resultado = Column(Text, nullable=True)
    notas = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ========================================
# GPS Tracking
# ========================================

class GPSPosition(Base):
    """Posições GPS em tempo real (recebidas via webhook)"""
    __tablename__ = "gps_positions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    
    # Veículo
    placa = Column(String(10), nullable=False, index=True)
    veiculo_id = Column(String(50), nullable=True)
    
    # Provider GPS
    provider = Column(String(50), nullable=False, index=True)  # sascar, autotrac, onixsat
    provider_vehicle_id = Column(String(100), nullable=True)
    
    # Posição
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    altitude = Column(Float, nullable=True)
    precisao_metros = Column(Float, nullable=True)
    
    # Velocidade e direção
    velocidade_kmh = Column(Float, nullable=True)
    direcao_graus = Column(Integer, nullable=True)  # 0-359
    
    # Status
    ignicao = Column(Boolean, nullable=True)
    em_movimento = Column(Boolean, nullable=True, index=True)
    
    # Endereço (se disponível)
    endereco_completo = Column(String(500), nullable=True)
    cidade = Column(String(100), nullable=True)
    estado = Column(String(2), nullable=True)
    
    # Sensores/Alertas
    alertas = Column(Text, nullable=True)  # JSON array
    odometro_km = Column(Float, nullable=True)
    horimetro_horas = Column(Float, nullable=True)
    
    # Datas
    data_gps = Column(DateTime, nullable=False, index=True)  # Data do GPS
    data_recebimento = Column(DateTime, default=datetime.utcnow, index=True)  # Data que recebemos
    
    # Metadados
    payload_original = Column(Text, nullable=True)  # JSON do payload original
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)


class Opportunity(Base):
    """Oportunidades de venda (CRM nativo)"""
    __tablename__ = "opportunities"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=False, index=True)
    
    nome = Column(String(255), nullable=False)
    descricao = Column(Text)
    valor_estimado = Column(Float, default=0)
    probabilidade = Column(Integer, default=0)
    
    sales_stage = Column(String(30), default=SalesStage.LEAD.value, index=True)
    data_prevista_fechamento = Column(DateTime, nullable=True)
    data_fechamento = Column(DateTime, nullable=True)
    
    responsavel_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    origem = Column(String(100))
    proximo_passo = Column(String(255))
    
    motivo_perda = Column(Text, nullable=True)
    concorrente = Column(String(200), nullable=True)
    
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    atualizado_em = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    cliente = relationship("Cliente", back_populates="oportunidades")
    responsavel = relationship("User", foreign_keys=[responsavel_id])
    historico_estagios = relationship("OpportunityStageHistory", back_populates="oportunidade", order_by="OpportunityStageHistory.data_mudanca.desc()")
    interacoes = relationship("CustomerInteraction", back_populates="oportunidade")


class OpportunityStageHistory(Base):
    """Histórico de mudanças de estágio de oportunidades (auditoria)"""
    __tablename__ = "opportunity_stage_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    oportunidade_id = Column(Integer, ForeignKey("opportunities.id"), nullable=False, index=True)
    
    estagio_anterior = Column(String(30), nullable=True)
    estagio_novo = Column(String(30), nullable=False)
    
    usuario_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    motivo = Column(Text, nullable=True)
    
    data_mudanca = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    oportunidade = relationship("Opportunity", back_populates="historico_estagios")
    usuario = relationship("User", foreign_keys=[usuario_id])


class CustomerInteraction(Base):
    """Registro de interações com clientes (calls, reuniões, follow-ups)"""
    __tablename__ = "customer_interactions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=False, index=True)
    oportunidade_id = Column(Integer, ForeignKey("opportunities.id"), nullable=True, index=True)
    
    tipo = Column(String(30), nullable=False, index=True)
    assunto = Column(String(255), nullable=False)
    descricao = Column(Text)
    
    responsavel_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    data_interacao = Column(DateTime, nullable=False, index=True)
    duracao_minutos = Column(Integer, nullable=True)
    
    resultado = Column(String(50), nullable=True)
    proxima_acao = Column(String(255), nullable=True)
    data_proxima_acao = Column(DateTime, nullable=True)
    
    criado_em = Column(DateTime, default=datetime.utcnow)
    atualizado_em = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    cliente = relationship("Cliente", back_populates="interacoes")
    oportunidade = relationship("Opportunity", back_populates="interacoes")
    responsavel = relationship("User", foreign_keys=[responsavel_id])


class TenantIntegration(Base):
    """Configurações de Integrações por Tenant"""
    __tablename__ = "tenant_integrations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    
    # Tipo de integração
    integration_type = Column(String(50), nullable=False, index=True)
    
    # Credenciais (criptografadas)
    api_key = Column(Text, nullable=True)
    api_secret = Column(Text, nullable=True)
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    
    # Configurações específicas (JSON)
    config = Column(Text, nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_valid = Column(Boolean, default=False)
    last_validation = Column(DateTime, nullable=True)
    validation_error = Column(Text, nullable=True)
    
    # Ambiente
    environment = Column(String(20), default="production")
    
    # Uso e limites
    request_count = Column(Integer, default=0)
    last_request = Column(DateTime, nullable=True)
    monthly_limit = Column(Integer, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Relationships
    tenant = relationship("Tenant", backref="integrations")
    creator = relationship("User", foreign_keys=[created_by])


class GPSRoute(Base):
    """Rotas GPS (histórico consolidado)"""
    __tablename__ = "gps_routes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    
    # Veículo e rota
    placa = Column(String(10), nullable=False, index=True)
    rota_nome = Column(String(200), nullable=True)
    
    # Origem/Destino
    origem_lat = Column(Float, nullable=True)
    origem_lng = Column(Float, nullable=True)
    origem_endereco = Column(String(500), nullable=True)
    
    destino_lat = Column(Float, nullable=True)
    destino_lng = Column(Float, nullable=True)
    destino_endereco = Column(String(500), nullable=True)
    
    # Estatísticas da rota
    distancia_total_km = Column(Float, nullable=True)
    duracao_minutos = Column(Integer, nullable=True)
    velocidade_media_kmh = Column(Float, nullable=True)
    velocidade_maxima_kmh = Column(Float, nullable=True)
    
    # Paradas
    total_paradas = Column(Integer, default=0)
    tempo_parado_minutos = Column(Integer, default=0)
    
    # Pontos da rota (JSON array de lat/lng)
    pontos_rota = Column(Text, nullable=True)  # JSON [{lat, lng, timestamp, velocidade}]
    
    # Provider
    provider = Column(String(50), nullable=False)
    
    # Datas
    data_inicio = Column(DateTime, nullable=False, index=True)
    data_fim = Column(DateTime, nullable=False, index=True)
    
    # Status
    status = Column(String(20), default="em_andamento")  # em_andamento, finalizada, cancelada
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ========================================
# Notificações
# ========================================

class TipoNotificacao(str, enum.Enum):
    """Tipos de notificação"""
    NOVO_LEAD = "novo_lead"
    LEAD_ATRIBUIDO = "lead_atribuido"
    LEAD_CONVERTIDO = "lead_convertido"
    NOVO_PEDIDO = "novo_pedido"
    PEDIDO_ATUALIZADO = "pedido_atualizado"
    ENTREGA_CONFIRMADA = "entrega_confirmada"
    ENTREGA_ATRASADA = "entrega_atrasada"
    NOVA_COTACAO = "nova_cotacao"
    COTACAO_APROVADA = "cotacao_aprovada"
    OCORRENCIA_CRIADA = "ocorrencia_criada"
    USUARIO_CRIADO = "usuario_criado"
    SISTEMA = "sistema"


class Notification(Base):
    """
    Modelo de Notificação
    Armazena notificações para usuários do sistema
    """
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Destinatário
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Tipo e conteúdo
    tipo = Column(Enum(TipoNotificacao), nullable=False, index=True)
    titulo = Column(String(255), nullable=False)
    mensagem = Column(Text, nullable=False)
    
    # Dados adicionais
    link = Column(String(500), nullable=True)
    entity_type = Column(String(50), nullable=True)
    entity_id = Column(Integer, nullable=True)
    
    # Metadata
    icon = Column(String(50), nullable=True)
    color = Column(String(20), nullable=True)
    
    # Status
    lida = Column(Boolean, default=False, nullable=False, index=True)
    lida_em = Column(DateTime, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relacionamentos
    user = relationship("User", back_populates="notifications")
