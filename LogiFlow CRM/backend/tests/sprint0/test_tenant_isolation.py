"""
Sprint 0.1 — Bateria de cruzamento multi-tenant.

Regra: logado como tenant A, NENHUM dado do tenant B pode ser lido,
alterado ou excluído. Bloqueio esperado = 403 ou 404 (e o dado de B
permanece intacto no banco).
"""
import pytest

BLOCKED = (403, 404)


def assert_blocked(resp):
    assert resp.status_code in BLOCKED, f"esperado 403/404, veio {resp.status_code}: {resp.text[:300]}"


# ------------------------------------------------------------------ clientes
class TestClientes:
    def test_lista_nao_contem_b(self, client, world):
        r = client.get("/api/v1/clientes/", headers=world["headersA"])
        assert r.status_code == 200
        assert "Cliente Secreto B" not in r.text
        assert "Cliente Secreto A" in r.text

    def test_detalhe_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/clientes/{world['B']['cliente'].id}", headers=world["headersA"])
        assert_blocked(r)

    def test_update_b_bloqueado_e_intacto(self, client, world, db):
        r = client.put(
            f"/api/v1/clientes/{world['B']['cliente'].id}",
            headers=world["headersA"],
            json={"razao_social": "INVADIDO"},
        )
        assert_blocked(r)
        db.expire_all()
        from models import Cliente

        assert db.query(Cliente).get(world["B"]["cliente"].id).razao_social == "Cliente Secreto B"

    def test_delete_b_bloqueado_e_intacto(self, client, world, db):
        r = client.delete(f"/api/v1/clientes/{world['B']['cliente'].id}", headers=world["headersA"])
        assert_blocked(r)
        db.expire_all()
        from models import Cliente

        assert db.query(Cliente).get(world["B"]["cliente"].id).ativo is True


# ------------------------------------------------------------------ cotacoes
class TestCotacoes:
    def test_lista_nao_contem_b(self, client, world):
        r = client.get("/api/v1/cotacoes", headers=world["headersA"])
        assert r.status_code == 200
        assert "COT-B-001" not in r.text

    def test_detalhe_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/cotacoes/{world['B']['cotacao'].id}", headers=world["headersA"])
        assert_blocked(r)

    def test_update_b_bloqueado(self, client, world):
        r = client.put(
            f"/api/v1/cotacoes/{world['B']['cotacao'].id}",
            headers=world["headersA"],
            json={"observacoes": "INVADIDO"},
        )
        assert_blocked(r)

    def test_aprovar_b_bloqueado(self, client, world):
        r = client.post(f"/api/v1/cotacoes/{world['B']['cotacao'].id}/aprovar", headers=world["headersA"], json={})
        assert_blocked(r)

    def test_delete_b_bloqueado(self, client, world):
        r = client.delete(f"/api/v1/cotacoes/{world['B']['cotacao'].id}", headers=world["headersA"])
        assert_blocked(r)


# ---------------------------------------------------------------- motoristas
class TestMotoristas:
    def test_lista_nao_contem_b(self, client, world):
        r = client.get("/api/v1/motoristas", headers=world["headersA"])
        assert r.status_code == 200
        assert "Motorista B" not in r.text

    def test_detalhe_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/motoristas/{world['B']['motorista'].id}", headers=world["headersA"])
        assert_blocked(r)

    def test_update_b_bloqueado_e_intacto(self, client, world, db):
        r = client.put(
            f"/api/v1/motoristas/{world['B']['motorista'].id}",
            headers=world["headersA"],
            json={"nome": "INVADIDO"},
        )
        assert_blocked(r)
        db.expire_all()
        from models import Motorista

        assert db.query(Motorista).get(world["B"]["motorista"].id).nome == "Motorista B"

    def test_delete_b_bloqueado(self, client, world):
        r = client.delete(f"/api/v1/motoristas/{world['B']['motorista'].id}", headers=world["headersA"])
        assert_blocked(r)


# ------------------------------------------------------------------ veiculos
class TestVeiculos:
    def test_lista_nao_contem_b(self, client, world):
        r = client.get("/api/v1/veiculos", headers=world["headersA"])
        assert r.status_code == 200
        assert "BBB-2002" not in r.text

    def test_detalhe_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/veiculos/{world['B']['veiculo'].id}", headers=world["headersA"])
        assert_blocked(r)

    def test_update_b_bloqueado_e_intacto(self, client, world, db):
        r = client.put(
            f"/api/v1/veiculos/{world['B']['veiculo'].id}",
            headers=world["headersA"],
            json={"modelo": "INVADIDO"},
        )
        assert_blocked(r)
        db.expire_all()
        from models import Veiculo

        assert db.query(Veiculo).get(world["B"]["veiculo"].id).modelo is None

    def test_delete_b_bloqueado_e_intacto(self, client, world, db):
        r = client.delete(f"/api/v1/veiculos/{world['B']['veiculo'].id}", headers=world["headersA"])
        assert_blocked(r)
        db.expire_all()
        from models import Veiculo

        assert db.query(Veiculo).get(world["B"]["veiculo"].id).status == "ativo"


# ------------------------------------------------------------------- pedidos
PEDIDO_PAYLOAD = {
    "cliente_id": "1",
    "cliente_nome": "Cliente Secreto A",
    "origem": {
        "cep": "01000-000", "logradouro": "Rua A", "numero": "1", "bairro": "Centro",
        "cidade": "São Paulo", "uf": "SP",
    },
    "destino": {
        "cep": "20000-000", "logradouro": "Rua B", "numero": "2", "bairro": "Centro",
        "cidade": "Rio de Janeiro", "uf": "RJ",
    },
    "itens": [{"descricao": "Caixa", "quantidade": 1, "peso_kg": 10.0}],
    "valor_frete": 100.0,
    "valor_total": 100.0,
}


class TestPedidos:
    def test_lista_db_nao_contem_b(self, client, world):
        r = client.get("/api/v1/pedidos", headers=world["headersA"])
        assert r.status_code == 200
        assert r.json()["pagination"]["total"] == 1  # só o pedido de A

    def test_criado_por_a_invisivel_para_b(self, client, world):
        r = client.post("/api/v1/pedidos", headers=world["headersA"], json=PEDIDO_PAYLOAD)
        assert r.status_code == 200, r.text[:300]
        pid = r.json()["data"]["id"]

        assert_blocked(client.get(f"/api/v1/pedidos/{pid}", headers=world["headersB"]))
        assert_blocked(client.put(f"/api/v1/pedidos/{pid}", headers=world["headersB"], json={"observacoes": "INVADIDO"}))
        assert_blocked(client.post(f"/api/v1/pedidos/{pid}/confirmar", headers=world["headersB"]))
        assert_blocked(client.post(f"/api/v1/pedidos/{pid}/cancelar", headers=world["headersB"], json={"motivo": "tentativa de invasao"}))
        # dono continua acessando
        assert client.get(f"/api/v1/pedidos/{pid}", headers=world["headersA"]).status_code == 200

    def test_em_andamento_nao_vaza(self, client, world):
        client.post("/api/v1/pedidos", headers=world["headersA"], json=PEDIDO_PAYLOAD)
        r = client.get("/api/v1/pedidos/em-andamento", headers=world["headersB"])
        assert r.status_code == 200
        assert r.json()["total"] == 0


# ------------------------------------------------------------------ entregas
class TestEntregas:
    def test_lista_nao_contem_b(self, client, world):
        r = client.get("/api/v1/entregas", headers=world["headersA"])
        assert r.status_code == 200
        assert "ENT-B-001" not in r.text
        assert r.json()["pagination"]["total"] == 1

    def test_detalhe_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/entregas/{world['B']['entrega'].id}", headers=world["headersA"])
        assert_blocked(r)

    def test_update_b_bloqueado_e_intacto(self, client, world, db):
        r = client.patch(
            f"/api/v1/entregas/{world['B']['entrega'].id}",
            headers=world["headersA"],
            json={"status": "entregue"},
        )
        assert_blocked(r)
        db.expire_all()
        from models import Entrega

        assert db.query(Entrega).get(world["B"]["entrega"].id).status == "em_transito"

    def test_delete_b_bloqueado_e_intacto(self, client, world, db):
        r = client.delete(f"/api/v1/entregas/{world['B']['entrega'].id}", headers=world["headersA"])
        assert_blocked(r)
        db.expire_all()
        from models import Entrega

        assert db.query(Entrega).get(world["B"]["entrega"].id) is not None

    def test_stats_so_do_tenant(self, client, world):
        r = client.get("/api/v1/entregas/stats", headers=world["headersA"])
        assert r.status_code == 200
        assert r.json()["total"] == 1


# --------------------------------------------------------------- ocorrencias
class TestOcorrencias:
    def _criar_como_a(self, client, world):
        r = client.post(
            "/api/v1/ocorrencias",
            headers=world["headersA"],
            json={
                "pedido_id": "ped-a",
                "tipo": "atraso",
                "titulo": "Atraso secreto A",
                "descricao": "Descricao detalhada da ocorrencia A",
            },
        )
        assert r.status_code == 200, r.text[:300]
        return r.json()["data"]["id"]

    def test_cruzamento_completo(self, client, world):
        oid = self._criar_como_a(client, world)
        r = client.get("/api/v1/ocorrencias", headers=world["headersB"])
        assert "Atraso secreto A" not in r.text
        assert_blocked(client.get(f"/api/v1/ocorrencias/{oid}", headers=world["headersB"]))
        assert_blocked(client.put(f"/api/v1/ocorrencias/{oid}", headers=world["headersB"], json={"titulo": "INVADIDO"}))
        assert_blocked(
            client.post(
                f"/api/v1/ocorrencias/{oid}/resolver",
                headers=world["headersB"],
                json={"resolucao": "tentativa de invasao"},
            )
        )
        assert client.get(f"/api/v1/ocorrencias/{oid}", headers=world["headersA"]).status_code == 200


# -------------------------------------------------------------------- fiscal
class TestFiscal:
    def test_configuracao_e_do_proprio_tenant(self, client, world):
        r = client.get("/api/v1/fiscal/configuracao", headers=world["headersA"])
        assert r.status_code == 200
        # to_dict() nao expoe o token Focus (correto); isolamento provado pelo emitente
        assert "0001-0A" in r.text
        assert "0001-0B" not in r.text
        assert "TOKEN-SECRETO-B" not in r.text

    def test_lista_cte_nao_contem_b(self, client, world):
        r = client.get("/api/v1/fiscal/cte", headers=world["headersA"])
        assert r.status_code == 200
        assert r.json()["total"] == 1


# ------------------------------------------------------- credenciais (tenant)
class TestTenantCredentials:
    def test_lista_so_do_tenant(self, client, world):
        r = client.get("/api/v1/tenant-credentials/credentials", headers=world["headersA"])
        assert r.status_code == 200
        assert len(r.json()["credentials"]) == 1

    def test_update_b_bloqueado(self, client, world):
        r = client.put(
            f"/api/v1/tenant-credentials/credentials/{world['B']['credencial'].id}",
            headers=world["headersA"],
            json={"credentials": {"app_key": "INVADIDO"}},
        )
        assert_blocked(r)

    def test_delete_b_bloqueado(self, client, world):
        r = client.delete(
            f"/api/v1/tenant-credentials/credentials/{world['B']['credencial'].id}",
            headers=world["headersA"],
        )
        assert_blocked(r)


# ------------------------------------------------------------------ usuarios
class TestUsuarios:
    def test_lista_admin_so_do_tenant(self, client, world):
        r = client.get("/api/v1/auth/usuarios", headers=world["headersA"])
        assert r.status_code == 200
        assert "admin@a.test" in r.text
        assert "operador@b.test" not in r.text
        assert "admin@b.test" not in r.text

    def test_alterar_status_b_bloqueado(self, client, world, db):
        r = client.patch(
            f"/api/v1/auth/usuarios/{world['userB'].id}/status?status_novo=inativo",
            headers=world["headersA"],
        )
        assert_blocked(r)
        db.expire_all()
        from models import User

        assert db.query(User).get(world["userB"].id).status == "ativo"

    def test_excluir_b_bloqueado(self, client, world):
        r = client.delete(f"/api/v1/auth/usuarios/{world['userB'].id}", headers=world["headersA"])
        assert_blocked(r)


# ------------------------------------------------------- tenants info / usage
class TestTenantsInfo:
    def test_info_de_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/api/tenants/{world['B']['tenant'].id}/info", headers=world["headersA"])
        assert_blocked(r)

    def test_usage_de_b_bloqueado(self, client, world):
        r = client.get(f"/api/v1/api/tenants/{world['B']['tenant'].id}/usage", headers=world["headersA"])
        assert_blocked(r)

    def test_info_proprio_ok(self, client, world):
        r = client.get(f"/api/v1/api/tenants/{world['A']['tenant'].id}/info", headers=world["headersA"])
        assert r.status_code == 200


# ------------------------------------------------- financeiro (billing subs)
class TestBillingIsolation:
    def test_subscription_de_b_bloqueado(self, client, world):
        r = client.get(
            f"/api/v1/billing/subscriptions/{world['B']['tenant'].id}",
            headers=world["headersA"],
        )
        assert_blocked(r)

    def test_cancelar_subscription_b_bloqueado(self, client, world, db):
        r = client.post(
            f"/api/v1/billing/subscriptions/{world['B']['subscription'].id}/cancel",
            headers=world["headersA"],
        )
        assert_blocked(r)
        db.expire_all()
        from models import Subscription

        assert db.query(Subscription).get(world["B"]["subscription"].id).status == "active"

    def test_upgrade_subscription_b_bloqueado(self, client, world):
        r = client.post(
            f"/api/v1/billing/subscriptions/{world['B']['subscription'].id}/upgrade?new_plan=enterprise",
            headers=world["headersA"],
        )
        assert_blocked(r)
