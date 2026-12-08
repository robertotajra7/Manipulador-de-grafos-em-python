"""Estudo de caso da rede de colaboração: distância e caminho mínimo entre pesquisadores.

Usa o grafo com pesos (peso = proximidade; inversamente proporcional ao número
de artigos em coautoria) e o arquivo que associa cada índice de vértice a um nome.
Os nomes são comparados EXATAMENTE (após normalizar acentos para a forma NFC, para
que "É" composto e "E + acento" separado sejam tratados como a mesma letra).
"""

import argparse
import csv
import re
import unicodedata
from pathlib import Path

from grafo import Grafo

ORIGEM = "Edsger W. Dijkstra"
DESTINOS = ("Alan M. Turing", "J. B. Kruskal", "Jon M. Kleinberg", "Éva Tardos", "Daniel R. Figueiredo")
MENSAGEM_NEGATIVO = "A biblioteca ainda não implementa caminhos mínimos com pesos negativos."
LINHA_COM_INDICE = re.compile(r"^\s*(\d+)\s*(?:[,;\t]|\s)\s*(.+?)\s*$")


def normalizar(nome: str) -> str:
    return unicodedata.normalize("NFC", nome.strip())


def carregar_nomes(caminho: str | Path) -> dict[str, int]:
    """Lê o arquivo de nomes e devolve {nome: índice do vértice}.

    Aceita linhas ``indice,nome`` (ou separadas por ';', tab ou espaço). Se as
    linhas não começarem com um índice, o índice é o número da linha (1, 2, ...).
    """
    nomes: dict[str, int] = {}
    with Path(caminho).open("r", encoding="utf-8-sig") as arquivo:
        linhas = [linha.rstrip("\n") for linha in arquivo if linha.strip()]
    com_indice = bool(linhas) and LINHA_COM_INDICE.match(linhas[0]) is not None
    for posicao, linha in enumerate(linhas, start=1):
        if com_indice:
            casou = LINHA_COM_INDICE.match(linha)
            if casou is None:
                raise ValueError(f"Linha de nomes inválida: {linha!r}")
            indice, nome = int(casou.group(1)), normalizar(casou.group(2))
        else:
            indice, nome = posicao, normalizar(linha)
        nomes[nome] = indice
    return nomes


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("grafo", help="arquivo do grafo da rede de colaboração (u v peso)")
    parser.add_argument("nomes", help="arquivo com os nomes dos vértices")
    parser.add_argument("--estrutura", choices=("heap", "vetor"), default="heap")
    parser.add_argument("--saida", default="resultados/colaboracao.csv")
    args = parser.parse_args(argumentos)

    try:
        indice_de = carregar_nomes(args.nomes)
        nome_de = {i: n for n, i in indice_de.items()}
        grafo = Grafo.de_arquivo(args.grafo, "lista", ponderado=True)
        if grafo.tem_peso_negativo:
            parser.error(MENSAGEM_NEGATIVO)
        for nome in (ORIGEM, *DESTINOS):
            if normalizar(nome) not in indice_de:
                parser.error(f"Pesquisador não encontrado no arquivo de nomes: {nome!r}")

        origem = indice_de[normalizar(ORIGEM)]
        distancias, pais = grafo.dijkstra(origem, args.estrutura)   # uma execução basta
        linhas = []
        for nome in DESTINOS:
            destino = indice_de[normalizar(nome)]
            caminho = grafo.reconstruir_caminho(pais, origem, destino)
            linhas.append({
                "destino": nome, "indice": destino,
                "distancia": "inalcancavel" if caminho is None else f"{distancias[destino]:.6g}",
                "arestas": "" if caminho is None else len(caminho) - 1,
                "caminho": "" if caminho is None else " -> ".join(nome_de.get(v, str(v)) for v in caminho),
            })
    except (OSError, TypeError, ValueError, MemoryError) as erro:
        parser.error(str(erro))

    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with saida.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)

    print(f"Origem: {ORIGEM} (vértice {origem})\n")
    print("| Pesquisador | Distância | Arestas | Caminho |\n|---|---|---|---|")
    for linha in linhas:
        print(f"| {linha['destino']} | {linha['distancia']} | {linha['arestas']} | {linha['caminho']} |")
    print(f"\nCSV gravado em: {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
