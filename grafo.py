"""Biblioteca para grafos não direcionados, com foco em entradas grandes.

A representação pode ser lista de adjacência ou matriz. A leitura do arquivo
é feita linha a linha; a BFS possui uma versão compacta para evitar criar um
dicionário com milhões de objetos em grafos grandes.
"""

from array import array
from bisect import bisect_left
from collections import deque
from math import inf, isfinite
from pathlib import Path
import struct
import sys
from typing import Iterable

from fila_prioridade import criar_estimativas


class Grafo:
    """Armazena um grafo não direcionado por lista ou matriz de adjacência.

    Os vértices são rotulados de 1 até ``numero_vertices``.
    ``representacao`` deve ser ``"lista"`` ou ``"matriz"``.

    Parte 2: com ``ponderado=True`` cada aresta carrega um peso real (float).
    Os pesos ficam em estruturas PARALELAS às de adjacência (``pesos[u][i]`` é o
    peso da aresta ``u -- adjacencia[u][i]``; ``matriz_pesos[u][v]`` é o peso de
    ``u -- v``). Assim, toda a parte 1 (vizinhos, graus, BFS) continua igual.
    Arestas paralelas são fundidas mantendo o MENOR peso (para caminhos mínimos
    só a mais barata importa).

    Nota: a matriz usa linhas ``bytearray`` (um byte por posição), em vez de
    listas de referências Python. Continua sendo uma matriz de adjacência, mas
    economiza bastante memória. Uma matriz quadrada ainda exige O(V²) bytes.
    """

    def __init__(
        self, numero_vertices: int, representacao: str = "lista",
        ponderado: bool = False,
    ) -> None:
        if not isinstance(numero_vertices, int) or isinstance(numero_vertices, bool):
            raise TypeError("O número de vértices deve ser um inteiro.")
        if numero_vertices < 1:
            raise ValueError("O grafo deve ter pelo menos um vértice.")
        if representacao not in ("lista", "matriz"):
            raise ValueError('A representação deve ser "lista" ou "matriz".')

        if not isinstance(ponderado, bool):
            raise TypeError("O parâmetro 'ponderado' deve ser booleano.")

        self.numero_vertices = numero_vertices
        self.representacao = representacao
        self.ponderado = ponderado
        # Dijkstra só vale sem pesos negativos; o flag é atualizado a cada aresta.
        self.tem_peso_negativo = False
        self.pesos: list[array] | None = None
        self.matriz_pesos: list[array] | None = None

        if representacao == "lista":
            self.adjacencia: list[list[int]] | None = [
                [] for _ in range(numero_vertices + 1)
            ]
            self.matriz_adjacencia: list[bytearray] | None = None
            if ponderado:
                self.pesos = [array("d") for _ in range(numero_vertices + 1)]
        else:
            estimativa = self.estimar_memoria_matriz_bytes(numero_vertices, ponderado)
            disponivel = self.memoria_disponivel_bytes()
            # Limite absoluto evita tentar alocações enormes mesmo em máquinas
            # com muita RAM. Também preservamos pelo menos metade da memória
            # atualmente disponível. A checagem ocorre antes de criar as linhas.
            limite_absoluto = 4_000_000_000  # 4 GB decimais
            limite_disponivel = (
                int(disponivel * 0.50) if disponivel is not None else 512_000_000
            )
            limite_seguro = min(limite_absoluto, limite_disponivel)
            if estimativa > limite_seguro:
                texto_disponivel = (
                    f"memória atualmente disponível: {disponivel / 1_000_000:.1f} MB. "
                    if disponivel is not None
                    else "memória disponível não pôde ser consultada. "
                )
                raise MemoryError(
                    "A matriz de adjacência foi recusada para evitar falta de memória. "
                    f"Estimativa da matriz: {estimativa / 1_000_000:.1f} MB; "
                    f"limite seguro calculado: {limite_seguro / 1_000_000:.1f} MB; "
                    f"{texto_disponivel}Use a lista de adjacência para este grafo."
                )
            linhas = numero_vertices + 1  # posição zero fica sem uso
            self.adjacencia = None
            self.matriz_adjacencia = [bytearray(linhas) for _ in range(linhas)]
            if ponderado:
                # 8 bytes por célula; a existência da aresta continua na matriz
                # de bytes, então 0.0 aqui não é confundido com "sem aresta".
                self.matriz_pesos = [
                    array("d", bytes(8 * linhas)) for _ in range(linhas)
                ]

    @staticmethod
    def estimar_memoria_matriz_bytes(
        numero_vertices: int, ponderado: bool = False
    ) -> int:
        """Estima os bytes da matriz de bytearrays, incluindo overhead das linhas.

        Com ``ponderado=True`` soma também a matriz de pesos (8 bytes por célula).

        A estimativa não inclui o interpretador, as estruturas auxiliares, nem
        a memória necessária para executar outros algoritmos.
        """
        if not isinstance(numero_vertices, int) or isinstance(numero_vertices, bool):
            raise TypeError("O número de vértices deve ser um inteiro.")
        if numero_vertices < 1:
            raise ValueError("O grafo deve ter pelo menos um vértice.")
        linhas = numero_vertices + 1
        ponteiro = struct.calcsize("P")
        overhead_lista = sys.getsizeof([])
        overhead_bytearray = sys.getsizeof(bytearray())
        total = (
            overhead_lista + linhas * ponteiro
            + linhas * (overhead_bytearray + linhas)
        )
        if ponderado:
            overhead_array = sys.getsizeof(array("d"))
            total += overhead_lista + linhas * ponteiro
            total += linhas * (overhead_array + 8 * linhas)
        return total

    @staticmethod
    def memoria_disponivel_bytes() -> int | None:
        """Lê MemAvailable e retorna None se a informação não existir."""
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as arquivo:
                for linha in arquivo:
                    if linha.startswith("MemAvailable:"):
                        kib = int(linha.split()[1])
                        return kib * 1024
        except (OSError, ValueError, IndexError):
            return None
        return None

    @classmethod
    def de_arquivo(
        cls, caminho: str | Path, representacao: str = "lista",
        ponderado: bool = False,
    ) -> "Grafo":
        """Lê o grafo linha a linha para evitar manter o arquivo inteiro na RAM.

        A primeira linha útil contém apenas o número de vértices. Cada linha
        útil restante contém dois inteiros que representam uma aresta. Linhas
        em branco e linhas iniciadas por ``#`` são ignoradas. Arestas repetidas
        são eliminadas e laços são contabilizados corretamente.

        Com ``ponderado=True`` cada aresta tem uma terceira coluna: o peso real
        (``u v peso``). Arestas repetidas ficam com o menor peso.
        """
        caminho = Path(caminho)
        grafo: Grafo | None = None

        try:
            with caminho.open("r", encoding="utf-8") as arquivo:
                for numero_linha, conteudo in enumerate(arquivo, start=1):
                    conteudo = conteudo.strip()
                    if not conteudo or conteudo.startswith("#"):
                        continue

                    if grafo is None:
                        partes = conteudo.split()
                        if len(partes) != 1:
                            raise ValueError(
                                f"Linha {numero_linha}: informe somente o número de vértices."
                            )
                        try:
                            numero_vertices = int(partes[0])
                        except ValueError as erro:
                            raise ValueError(
                                f"Linha {numero_linha}: número de vértices inválido."
                            ) from erro
                        grafo = cls(numero_vertices, representacao=representacao, ponderado=ponderado)
                        continue

                    partes = conteudo.split()
                    if ponderado:
                        if len(partes) != 3:
                            raise ValueError(
                                f"Linha {numero_linha}: cada aresta deve conter dois "
                                "vértices e um peso (u v peso)."
                            )
                    elif len(partes) != 2:
                        raise ValueError(
                            f"Linha {numero_linha}: cada aresta deve conter exatamente dois vértices."
                        )
                    try:
                        u, v = int(partes[0]), int(partes[1])
                    except ValueError as erro:
                        raise ValueError(
                            f"Linha {numero_linha}: os vértices da aresta devem ser inteiros."
                        ) from erro
                    peso = 1.0
                    if ponderado:
                        try:
                            peso = float(partes[2])
                        except ValueError as erro:
                            raise ValueError(
                                f"Linha {numero_linha}: o peso da aresta deve ser um número real."
                            ) from erro
                        if not isfinite(peso):
                            raise ValueError(
                                f"Linha {numero_linha}: o peso da aresta deve ser finito."
                            )
                        if peso < 0:
                            grafo.tem_peso_negativo = True

                    if not (1 <= u <= grafo.numero_vertices):
                        raise ValueError(
                            f"Linha {numero_linha}: vértice {u} fora do intervalo "
                            f"1..{grafo.numero_vertices}."
                        )
                    if not (1 <= v <= grafo.numero_vertices):
                        raise ValueError(
                            f"Linha {numero_linha}: vértice {v} fora do intervalo "
                            f"1..{grafo.numero_vertices}."
                        )

                    if representacao == "lista":
                        # Inserção O(1) amortizado. Ordenação e remoção de
                        # duplicatas são feitas uma única vez após a leitura.
                        grafo.adjacencia[u].append(v)
                        if ponderado:
                            grafo.pesos[u].append(peso)
                        if u != v:
                            grafo.adjacencia[v].append(u)
                            if ponderado:
                                grafo.pesos[v].append(peso)
                    elif ponderado:
                        grafo._inserir_na_matriz(u, v, peso)
                    else:
                        grafo.matriz_adjacencia[u][v] = 1
                        grafo.matriz_adjacencia[v][u] = 1
        except OSError as erro:
            raise OSError(
                f"Não foi possível ler o arquivo '{caminho}': {erro.strerror or erro}."
            ) from erro

        if grafo is None:
            raise ValueError("O arquivo de entrada está vazio.")

        if representacao == "lista" and ponderado:
            grafo._ordenar_e_fundir_paralelas()
        elif representacao == "lista":
            # Classifica e deduplica in-place, sem criar uma segunda lista do
            # mesmo tamanho (importante para arquivos com dezenas de milhões
            # de arestas).
            for vertice in range(1, grafo.numero_vertices + 1):
                vizinhos = grafo.adjacencia[vertice]
                if len(vizinhos) < 2:
                    continue
                vizinhos.sort()
                escrita = 1
                for leitura in range(1, len(vizinhos)):
                    if vizinhos[leitura] != vizinhos[escrita - 1]:
                        vizinhos[escrita] = vizinhos[leitura]
                        escrita += 1
                del vizinhos[escrita:]

        return grafo

    def _ordenar_e_fundir_paralelas(self) -> None:
        """Ordena cada lista de vizinhos mantendo os pesos alinhados.

        Arestas repetidas viram uma só, com o menor peso. Só é chamado depois
        da leitura do arquivo (lista ponderada).
        """
        for vertice in range(1, self.numero_vertices + 1):
            vizinhos = self.adjacencia[vertice]
            pesos = self.pesos[vertice]
            if len(vizinhos) < 2:
                continue
            # Ordena os ÍNDICES pelo vizinho; os pesos acompanham pelo índice.
            ordem = sorted(range(len(vizinhos)), key=vizinhos.__getitem__)
            novos_vizinhos: list[int] = []
            novos_pesos = array("d")
            for i in ordem:
                if novos_vizinhos and novos_vizinhos[-1] == vizinhos[i]:
                    if pesos[i] < novos_pesos[-1]:       # duplicata: fica a menor
                        novos_pesos[-1] = pesos[i]
                else:
                    novos_vizinhos.append(vizinhos[i])
                    novos_pesos.append(pesos[i])
            self.adjacencia[vertice] = novos_vizinhos
            self.pesos[vertice] = novos_pesos

    def _inserir_na_matriz(self, u: int, v: int, peso: float) -> None:
        """Grava a aresta (u, v) e o peso na matriz, mantendo o menor peso."""
        existe = self.matriz_adjacencia[u][v]
        if not existe or peso < self.matriz_pesos[u][v]:
            self.matriz_pesos[u][v] = peso
            self.matriz_pesos[v][u] = peso
        self.matriz_adjacencia[u][v] = 1
        self.matriz_adjacencia[v][u] = 1

    @staticmethod
    def _validar_peso(peso: float) -> float:
        if isinstance(peso, bool) or not isinstance(peso, (int, float)):
            raise TypeError("O peso da aresta deve ser um número real.")
        peso = float(peso)
        if not isfinite(peso):
            raise ValueError("O peso da aresta deve ser finito.")
        return peso

    def _validar_vertice(self, vertice: int) -> None:
        if not isinstance(vertice, int) or isinstance(vertice, bool):
            raise TypeError("O rótulo do vértice deve ser um inteiro.")
        if not 1 <= vertice <= self.numero_vertices:
            raise ValueError(
                f"Vértice inválido: {vertice}. Use um valor entre 1 e "
                f"{self.numero_vertices}."
            )

    def adicionar_aresta(self, u: int, v: int, peso: float | None = None) -> None:
        """Adiciona uma aresta não direcionada, sem duplicar a mesma conexão.

        Em grafo ponderado o ``peso`` é obrigatório; em grafo sem pesos, proibido.
        Se a aresta já existe, o peso fica sendo o menor entre o antigo e o novo.
        """
        self._validar_vertice(u)
        self._validar_vertice(v)
        if self.ponderado:
            if peso is None:
                raise ValueError("Grafo ponderado: informe o peso da aresta.")
            peso = self._validar_peso(peso)
            if peso < 0:
                self.tem_peso_negativo = True
        elif peso is not None:
            raise ValueError("Grafo sem pesos: crie-o com ponderado=True para usar pesos.")

        if self.representacao == "lista":
            self._inserir_na_lista(u, v, peso)
            if u != v:
                self._inserir_na_lista(v, u, peso)
        elif self.ponderado:
            self._inserir_na_matriz(u, v, peso)
        else:
            self.matriz_adjacencia[u][v] = 1
            self.matriz_adjacencia[v][u] = 1

    def _inserir_na_lista(self, de: int, para: int, peso: float | None) -> None:
        """Insere ``para`` na lista ordenada de ``de`` (e o peso, se ponderado)."""
        vizinhos = self.adjacencia[de]
        posicao = bisect_left(vizinhos, para)
        if posicao < len(vizinhos) and vizinhos[posicao] == para:
            if self.ponderado and peso < self.pesos[de][posicao]:
                self.pesos[de][posicao] = peso
        else:
            vizinhos.insert(posicao, para)
            if self.ponderado:
                self.pesos[de].insert(posicao, peso)

    def peso(self, u: int, v: int) -> float | None:
        """Peso da aresta u--v, ou None se ela não existe (1.0 em grafo sem pesos)."""
        self._validar_vertice(u)
        self._validar_vertice(v)
        if self.representacao == "lista":
            vizinhos = self.adjacencia[u]
            posicao = bisect_left(vizinhos, v)
            if posicao == len(vizinhos) or vizinhos[posicao] != v:
                return None
            return self.pesos[u][posicao] if self.ponderado else 1.0
        if not self.matriz_adjacencia[u][v]:
            return None
        return self.matriz_pesos[u][v] if self.ponderado else 1.0

    def _iter_arestas(self, vertice: int) -> Iterable[tuple[int, float]]:
        """Itera pares (vizinho, peso) sem copiar listas (1.0 se não ponderado)."""
        if self.representacao == "lista":
            if self.ponderado:
                return zip(self.adjacencia[vertice], self.pesos[vertice])
            return ((vizinho, 1.0) for vizinho in self.adjacencia[vertice])
        if self.ponderado:
            linha = self.matriz_pesos[vertice]
            return ((vizinho, linha[vizinho])
                    for vizinho in self._iterar_vizinhos_matriz(vertice))
        return ((vizinho, 1.0) for vizinho in self._iterar_vizinhos_matriz(vertice))

    def vizinhos_com_pesos(self, vertice: int) -> list[tuple[int, float]]:
        """Lista de (vizinho, peso) em ordem crescente de vizinho."""
        self._validar_vertice(vertice)
        return list(self._iter_arestas(vertice))

    def _iterar_vizinhos_matriz(self, vertice: int) -> Iterable[int]:
        """Itera apenas sobre células verdadeiras usando busca em C do bytearray."""
        linha = self.matriz_adjacencia[vertice]
        indice = linha.find(b"\x01", 1)
        while indice != -1:
            yield indice
            indice = linha.find(b"\x01", indice + 1)

    def _iter_vizinhos(self, vertice: int) -> Iterable[int]:
        """Visão interna sem copiar a lista de vizinhos."""
        if self.representacao == "lista":
            return self.adjacencia[vertice]
        return self._iterar_vizinhos_matriz(vertice)

    def vizinhos(self, vertice: int) -> list[int]:
        """Retorna uma nova lista com os vizinhos em ordem crescente."""
        self._validar_vertice(vertice)
        return list(self._iter_vizinhos(vertice))

    def grau(self, vertice: int) -> int:
        """Retorna o grau do vértice; cada laço contribui duas unidades."""
        self._validar_vertice(vertice)
        if self.representacao == "lista":
            vizinhos = self.adjacencia[vertice]
            indice = bisect_left(vizinhos, vertice)
            tem_laco = indice < len(vizinhos) and vizinhos[indice] == vertice
            return len(vizinhos) + int(tem_laco)

        linha = self.matriz_adjacencia[vertice]
        grau = sum(linha[1:])
        if linha[vertice]:
            grau += 1
        return grau

    def graus(self) -> dict[int, int]:
        """Retorna o grau de cada vértice. Em grafos enormes, prefira estatisticas()."""
        return {vertice: self.grau(vertice) for vertice in range(1, self.numero_vertices + 1)}

    @property
    def numero_arestas(self) -> int:
        """Retorna a quantidade de arestas não direcionadas, sem duplicações."""
        soma_graus = 0
        for vertice in range(1, self.numero_vertices + 1):
            soma_graus += self.grau(vertice)
        return soma_graus // 2

    def estatisticas(self) -> dict[str, int | float]:
        """Calcula estatísticas sem criar um dicionário de graus por vértice."""
        grau_minimo: int | None = None
        grau_maximo = 0
        soma_graus = 0
        for vertice in range(1, self.numero_vertices + 1):
            grau = self.grau(vertice)
            if grau_minimo is None or grau < grau_minimo:
                grau_minimo = grau
            if grau > grau_maximo:
                grau_maximo = grau
            soma_graus += grau
        return {
            "numero_vertices": self.numero_vertices,
            "numero_arestas": soma_graus // 2,
            "grau_minimo": grau_minimo if grau_minimo is not None else 0,
            "grau_maximo": grau_maximo,
            "grau_medio": soma_graus / self.numero_vertices,
        }

    @property
    def grau_minimo(self) -> int:
        return int(self.estatisticas()["grau_minimo"])

    @property
    def grau_maximo(self) -> int:
        return int(self.estatisticas()["grau_maximo"])

    @property
    def grau_medio(self) -> float:
        return float(self.estatisticas()["grau_medio"])

    def busca_em_largura_compacta(self, origem: int) -> tuple[array, array]:
        """Executa BFS e devolve arrays compactos (pais, níveis), indexados por rótulo.

        O valor -1 representa pai inexistente ou vértice inalcançável. A origem
        tem pai -1 e nível zero. Essa versão é indicada para grafos grandes.
        """
        self._validar_vertice(origem)

        tipo_array = "i"
        limite_i = (1 << (8 * array("i").itemsize - 1)) - 1
        if self.numero_vertices > limite_i:
            tipo_array = "q"
        pais = array(tipo_array, [-1]) * (self.numero_vertices + 1)
        niveis = array(tipo_array, [-1]) * (self.numero_vertices + 1)
        niveis[origem] = 0
        fila = deque([origem])

        while fila:
            atual = fila.popleft()
            proximo_nivel = niveis[atual] + 1
            for vizinho in self._iter_vizinhos(atual):
                if niveis[vizinho] == -1:
                    pais[vizinho] = atual
                    niveis[vizinho] = proximo_nivel
                    fila.append(vizinho)

        return pais, niveis

    def busca_em_largura(self, origem: int) -> dict[int, dict[str, int | None]]:
        """Executa BFS e retorna pai e nível por vértice como dicionário.

        Para grafos com milhões de vértices, use ``busca_em_largura_compacta``
        para evitar o custo de memória da conversão para dicionários Python.
        """
        pais, niveis = self.busca_em_largura_compacta(origem)
        resultado: dict[int, dict[str, int | None]] = {}
        for vertice in range(1, self.numero_vertices + 1):
            pai = pais[vertice]
            nivel = niveis[vertice]
            resultado[vertice] = {
                "pai": None if pai == -1 else pai,
                "nivel": None if nivel == -1 else nivel,
            }
        return resultado

    def distancia(self, origem: int, destino: int) -> int | None:
        """Retorna a distância em arestas ou None quando não há caminho."""
        self._validar_vertice(destino)
        _, niveis = self.busca_em_largura_compacta(origem)
        nivel = niveis[destino]
        return None if nivel == -1 else int(nivel)

    # ------------------------------------------------------------------
    # Parte 2: distância e caminho mínimo (Dijkstra)
    # ------------------------------------------------------------------

    def dijkstra(self, origem: int, estrutura: str = "heap") -> tuple[array, array]:
        """Distâncias mínimas de ``origem`` a todos os vértices (Dijkstra).

        ``estrutura`` escolhe COMO as estimativas são guardadas e como o mínimo
        é extraído: ``"heap"`` (heap com decrease-key, O((V+E) log V)) ou
        ``"vetor"`` (varredura linear, O(V²+E)). O algoritmo é o mesmo.

        Devolve ``(distancias, pais)``, indexados pelo rótulo do vértice:
        ``distancias[v]`` é ``inf`` se ``v`` é inalcançável; ``pais`` é a árvore
        de caminhos mínimos (pai da origem e de inalcançáveis = -1).

        Com algum peso negativo levanta ``NotImplementedError``. Em grafo sem
        pesos, cada aresta custa 1.0.
        """
        self._validar_vertice(origem)
        if self.tem_peso_negativo:
            raise NotImplementedError(
                "A biblioteca ainda não implementa caminhos mínimos com pesos negativos."
            )
        tamanho = self.numero_vertices + 1
        distancias = array("d", [inf]) * tamanho
        pais = array("q", [-1]) * tamanho
        estimativas = criar_estimativas(estrutura, tamanho)

        distancias[origem] = 0.0
        estimativas.atualizar(origem, 0.0)

        while True:
            extraido = estimativas.extrair_minimo()
            if extraido is None:               # nada mais alcançável
                break
            atual, distancia_atual = extraido
            for vizinho, peso in self._iter_arestas(atual):
                nova = distancia_atual + peso
                if nova < distancias[vizinho]:  # relaxamento da aresta
                    distancias[vizinho] = nova
                    pais[vizinho] = atual
                    estimativas.atualizar(vizinho, nova)
        return distancias, pais

    @staticmethod
    def reconstruir_caminho(pais: array, origem: int, destino: int) -> list[int] | None:
        """Caminho origem -> destino seguindo os pais; None se inalcançável."""
        if destino != origem and pais[destino] == -1:
            return None
        caminho = [destino]
        while caminho[-1] != origem:
            caminho.append(pais[caminho[-1]])
        caminho.reverse()
        return caminho

    def caminho_minimo(
        self, origem: int, destino: int, estrutura: str = "heap"
    ) -> tuple[float | None, list[int] | None]:
        """Devolve ``(distancia, caminho)`` de origem a destino, ou ``(None, None)``."""
        self._validar_vertice(destino)
        distancias, pais = self.dijkstra(origem, estrutura)
        if distancias[destino] == inf:
            return None, None
        return distancias[destino], self.reconstruir_caminho(pais, origem, destino)

    # ------------------------------------------------------------------
    # Parte 3: coloração de vértices
    # ------------------------------------------------------------------

    def eh_2_colorivel(self) -> bool:
        """Diz se o grafo é 2-colorível, em tempo O(V + E).

        Um grafo é 2-colorível se, e somente se, é bipartido (e isso acontece
        se, e somente se, não tem ciclo de comprimento ímpar). Então basta uma
        BFS por componente conexa tentando colorir com duas cores: cada vizinho
        recebe a cor oposta à do vértice atual; se alguma aresta liga dois
        vértices de mesma cor, existe ciclo ímpar e a resposta é falso.
        Laços (u--u) tornam o grafo não 2-colorível, e isso é detectado pela
        mesma regra. Os pesos, se houver, são ignorados.
        """
        cores = array("b", [-1]) * (self.numero_vertices + 1)   # -1 = sem cor
        for inicio in range(1, self.numero_vertices + 1):
            if cores[inicio] != -1:
                continue                                         # componente já visitada
            cores[inicio] = 0
            fila = deque([inicio])
            while fila:
                atual = fila.popleft()
                oposta = 1 - cores[atual]
                for vizinho in self._iter_vizinhos(atual):
                    if cores[vizinho] == -1:
                        cores[vizinho] = oposta
                        fila.append(vizinho)
                    elif cores[vizinho] != oposta:               # mesma cor: ciclo ímpar
                        return False
        return True

    def menor_cor_disponivel(self, vertice: int, coloracao: dict[int, int]) -> int:
        """Menor cor que ``vertice`` pode receber, dada uma coloração parcial.

        ``coloracao`` mapeia vértice -> cor (inteiro >= 1). Vértice ausente do
        dicionário, ou com valor 0, ainda não foi colorido. Devolve a menor
        cor (>= 1) que nenhum vizinho colorido usa: o passo do algoritmo guloso.

        Custo: percorre os vizinhos uma vez para marcar as cores usadas e,
        depois, testa as cores 1, 2, 3, ... até achar uma livre, o que é
        linear no número de cores em uso (no máximo grau(v) + 1 testes).
        """
        self._validar_vertice(vertice)
        usadas: set[int] = set()
        for vizinho in self._iter_vizinhos(vertice):
            cor = coloracao.get(vizinho, 0)
            if cor > 0:
                usadas.add(cor)
        cor = 1
        while cor in usadas:
            cor += 1
        return cor
