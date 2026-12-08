"""Testes da parte 2: grafos com pesos, Dijkstra com vetor e com heap."""

import heapq
import random
import tempfile
import unittest
from math import inf
from pathlib import Path

from fila_prioridade import EstimativasHeap, EstimativasVetor, criar_estimativas
from grafo import Grafo

# Grafo da figura 1 do enunciado, mas com a aresta 3-4 positiva (-9.5 -> 9.5).
ARESTAS = [(1, 2, 0.1), (2, 5, 0.2), (5, 3, 5.0), (3, 4, 9.5), (4, 5, 2.3), (1, 5, 1.0)]


def criar(representacao: str, arestas=ARESTAS, n: int = 5) -> Grafo:
    grafo = Grafo(n, representacao, ponderado=True)
    for u, v, w in arestas:
        grafo.adicionar_aresta(u, v, w)
    return grafo


def referencia(n: int, arestas, origem: int) -> list[float]:
    """Dijkstra simples com heapq (lazy deletion) para conferir os resultados."""
    adj = {v: [] for v in range(1, n + 1)}
    for u, v, w in arestas:
        adj[u].append((v, w))
        adj[v].append((u, w))
    dist = {v: inf for v in adj}
    dist[origem] = 0.0
    fila = [(0.0, origem)]
    while fila:
        d, u = heapq.heappop(fila)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(fila, (dist[v], v))
    return [dist[v] for v in range(1, n + 1)]


class TestEstimativas(unittest.TestCase):
    def test_extrai_em_ordem_crescente(self) -> None:
        for classe in (EstimativasVetor, EstimativasHeap):
            with self.subTest(classe=classe.__name__):
                e = classe(10)
                for v, d in [(3, 5.0), (1, 2.0), (7, 9.0), (4, 1.0)]:
                    e.atualizar(v, d)
                e.atualizar(7, 0.5)   # reduz a chave
                self.assertEqual(
                    [e.extrair_minimo() for _ in range(5)],
                    [(7, 0.5), (4, 1.0), (1, 2.0), (3, 5.0), None],
                )

    def test_heap_aleatorio_ordenado(self) -> None:
        rng = random.Random(1)
        e = EstimativasHeap(501)
        chaves = {v: rng.random() for v in range(1, 501)}
        for v, d in chaves.items():
            e.atualizar(v, d + 1.0)
        for v in rng.sample(range(1, 501), 200):
            chaves[v] = rng.random() * 0.5     # decrease-key
            e.atualizar(v, chaves[v])
        saida = [e.extrair_minimo()[1] for _ in range(500)]
        self.assertEqual(saida, sorted(saida))

    def test_fabrica_rejeita_nome_invalido(self) -> None:
        with self.assertRaises(ValueError):
            criar_estimativas("fibonacci", 5)


class TestGrafoPonderado(unittest.TestCase):
    def test_pesos_nas_duas_representacoes(self) -> None:
        for rep in ("lista", "matriz"):
            with self.subTest(rep=rep):
                g = criar(rep)
                self.assertEqual(g.peso(1, 2), 0.1)
                self.assertEqual(g.peso(2, 1), 0.1)
                self.assertIsNone(g.peso(1, 3))
                self.assertEqual(g.vizinhos_com_pesos(5),
                                 [(1, 1.0), (2, 0.2), (3, 5.0), (4, 2.3)])
                self.assertEqual(g.vizinhos(5), [1, 2, 3, 4])   # parte 1 intacta

    def test_aresta_paralela_fica_com_menor_peso(self) -> None:
        for rep in ("lista", "matriz"):
            g = criar(rep)
            g.adicionar_aresta(1, 2, 7.0)
            self.assertEqual(g.peso(1, 2), 0.1)
            g.adicionar_aresta(1, 2, 0.05)
            self.assertEqual(g.peso(2, 1), 0.05)

    def test_validacoes(self) -> None:
        g = Grafo(3, ponderado=True)
        with self.assertRaises(ValueError):
            g.adicionar_aresta(1, 2)
        with self.assertRaises(ValueError):
            g.adicionar_aresta(1, 2, float("nan"))
        with self.assertRaises(TypeError):
            g.adicionar_aresta(1, 2, "3")
        with self.assertRaises(ValueError):
            Grafo(3).adicionar_aresta(1, 2, 1.0)

    def test_leitura_de_arquivo(self) -> None:
        conteudo = "5\n1 2 0.1\n2 5 0.2\n5 3 5\n3 4 9.5\n4 5 2.3\n1 5 1\n5 1 0.9\n"
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "g.txt"
            caminho.write_text(conteudo, encoding="utf-8")
            for rep in ("lista", "matriz"):
                with self.subTest(rep=rep):
                    g = Grafo.de_arquivo(caminho, rep, ponderado=True)
                    self.assertEqual(g.numero_arestas, 6)
                    self.assertEqual(g.peso(1, 5), 0.9)      # duplicata: menor
                    self.assertEqual(g.vizinhos_com_pesos(5)[0], (1, 0.9))
            caminho.write_text("3\n1 2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "peso"):
                Grafo.de_arquivo(caminho, ponderado=True)
            caminho.write_text("3\n1 2 abc\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "número real"):
                Grafo.de_arquivo(caminho, ponderado=True)
            caminho.write_text("3\n1 2 inf\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "finito"):
                Grafo.de_arquivo(caminho, ponderado=True)

    def test_parte1_continua_rejeitando_terceira_coluna(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "g.txt"
            caminho.write_text("3\n1 2 0.5\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exatamente dois vértices"):
                Grafo.de_arquivo(caminho)


class TestDijkstra(unittest.TestCase):
    def test_exemplo_pequeno(self) -> None:
        # 1->2: 0.1 | 1->5: min(1, 0.1+0.2=0.3) | 1->3: 0.3+5 | 1->4: 0.3+2.3
        esperado = [0.0, 0.1, 5.3, 2.6, 0.3]
        for rep in ("lista", "matriz"):
            for est in ("vetor", "heap"):
                with self.subTest(rep=rep, est=est):
                    dist, pais = criar(rep).dijkstra(1, est)
                    for v, e in enumerate(esperado, start=1):
                        self.assertAlmostEqual(dist[v], e)
                    self.assertEqual(Grafo.reconstruir_caminho(pais, 1, 4), [1, 2, 5, 4])

    def test_caminho_minimo_e_inalcancavel(self) -> None:
        g = Grafo(4, ponderado=True)
        g.adicionar_aresta(1, 2, 1.5)
        g.adicionar_aresta(2, 3, 2.0)
        self.assertEqual(g.caminho_minimo(1, 3), (3.5, [1, 2, 3]))
        self.assertEqual(g.caminho_minimo(1, 1), (0.0, [1]))
        self.assertEqual(g.caminho_minimo(1, 4), (None, None))

    def test_pesos_zero(self) -> None:
        g = Grafo(3, ponderado=True)
        g.adicionar_aresta(1, 2, 0.0)
        g.adicionar_aresta(2, 3, 0.0)
        self.assertEqual(g.caminho_minimo(1, 3, "vetor"), (0.0, [1, 2, 3]))

    def test_peso_negativo_nao_suportado(self) -> None:
        arestas = [(1, 2, 0.1), (3, 4, -9.5)]
        for rep in ("lista", "matriz"):
            for est in ("vetor", "heap"):
                g = criar(rep, arestas)
                with self.assertRaisesRegex(NotImplementedError, "pesos negativos"):
                    g.dijkstra(1, est)

    def test_grafo_sem_pesos_usa_custo_um(self) -> None:
        g = Grafo(4)
        for u, v in [(1, 2), (2, 3), (3, 4), (1, 4)]:
            g.adicionar_aresta(u, v)
        self.assertEqual(g.caminho_minimo(1, 3)[0], 2.0)

    def test_aleatorios_conferem_com_referencia(self) -> None:
        rng = random.Random(7)
        for rodada in range(30):
            n = rng.randint(2, 40)
            arestas = [(rng.randint(1, n), rng.randint(1, n), round(rng.random() * 10, 3))
                       for _ in range(rng.randint(0, 120))]
            for rep in ("lista", "matriz"):
                g = criar(rep, arestas, n)
                origem = rng.randint(1, n)
                esperado = referencia(n, arestas, origem)
                for est in ("vetor", "heap"):
                    dist, pais = g.dijkstra(origem, est)
                    for v in range(1, n + 1):
                        self.assertAlmostEqual(dist[v], esperado[v - 1], msg=f"{rep}/{est}")
                        if dist[v] != inf and v != origem:   # árvore coerente
                            self.assertAlmostEqual(
                                dist[pais[v]] + g.peso(pais[v], v), dist[v])


if __name__ == "__main__":
    unittest.main()
