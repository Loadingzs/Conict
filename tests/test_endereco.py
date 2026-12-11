"""Autorização do endereço de pedidos com SQL real em SQLite isolado em memória."""

import copy
import sqlite3
import types
import unittest
from unittest.mock import patch

from test_carrinho import carregar_app_sem_banco


class CursorDeTeste:
    def __init__(self, banco):
        self.banco = banco
        self.cursor = banco.conexao.cursor()
        self.fechado = False

    def execute(self, sql, parametros=()):
        self.banco.consultas.append((sql, parametros))
        if self.banco.falhar_consulta and sql.lstrip().upper().startswith("SELECT"):
            raise sqlite3.OperationalError("Falha sintética de consulta")
        self.cursor.execute(sql.replace("%s", "?"), parametros)

    def fetchone(self):
        linha = self.cursor.fetchone()
        return dict(linha) if linha is not None else None

    def fetchall(self):
        return [dict(linha) for linha in self.cursor.fetchall()]

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def close(self):
        self.fechado = True
        self.cursor.close()


class BancoEmMemoria:
    def __init__(self):
        self.conexao = sqlite3.connect(":memory:")
        self.conexao.row_factory = sqlite3.Row
        self.conexao.executescript("""
            CREATE TABLE enderecos (
                id INTEGER PRIMARY KEY, cliente_id INTEGER, cep TEXT,
                logradouro TEXT, numero TEXT, complemento TEXT,
                bairro TEXT, cidade TEXT, estado TEXT
            );
            CREATE TABLE pedidos (
                id INTEGER PRIMARY KEY, cliente_id INTEGER,
                endereco_entrega_id INTEGER, status TEXT
            );
            CREATE TABLE pedido_itens (
                pedido_id INTEGER, produto_id INTEGER, quantidade INTEGER
            );
            CREATE TABLE estoque (produto_id INTEGER PRIMARY KEY, quantidade INTEGER);
            INSERT INTO pedidos VALUES (101, 10, NULL, 'pendente');
            INSERT INTO pedidos VALUES (202, 20, NULL, 'pendente');
            INSERT INTO pedido_itens VALUES (101, 1, 2), (202, 2, 5);
            INSERT INTO estoque VALUES (1, 50), (2, 80);
        """)
        self.consultas = []
        self.cursores = []
        self.commits = 0
        self.rollbacks = 0
        self.falhar_consulta = False

    def cursor(self, *_):
        cursor = CursorDeTeste(self)
        self.cursores.append(cursor)
        return cursor

    def commit(self):
        self.commits += 1
        self.conexao.commit()

    def rollback(self):
        self.rollbacks += 1
        self.conexao.rollback()

    def estado(self):
        return {
            tabela: [dict(linha) for linha in self.conexao.execute(
                "SELECT * FROM " + tabela + " ORDER BY rowid")]
            for tabela in ("enderecos", "pedidos", "pedido_itens", "estoque")
        }


class EnderecoPedidoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = carregar_app_sem_banco()

    def setUp(self):
        self.banco = BancoEmMemoria()
        self.addCleanup(self.banco.conexao.close)
        globais = self.app.view_functions["salvar_endereco_pagamento"].__globals__
        troca = patch.dict(globais, {"mysql": types.SimpleNamespace(connection=self.banco)})
        troca.start()
        self.addCleanup(troca.stop)
        self.client = self.app.test_client()
        self.carrinho = [{"id": 1, "nome": "Produto sintético", "quantidade": 2, "preco": 5.0}]
        with self.client.session_transaction() as sessao:
            sessao.update(loggedin=True, id=10, carrinho=copy.deepcopy(self.carrinho))
        self.antes = self.banco.estado()

    def enviar(self, pedido_id):
        dados = {"cep": "00000000", "logradouro": "Rua sintética", "numero": "1",
                 "complemento": "", "bairro": "Teste", "cidade": "Cidade de teste",
                 "estado": "SP"}
        if pedido_id is not None:
            dados["pedido_id"] = pedido_id
        return self.client.post("/salvar-endereco-pagamento", data=dados)

    def conferir_rejeicao(self, resposta):
        self.assertEqual(self.banco.estado(), self.antes)
        self.assertEqual(self.banco.commits, 0)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.headers["Location"].endswith("/meus-pedidos"))
        self.assertTrue(self.banco.cursores[-1].fechado)
        with self.client.session_transaction() as sessao:
            self.assertEqual(sessao["carrinho"], self.carrinho)
            self.assertIn(("danger", "Pedido não encontrado."), sessao["_flashes"])

    def test_pedido_de_outro_cliente_nao_altera_endereco_estoque_ou_carrinho(self):
        self.conferir_rejeicao(self.enviar("202"))

    def test_pedido_inexistente_nao_grava_endereco_orfao(self):
        self.conferir_rejeicao(self.enviar("999"))

    def test_pedido_ausente_nao_grava_nem_limpa_carrinho(self):
        self.conferir_rejeicao(self.enviar(None))

    def test_identificador_com_sql_nao_autoriza_pedido(self):
        self.conferir_rejeicao(self.enviar("101 OR 1=1"))

    def test_pedido_do_cliente_mantem_fluxo_valido_e_altera_somente_seus_itens(self):
        resposta = self.enviar("101")
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.headers["Location"].endswith("/pagamento/101"))
        depois = self.banco.estado()
        self.assertEqual(len(depois["enderecos"]), 1)
        self.assertEqual(depois["enderecos"][0]["cliente_id"], 10)
        self.assertEqual(depois["pedidos"][0]["endereco_entrega_id"],
                         depois["enderecos"][0]["id"])
        self.assertEqual(depois["pedidos"][1], self.antes["pedidos"][1])
        self.assertEqual(depois["estoque"], [{"produto_id": 1, "quantidade": 48},
                                            {"produto_id": 2, "quantidade": 80}])
        self.assertEqual(self.banco.commits, 1)
        self.assertEqual(self.banco.rollbacks, 0)
        self.assertTrue(self.banco.cursores[-1].fechado)
        with self.client.session_transaction() as sessao:
            self.assertEqual(sessao["carrinho"], [])

    def test_sem_sessao_redireciona_ao_login_sem_consultar_o_banco(self):
        with self.client.session_transaction() as sessao:
            sessao.clear()
        resposta = self.enviar("101")
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.headers["Location"].endswith("/login"))
        self.assertEqual(self.banco.consultas, [])
        self.assertEqual(self.banco.estado(), self.antes)

    def test_falha_na_consulta_de_autorizacao_faz_rollback_e_fecha_cursor(self):
        self.banco.falhar_consulta = True
        resposta = self.enviar("101")
        self.assertEqual(self.banco.estado(), self.antes)
        self.assertEqual(self.banco.commits, 0)
        self.assertEqual(self.banco.rollbacks, 1)
        self.assertTrue(self.banco.cursores[-1].fechado)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.headers["Location"].endswith("/endereco-pagamento/101"))
        with self.client.session_transaction() as sessao:
            self.assertEqual(sessao["carrinho"], self.carrinho)


if __name__ == "__main__":
    unittest.main()
