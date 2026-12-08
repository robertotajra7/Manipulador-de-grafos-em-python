"""Estruturas que guardam as estimativas de distância do algoritmo de Dijkstra.

O Dijkstra só precisa de duas operações sobre as estimativas:

* ``atualizar(vertice, distancia)``: registra (ou reduz) a estimativa de um vértice;
* ``extrair_minimo()``: remove e devolve o vértice com a menor estimativa.

Tudo o que muda entre "Dijkstra com vetor" e "Dijkstra com heap" está nessas
duas operações. Por isso o algoritmo é escrito UMA vez (``Grafo.dijkstra``) e
recebe uma das implementações abaixo, escolhida pelo nome (``"vetor"`` ou ``"heap"``).
"""

from abc import ABC, abstractmethod
from array import array
from math import inf


class EstimativasDistancia(ABC):
    """Interface comum: estimativas de distância + extração do mínimo."""

    @abstractmethod
    def atualizar(self, vertice: int, distancia: float) -> None:
        """Insere o vértice ou REDUZ sua estimativa para ``distancia``.

        Quem chama garante que ``distancia`` é menor que a estimativa atual
        (o Dijkstra só chama quando o relaxamento melhora a distância).
        """

    @abstractmethod
    def extrair_minimo(self) -> tuple[int, float] | None:
        """Remove e devolve ``(vertice, distancia)`` de menor estimativa.

        Devolve ``None`` quando não há mais vértices com estimativa finita.
        """


class EstimativasVetor(EstimativasDistancia):
    """Um vetor indexado pelo vértice; extrair o mínimo varre o vetor inteiro.

    - ``atualizar``: O(1) (escreve na posição do vértice);
    - ``extrair_minimo``: O(V) (varredura completa; ``min`` e ``index`` rodam em C);
    - total do Dijkstra: O(V² + E).

    Um vértice já extraído volta a ``inf`` no vetor, então não é escolhido de novo.
    """

    def __init__(self, tamanho: int) -> None:
        self._estimativas = array("d", [inf]) * tamanho

    def atualizar(self, vertice: int, distancia: float) -> None:
        self._estimativas[vertice] = distancia

    def extrair_minimo(self) -> tuple[int, float] | None:
        estimativas = self._estimativas
        menor = min(estimativas)
        if menor == inf:
            return None
        vertice = estimativas.index(menor)
        estimativas[vertice] = inf
        return vertice, menor


class EstimativasHeap(EstimativasDistancia):
    """Heap binário de mínimo COM índice de posições (decrease-key eficiente).

    Um ``heapq`` comum não consegue reduzir a chave de um elemento que já está
    no heap. Aqui, o vetor ``_posicao`` guarda onde cada vértice está no heap;
    assim, reduzir a chave é só "subir" o elemento a partir da posição dele.

    - ``atualizar``: O(log V);
    - ``extrair_minimo``: O(log V);
    - total do Dijkstra: O((V + E) log V).
    """

    def __init__(self, tamanho: int) -> None:
        self._chave = array("d", [inf]) * tamanho      # estimativa de cada vértice
        self._posicao = array("q", [-1]) * tamanho     # posição no heap (-1 = fora)
        self._heap = array("q")                        # vértices organizados como heap

    def atualizar(self, vertice: int, distancia: float) -> None:
        posicao = self._posicao[vertice]
        if posicao == -1:                              # primeira vez: insere no fim
            self._heap.append(vertice)
            posicao = len(self._heap) - 1
            self._posicao[vertice] = posicao
            self._chave[vertice] = distancia
            self._subir(posicao)
        elif distancia < self._chave[vertice]:         # decrease-key
            self._chave[vertice] = distancia
            self._subir(posicao)

    def extrair_minimo(self) -> tuple[int, float] | None:
        heap = self._heap
        if not heap:
            return None
        topo = heap[0]
        distancia = self._chave[topo]
        ultimo = heap.pop()                            # remove o último elemento
        self._posicao[topo] = -1
        if heap:                                       # coloca o último na raiz e desce
            heap[0] = ultimo
            self._posicao[ultimo] = 0
            self._descer(0)
        return topo, distancia

    def _subir(self, indice: int) -> None:
        heap, posicao, chave = self._heap, self._posicao, self._chave
        vertice = heap[indice]
        valor = chave[vertice]
        while indice > 0:
            pai = (indice - 1) >> 1
            vertice_pai = heap[pai]
            if chave[vertice_pai] <= valor:
                break
            heap[indice] = vertice_pai                 # desce o pai
            posicao[vertice_pai] = indice
            indice = pai
        heap[indice] = vertice
        posicao[vertice] = indice

    def _descer(self, indice: int) -> None:
        heap, posicao, chave = self._heap, self._posicao, self._chave
        tamanho = len(heap)
        vertice = heap[indice]
        valor = chave[vertice]
        while True:
            filho = 2 * indice + 1
            if filho >= tamanho:
                break
            if filho + 1 < tamanho and chave[heap[filho + 1]] < chave[heap[filho]]:
                filho += 1                             # escolhe o menor dos dois filhos
            vertice_filho = heap[filho]
            if chave[vertice_filho] >= valor:
                break
            heap[indice] = vertice_filho               # sobe o filho
            posicao[vertice_filho] = indice
            indice = filho
        heap[indice] = vertice
        posicao[vertice] = indice


ESTRUTURAS = {"vetor": EstimativasVetor, "heap": EstimativasHeap}


def criar_estimativas(estrutura: str, tamanho: int) -> EstimativasDistancia:
    """Fábrica: devolve a estrutura de estimativas pedida (``"vetor"`` ou ``"heap"``)."""
    try:
        return ESTRUTURAS[estrutura](tamanho)
    except KeyError:
        raise ValueError('A estrutura deve ser "vetor" ou "heap".') from None
