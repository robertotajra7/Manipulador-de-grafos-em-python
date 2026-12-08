"""Estudos de caso da parte 2 (grafos com pesos): caminhos mínimos e tempos.

Para UM grafo (rode uma vez por arquivo, como na parte 1, para limitar a RAM):

1. Distância e caminho mínimo do vértice 10 aos vértices 20, 30, 40, 50 e 60
   (Dijkstra com heap) -> ``caminhos_<grafo>.csv`` e tabela em Markdown.
2. Tempo médio de uma execução completa do Dijkstra (uma origem contra todos os
   vértices), com vetor e com heap, sobre k origens sorteadas
   -> ``tempos_<grafo>.csv`` e tabela em Markdown.

Se o grafo tiver peso negativo, o programa informa que a biblioteca ainda não
implementa caminhos mínimos com pesos negativos (exigência do enunciado).
"""

import argparse
import csv
import random
import time
from math import isclose
from pathlib import Path

from grafo import Grafo

ORIGEM = 10
DESTINOS = (20, 30, 40, 50, 60)
MENSAGEM_NEGATIVO = "A biblioteca ainda não implementa caminhos mínimos com pesos negativos."


def inteiro_positivo(texto: str) -> int:
    valor = int(texto)
    if valor < 1:
        raise argparse.ArgumentTypeError("o valor deve ser maior que zero")
    return valor


def formatar_numero(valor: float) -> str:
    return f"{valor:.6g}"


def calcular_caminhos(grafo: Grafo) -> list[dict[str, str]]:
    """Pergunta 1: UMA execução de Dijkstra a partir do 10 responde as cinco consultas."""
    distancias, pais = grafo.dijkstra(ORIGEM, "heap")
    linhas = []
    for destino in DESTINOS:
        caminho = grafo.reconstruir_caminho(pais, ORIGEM, destino)
        if caminho is None:
            linhas.append({"origem": ORIGEM, "destino": destino, "distancia": "inalcancavel",
                           "arestas": "", "caminho": ""})
        else:
            linhas.append({"origem": ORIGEM, "destino": destino,
                           "distancia": formatar_numero(distancias[destino]),
                           "arestas": len(caminho) - 1,
                           "caminho": " -> ".join(map(str, caminho))})
    return linhas


def cronometrar(grafo: Grafo, estrutura: str, origens: list[int]) -> tuple[float, float]:
    """Soma o tempo de cada execução completa (só o Dijkstra; sem leitura/escrita)."""
    total_ns = 0
    for i, origem in enumerate(origens, start=1):
        inicio = time.perf_counter_ns()
        grafo.dijkstra(origem, estrutura)
        total_ns += time.perf_counter_ns() - inicio
        if i % 10 == 0 or i == len(origens):
            print(f"    {estrutura}: {i}/{len(origens)} origens", flush=True)
    total = total_ns / 1e9
    return total, total / len(origens)


def medir_tempos(grafo: Grafo, k: int, k_vetor: int, semente: int) -> dict[str, object]:
    """Pergunta 2: mesmas origens sorteadas (semente fixa) para as duas implementações."""
    k = min(k, grafo.numero_vertices)
    k_vetor = min(k_vetor, k)
    origens = random.Random(semente).sample(range(1, grafo.numero_vertices + 1), k)

    # Conferência: as duas estruturas devem devolver as mesmas distâncias.
    d_heap, _ = grafo.dijkstra(origens[0], "heap")
    d_vetor, _ = grafo.dijkstra(origens[0], "vetor")
    iguais = all(isclose(a, b, rel_tol=1e-9, abs_tol=1e-12) for a, b in zip(d_heap, d_vetor))
    print(f"  conferência heap x vetor na origem {origens[0]}: {'OK' if iguais else 'DIVERGE!'}")

    print(f"  cronometrando heap ({k} origens)...", flush=True)
    total_heap, media_heap = cronometrar(grafo, "heap", origens)
    print(f"  cronometrando vetor ({k_vetor} origens)...", flush=True)
    total_vetor, media_vetor = cronometrar(grafo, "vetor", origens[:k_vetor])
    return {
        "k_heap": k, "tempo_total_heap_s": f"{total_heap:.4f}", "tempo_medio_heap_s": f"{media_heap:.6f}",
        "k_vetor": k_vetor, "tempo_total_vetor_s": f"{total_vetor:.4f}",
        "tempo_medio_vetor_s": f"{media_vetor:.6f}",
        "vetor_sobre_heap": f"{media_vetor / media_heap:.2f}" if media_heap > 0 else "",
        "conferencia": "ok" if iguais else "diverge",
    }


def gravar_csv(caminho: Path, campos: list[str], linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("entrada", help="arquivo do grafo com pesos (u v peso)")
    parser.add_argument("--k", type=inteiro_positivo, default=100,
                        help="origens sorteadas para o tempo médio (padrão: 100)")
    parser.add_argument("--k-vetor", type=inteiro_positivo, default=None,
                        help="origens usadas no vetor (padrão: = k); o vetor é O(V²) e pode ser lento")
    parser.add_argument("--semente", type=int, default=42, help="semente do sorteio das origens")
    parser.add_argument("--saida-dir", default="resultados", help="pasta dos CSVs")
    args = parser.parse_args(argumentos)

    entrada = Path(args.entrada)
    saida = Path(args.saida_dir)
    try:
        print(f"Carregando {entrada} (lista de adjacência ponderada)...", flush=True)
        grafo = Grafo.de_arquivo(entrada, "lista", ponderado=True)
        if grafo.numero_vertices < max(DESTINOS):
            parser.error(f"O grafo tem {grafo.numero_vertices} vértices; são necessários ao menos {max(DESTINOS)}.")
        estatisticas = grafo.estatisticas()
        print(f"  {estatisticas['numero_vertices']} vértices, {estatisticas['numero_arestas']} arestas")

        if grafo.tem_peso_negativo:
            print(MENSAGEM_NEGATIVO)
            gravar_csv(saida / f"caminhos_{entrada.stem}.csv", ["grafo", "observacao"],
                       [{"grafo": entrada.name, "observacao": MENSAGEM_NEGATIVO}])
            return 0

        print("Pergunta 1: caminhos mínimos a partir do vértice 10")
        caminhos = calcular_caminhos(grafo)
        gravar_csv(saida / f"caminhos_{entrada.stem}.csv",
                   ["origem", "destino", "distancia", "arestas", "caminho"], caminhos)

        print("Pergunta 2: tempo médio do Dijkstra")
        tempos = medir_tempos(grafo, args.k, args.k_vetor or args.k, args.semente)
        tempos = {"grafo": entrada.name, "numero_vertices": estatisticas["numero_vertices"],
                  "numero_arestas": estatisticas["numero_arestas"], **tempos}
        gravar_csv(saida / f"tempos_{entrada.stem}.csv", list(tempos), [tempos])
    except (OSError, TypeError, ValueError, MemoryError) as erro:
        parser.error(str(erro))

    print(f"\n### Caminhos mínimos de 10 ({entrada.name})\n")
    print("| Destino | Distância | Arestas | Caminho |\n|---|---|---|---|")
    for linha in caminhos:
        print(f"| {linha['destino']} | {linha['distancia']} | {linha['arestas']} | {linha['caminho']} |")
    print(f"\n### Tempo médio por execução ({entrada.name})\n")
    print("| Implementação | Origens | Total (s) | Média (s) |\n|---|---|---|---|")
    print(f"| Heap | {tempos['k_heap']} | {tempos['tempo_total_heap_s']} | {tempos['tempo_medio_heap_s']} |")
    print(f"| Vetor | {tempos['k_vetor']} | {tempos['tempo_total_vetor_s']} | {tempos['tempo_medio_vetor_s']} |")
    print(f"\nCSVs gravados em: {saida}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
