# Estruturas de Dados II: biblioteca de grafos em Python

Biblioteca de grafos não direcionados desenvolvida em três partes para a disciplina Estruturas de Dados II. Cada parte foi incorporada à mesma classe `Grafo` (`grafo.py`), sem alterar o comportamento das anteriores.

Requisitos: Python 3.10 ou superior, apenas biblioteca padrão (sem dependências externas).

## Resumo por parte

| Parte | Funcionalidades | Arquivos principais |
|---|---|---|
| 1 | Entrada por arquivo, métricas do grafo, escolha da representação (lista ou matriz), BFS | `grafo.py`, `main.py`, `experimentos.py`, `estudos_caso.py` |
| 2 | Grafos com pesos, distância e caminho mínimo (Dijkstra com vetor e com heap) | `grafo.py`, `fila_prioridade.py`, `estudos_caso_dijkstra.py`, `estudo_colaboracao.py` |
| 3 | Coloração: teste de 2-colorabilidade e menor cor disponível (passo do guloso) | `grafo.py` |

Demais arquivos: `grafos/exemplo.txt` (grafo pequeno de validação), `relatorio_tecnico_final.pdf` (relatório da parte 1) e os testes `test_grafo.py`, `test_io.py`, `test_experimentos.py`, `test_estudos_caso.py` (parte 1), `test_dijkstra.py` (parte 2) e `test_coloracao.py` (parte 3).

---

## Parte 1: leitura, métricas, representações e BFS

### 1.1 Entrada de grafo por arquivo texto

A primeira linha útil contém o número de vértices `n`. Cada linha seguinte contém uma aresta não direcionada `u v`. Os vértices são numerados de 1 até `n`. Linhas vazias e linhas iniciadas com `#` são ignoradas.

```
5
1 2
2 5
5 3
4 5
1 5
```

A leitura (`Grafo.de_arquivo`) é feita linha a linha, sem carregar o arquivo inteiro em memória. Arestas repetidas são eliminadas, laços são contabilizados corretamente e entradas inválidas (vértice fora do intervalo, linha mal formada, arquivo vazio ou inexistente) geram erros com a linha do problema.

### 1.2 Saída de métricas em arquivo texto

O programa `main.py` lê um grafo e grava `resultados/estatisticas.txt` com número de vértices, número de arestas, grau mínimo, grau máximo e grau médio. Cada laço contribui com duas unidades ao grau do vértice.

### 1.3 Seleção da representação

O programa usuário escolhe a representação ao criar ou ler o grafo: `"lista"` (lista de adjacência, padrão) ou `"matriz"` (matriz de adjacência).

- **Lista**: armazena os vizinhos de cada vértice em ordem crescente. É a opção recomendada para grafos grandes.
- **Matriz**: usa linhas `bytearray` (um byte por posição) em vez de listas de referências Python, o que reduz muito a memória. Mesmo assim o custo continua O(V²). Antes de alocar, a biblioteca estima o consumo e recusa matrizes que excedam 4 GB ou metade da memória disponível (o menor dos dois). Se a memória disponível não puder ser consultada, aplica um limite conservador de 512 MB.

Para consultar a estimativa de uma matriz, sem alocá-la:

```bash
python -c 'from grafo import Grafo; print(Grafo.estimar_memoria_matriz_bytes(10000) / 1_000_000, "MB")'
```

### 1.4 Busca em largura (BFS)

A BFS parte de um vértice inicial informado pelo usuário, gera a árvore de busca e grava em arquivo o **pai** e o **nível** de cada vértice (a raiz tem nível 0).

- `busca_em_largura(origem)` retorna um dicionário com `pai` e `nivel` por vértice (indicado para grafos pequenos e médios).
- `busca_em_largura_compacta(origem)` retorna dois arrays compactos (`pais`, `niveis`) indexados pelo rótulo do vértice, indicado para grafos com milhões de vértices. O valor `-1` representa pai inexistente ou vértice inalcançável; a origem tem pai `-1` e nível zero.
- `distancia(origem, destino)` retorna a distância em arestas, ou `None` quando não há caminho.

### 1.5 Programa principal

```bash
python main.py grafos/exemplo.txt --representacao lista --origem 1
```

Grava `resultados/estatisticas.txt` e `resultados/bfs_origem_1.txt` (colunas `Vértice;Pai;Nível`). A gravação da árvore BFS também é feita linha a linha, para evitar manter milhões de linhas numa string em memória. Para mudar a representação e os caminhos de saída:

```bash
python main.py grafos/exemplo.txt \
  --representacao matriz \
  --origem 3 \
  --saida-estatisticas resultados/estatisticas_matriz.txt \
  --saida-bfs resultados/bfs_matriz_origem_3.txt
```

### 1.6 Experimentos de tempo e memória

```bash
python experimentos.py grafos/exemplo.txt --repeticoes 100 --saida resultados/experimentos_exemplo.csv
```

O padrão é 100 buscas BFS por representação, com as mesmas origens (escolhidas de forma reproduzível) nas duas. A leitura é feita fora da região cronometrada: o tempo inclui a execução compacta da BFS e a criação dos arrays de pais e níveis, mas não a leitura do arquivo nem a gravação em disco. A memória medida é o RSS do processo depois de carregar o grafo, em um processo separado.

A matriz é avaliada antes da alocação. Se a estimativa ultrapassar o limite, a medição da matriz é marcada como `não executada` no CSV, com o motivo. Isso é esperado para grafos muito grandes. Os tempos do grafo de cinco vértices servem apenas para validar a ferramenta.

### 1.7 Estudos de caso: pais e distâncias

O script `estudos_caso.py` carrega cada grafo uma vez, em lista de adjacência, e executa cinco BFS compactas:

- origens 1, 2 e 3: registra os pais dos vértices 10, 20 e 30;
- origem 10: obtém as distâncias para 20 e 30;
- origem 20: obtém a distância para 30.

Como os grafos são não direcionados, as distâncias são simétricas. Se um vértice não for alcançável, o CSV registra `inalcancavel`. Execute um grafo por vez para evitar manter mais de um grafo grande em memória:

```bash
python estudos_caso.py ~/Documentos/grafos-edii/grafo_1.txt \
  --saida ~/Documentos/resultados-edii/estudo_caso_grafo_1.csv
```

Repita para `grafo_2.txt` até `grafo_6.txt`, alterando a entrada e o nome da saída. Os arquivos de grafos grandes devem permanecer fora do repositório Git.

---

## Parte 2: grafos com pesos e caminhos mínimos

### 2.1 Grafos com pesos

Com `ponderado=True`, cada aresta carrega um peso real (float, positivo, zero ou negativo). O arquivo de entrada passa a ter uma terceira coluna, `u v peso`:

```
5
1 2 0.1
2 5 0.2
5 3 5
3 4 -9.5
4 5 2.3
1 5 1
```

```python
from grafo import Grafo

g = Grafo.de_arquivo("grafo.txt", "lista", ponderado=True)   # leitura de arquivo
g = Grafo(5, representacao="matriz", ponderado=True)         # ou construção manual
g.adicionar_aresta(1, 2, 0.1)
g.peso(1, 2)                  # 0.1 (None se a aresta não existe)
g.vizinhos_com_pesos(5)       # [(1, 1.0), (2, 0.2), ...]
```

Decisões de projeto:

- Os pesos ficam em estruturas **paralelas** às de adjacência (lista: um `array('d')` por vértice; matriz: matriz de `array('d')`). Assim vizinhos, graus e BFS da parte 1 não mudam.
- Arestas repetidas são fundidas ficando com o **menor** peso, pois só a mais barata pode estar num caminho mínimo.
- São recusados pesos não numéricos, `nan` e `inf`.
- Sem `ponderado=True`, o formato da parte 1 continua valendo (uma terceira coluna gera erro).
- A estimativa de memória da matriz considera também a matriz de pesos (8 bytes por célula).

### 2.2 Distância e caminho mínimo (Dijkstra)

```python
distancias, pais = g.dijkstra(10, estrutura="heap")   # ou "vetor"
distancia, caminho = g.caminho_minimo(10, 20)         # (None, None) se inalcançável
```

- `dijkstra(origem, estrutura)` devolve as distâncias da origem a todos os vértices (`inf` se inalcançável) e o vetor de pais, que representa a árvore de caminhos mínimos.
- `reconstruir_caminho(pais, origem, destino)` e `caminho_minimo(origem, destino)` montam o caminho.
- Com algum peso negativo, o método levanta `NotImplementedError` com a mensagem "A biblioteca ainda não implementa caminhos mínimos com pesos negativos". Em grafo sem pesos, cada aresta custa 1.

Há **um único** algoritmo de Dijkstra. O que muda entre as duas versões é como as estimativas de distância são guardadas e como o mínimo é extraído, o que está em `fila_prioridade.py`, atrás da interface `EstimativasDistancia` (`atualizar` e `extrair_minimo`):

| Estrutura | Classe | Extrair mínimo | Dijkstra completo |
|---|---|---|---|
| `"vetor"` | `EstimativasVetor` | O(V), varredura do vetor | O(V² + E) |
| `"heap"` | `EstimativasHeap` | O(log V) | O((V + E) log V) |

O heap é próprio, um heap binário com vetor de posições, o que permite reduzir a chave de um elemento já presente (decrease-key) em O(log V).

### 2.3 Estudos de caso

**Grafos com pesos** (`estudos_caso_dijkstra.py`, um grafo por execução):

```bash
python estudos_caso_dijkstra.py grafo_1.txt --k 100 --saida-dir resultados
```

1. Distância e caminho mínimo do vértice 10 aos vértices 20, 30, 40, 50 e 60 (`caminhos_<grafo>.csv`).
2. Tempo total e médio do Dijkstra com vetor e com heap sobre `k` origens sorteadas (padrão 100, semente fixa), com as mesmas origens nas duas implementações (`tempos_<grafo>.csv`). A opção `--k-vetor` permite usar menos origens no vetor, que é O(V²) e pode ser lento em grafos grandes.

O programa também confere que as duas estruturas dão as mesmas distâncias e imprime tabelas em Markdown. Se o grafo tiver peso negativo, informa a mensagem de que a biblioteca ainda não trata esse caso.

**Rede de colaboração** (`estudo_colaboracao.py`):

```bash
python estudo_colaboracao.py rede_colaboracao.txt rede_colaboracao_nomes.txt
```

Calcula a distância e o caminho mínimo entre "Edsger W. Dijkstra" e Alan M. Turing, J. B. Kruskal, Jon M. Kleinberg, Éva Tardos e Daniel R. Figueiredo, comparando os nomes exatamente (com normalização de acentos).

---

## Parte 3: coloração de vértices

### 3.1 Teste de 2-colorabilidade

```python
g.eh_2_colorivel()   # True ou False
```

Um grafo é 2-colorível se, e somente se, é bipartido (equivalente a não ter ciclo de comprimento ímpar). O método faz uma BFS por componente conexa, dando cores alternadas aos vértices; se uma aresta liga dois vértices de mesma cor, devolve `False`. Tempo O(V + E). Laços tornam o grafo não 2-colorível, e os pesos são ignorados.

### 3.2 Menor cor disponível (passo do algoritmo guloso)

```python
g.menor_cor_disponivel(v, coloracao)   # coloracao: {vértice: cor}
```

Recebe o grafo, um vértice `v` e uma coloração parcial (dicionário vértice → cor inteira ≥ 1; vértice ausente ou com valor 0 ainda não foi colorido) e devolve a menor cor que nenhum vizinho colorido de `v` usa. A busca pela cor livre é linear no número de cores em uso (no máximo `grau(v) + 1` testes).

---

## Testes

```bash
python -m unittest
```

Executa todos os testes automatizados (70 casos): `test_grafo.py`, `test_io.py`, `test_experimentos.py` e `test_estudos_caso.py` (parte 1), `test_dijkstra.py` (parte 2) e `test_coloracao.py` (parte 3).
