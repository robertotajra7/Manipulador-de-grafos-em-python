"""Testes da parte 3: 2-colorabilidade e menor cor disponível."""

import itertools
import unittest

from grafo import Grafo


def criar(n, arestas, representacao="lista"):
    grafo = Grafo(n, representacao)
    for u, v in arestas:
        grafo.adicionar_aresta(u, v)
    return grafo


class TestDoisColorivel(unittest.TestCase):
    def test_casos_conhecidos(self) -> None:
        casos = [
            (4, [(1, 2), (2, 3), (3, 4), (4, 1)], True),    # ciclo par
            (3, [(1, 2), (2, 3), (3, 1)], False),           # triângulo
            (5, [(1, 2), (2, 3), (3, 4), (4, 5), (5, 1)], False),  # ciclo ímpar
            (6, [(1, 2), (3, 4), (4, 5), (5, 3)], False),   # 2ª componente com ciclo ímpar
            (6, [(1, 2), (3, 4), (4, 5)], True),            # várias componentes
            (3, [], True),                                  # sem arestas
            (1, [], True),
            (2, [(1, 1)], False),                           # laço
        ]
        for rep in ("lista", "matriz"):
            for n, arestas, esperado in casos:
                with self.subTest(rep=rep, arestas=arestas):
                    self.assertEqual(criar(n, arestas, rep).eh_2_colorivel(), esperado)

    def test_confere_com_forca_bruta(self) -> None:
        n = 5
        pares = list(itertools.combinations(range(1, n + 1), 2))
        for mascara in range(1 << len(pares)):
            arestas = [p for i, p in enumerate(pares) if mascara >> i & 1]
            bruta = any(
                all(cores[u - 1] != cores[v - 1] for u, v in arestas)
                for cores in itertools.product((0, 1), repeat=n)
            )
            self.assertEqual(criar(n, arestas).eh_2_colorivel(), bruta, arestas)


class TestMenorCor(unittest.TestCase):
    def setUp(self) -> None:
        # Estrela com centro 1 e folhas 2..5
        self.grafo = criar(5, [(1, 2), (1, 3), (1, 4), (1, 5)])

    def test_sem_vizinhos_coloridos(self) -> None:
        self.assertEqual(self.grafo.menor_cor_disponivel(1, {}), 1)

    def test_preenche_lacuna(self) -> None:
        self.assertEqual(self.grafo.menor_cor_disponivel(1, {2: 1, 3: 3}), 2)

    def test_todas_usadas(self) -> None:
        self.assertEqual(self.grafo.menor_cor_disponivel(1, {2: 1, 3: 2, 4: 3, 5: 4}), 5)

    def test_ignora_nao_vizinhos_e_nao_coloridos(self) -> None:
        g = criar(4, [(1, 2), (3, 4)])
        self.assertEqual(g.menor_cor_disponivel(1, {3: 1, 4: 2, 2: 0}), 1)

    def test_nao_considera_a_propria_cor_do_vertice(self) -> None:
        self.assertEqual(self.grafo.menor_cor_disponivel(2, {2: 1, 1: 2}), 1)

    def test_matriz_e_validacao(self) -> None:
        g = criar(5, [(1, 2), (1, 3)], "matriz")
        self.assertEqual(g.menor_cor_disponivel(1, {2: 1, 3: 2}), 3)
        with self.assertRaises(ValueError):
            g.menor_cor_disponivel(9, {})


if __name__ == "__main__":
    unittest.main()
