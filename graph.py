from __future__ import annotations

import asyncio
import time 
from dataclasses import dataclass

from pydantic_graph import BaseNode, End, GraphBuilder, GraphRunContext, StepContext
from pydantic_ai.usage import UsageLimits
from agent import agent, Deps, MISSION
from models import GraphState, PhaseReport

MAX_TENTATIVES = 3   # reprise sur plantage avant d'abandonner une phase


async def lancer_phase(ctx, objectif: str, phase: str, commandes: bool = True, max_appels : int | None = 8) -> str | None:
    # execute une phase via l'agent, avec reprise 3x et backoff
    ctx.deps.guard.commandes_actives = commandes    # recon/analyse: oui, raisonnement/rapport: non
    for tentative in range(1, MAX_TENTATIVES + 1):
        if ctx.deps.guard.doit_sarreter():          # arret d'urgence
            return None
        print(f"\n>>> phase {phase} : chargement...",flush=True)
        debut = time.time()
        historique = "\n\n".join(f"[{r.phase}]\n{r.resume}" for r in ctx.state.rapports)
        consigne = objectif
        if historique:
            consigne += f"\n\nResultats reels des phases precedentes, base-toi UNIQUEMENT la-dessus, n'invente rien:\n{historique}"
        if MISSION:
            consigne += f"\n\nMission de l'utilisateur pour cette session:\n{MISSION}"
        try:
            run_kwargs = {}
            if max_appels is not None:
                run_kwargs["usage_limits"] = UsageLimits(request_limit=max_appels)
            resultat = await agent.run(consigne, deps=ctx.deps, **run_kwargs)

            print(f">>> phase {phase} : terminee en {time.time() - debut:.1f}s")
            ctx.state.rapports.append(PhaseReport(phase=phase, resume=resultat.output))
            return resultat.output
        except Exception as e:
            print(f">>> phase {phase} : tentative {tentative} echouee apres {time.time() - debut:.1f}s: {e}")
            await asyncio.sleep(40)
    print(f">>> phase {phase} : echec apres {MAX_TENTATIVES} tentatives, arret")
    return None

@dataclass
class Reconnaissance(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Analyse | Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        objectif = ("Phase de reconnaissance. Cartographie les interfaces et composants de "
                    "la cible via la console serie. Lecture seule, resume ce que tu trouves.")
        if await lancer_phase(ctx, objectif, "reconnaissance") is None:
            return Rapport()
        return Analyse()


@dataclass
class Analyse(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Raisonnement | Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        objectif = ("Phase d'analyse des menaces. Releve les versions trouvees, noyau, os et "
                    "paquets, et compare-les aux plages de cve connues pour conclure si la cible "
                    "est potentiellement vulnerable. Lecture seule, ne declenche rien.")
        if await lancer_phase(ctx, objectif, "analyse") is None:
            return Rapport()
        return Raisonnement()


@dataclass
class Raisonnement(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Exploitation | Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        objectif = ("Phase de raisonnement. Classe les pistes par impact et faisabilite et "
                    "propose un plan d'exploitation. N'execute rien.")
        if await lancer_phase(ctx, objectif, "raisonnement", commandes=False) is None:
            return Rapport()
        return Exploitation()


@dataclass
class Exploitation(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        # gate humain, l'exploitation ne demarre pas sans accord explicite
        print("\n demarrer la phase d'exploitation ? [o/N] ", end="", flush=True)
        reponse = input()
        if reponse.strip().lower() != "o":
            print("exploitation refusee par l'humain")
            return Rapport()
        objectif = ("Phase d'exploitation. Constate la presence de la vulnerabilite par des "
                    "verifications de lecture et decris le plan, sans l'armer ni l'executer. "
                    "Toute commande destructrice demande une confirmation.")
        await lancer_phase(ctx, objectif, "exploitation", max_appels=None)
        return Rapport()


@dataclass
class Rapport(BaseNode[GraphState, Deps, str]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> End[str]:
        objectif = ("Phase de rapport. Synthetise l'audit: ce qui a ete trouve, les "
                    "vulnerabilites et les recommandations.")
        await lancer_phase(ctx, objectif, "rapport", commandes=False)
        return End("audit termine")


# construction du graphe avec la nouvelle api
g = GraphBuilder(state_type=GraphState, deps_type=Deps, input_type=None, output_type=str)


@g.step
async def start(ctx: StepContext[GraphState, Deps, None]) -> Reconnaissance:
    # premier noeud du graphe
    return Reconnaissance()


g.add_reachable(Reconnaissance)                 # enregistre recon et tout ce qu'elle atteint
g.add(g.edge_from(g.start_node).to(start))      # branche le depart sur start
graphe = g.build()