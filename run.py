import argparse
import asyncio

from executor import Executor
from guards import Guard
from agent import Deps
from models import GraphState
from graph import graphe


def main():
    parser = argparse.ArgumentParser(description="agent d'audit embarque")
    parser.add_argument("--port", required=True, help="port serie, ex /dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=115200)
    args = parser.parse_args()

    executor = Executor(args.port, args.baud)   # lien serie vers la cible
    guard = Guard()
    guard.armer_arret_urgence()                 # ctrl+c = arret propre

    deps = Deps(executor=executor, guard=guard)
    state = GraphState(cible=args.port)          # etat partage du graphe

    resultat = asyncio.run(graphe.run(state=state, deps=deps))
    print("\n" + str(resultat))

    # affiche le rapport de chaque phase
    for rapport in state.rapports:
        print(f"\n=== {rapport.phase} ===\n{rapport.resume}")

    executor.close()


if __name__ == "__main__":
    main()