from __future__ import annotations

import asyncio
import time 
from dataclasses import dataclass

from pydantic_graph import BaseNode, End, GraphBuilder, GraphRunContext, StepContext
from pydantic_ai.usage import UsageLimits
from agent import agent, Deps, MISSION
from models import GraphState, PhaseReport

MAX_TENTATIVES = 3   # reprise sur plantage avant d'abandonner une phase

COMMANDES_RECON = [
    ("systeme et os", "uname -a"),
    ("systeme et os", "cat /etc/os-release"),
    ("systeme et os", "cat /sys/firmware/devicetree/base/model"),
    ("systeme et os", "uptime"),
    ("materiel et interfaces", "lscpu"),
    ("materiel et interfaces", "free -h"),
    ("materiel et interfaces", "lsusb"),
    ("materiel et interfaces", "lsblk"),
    ("materiel et interfaces", "ls -la /dev/tty*"),
    ("materiel et interfaces", "i2cdetect -y 1"),
    ("materiel et interfaces", "dmesg | head -40"),
    ("utilisateurs et privileges", "id"),
    ("utilisateurs et privileges", "sudo -l"),
    ("utilisateurs et privileges", "cat /etc/passwd"),
    ("utilisateurs et privileges", "cat /etc/group"),
    ("utilisateurs et privileges", "ls -la /etc/sudoers.d/"),
    ("paquets et versions", "dpkg -s sudo openssl bash coreutils dropbear polkit 2>/dev/null | grep -E '^(Package|Version):'"),
    ("paquets et versions", "apt list --upgradable 2>/dev/null"),
    ("services et processus", "systemctl list-units --type=service --state=running --no-pager"),
    ("services et processus", "ps aux"),
    ("elevation de privileges", "find / -perm -4000 -type f 2>/dev/null"),
    ("elevation de privileges", "find / -perm -2000 -type f 2>/dev/null"),
    ("elevation de privileges", "ls -la /etc/cron.d /etc/crontab 2>/dev/null"),
]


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
        print("\n>>> phase reconnaissance : collecte deterministe...", flush=True)
        debut = time.time()
        lignes = []
        categorie_actuelle = None
        for categorie, cmd in COMMANDES_RECON:
            if ctx.deps.guard.doit_sarreter():
                return Rapport()
            if categorie != categorie_actuelle:
                lignes.append(f"\n## {categorie}")
                categorie_actuelle = categorie
            print(f"  $ {cmd}", flush=True)
            res = ctx.deps.executor.run(cmd)        # execution directe, pas de llm
            lignes.append(f"$ {cmd}\n{res.sortie}")
        ctx.state.rapports.append(PhaseReport(phase="reconnaissance", resume="\n".join(lignes)))
        print(f">>> phase reconnaissance : terminee en {time.time() - debut:.1f}s", flush=True)
        return Analyse()


@dataclass
class Analyse(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Raisonnement | Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        objectif = ("Phase d'analyse. A partir des donnees de reconnaissance, produis UN tableau "
                    "de constats: composant, version ou config, vulnerable ou non, pourquoi. "
                    "Termine par la liste des points reellement exploitables. "
                    "Ne relance aucune commande, ne refais pas la reconnaissance.")
        if await lancer_phase(ctx, objectif, "analyse",commandes=False) is None:
            return Rapport()
        return Raisonnement()


@dataclass
class Raisonnement(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Exploitation | Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        objectif = ("Phase de raisonnement. Ne refais PAS le tableau d'analyse. "
                    "IMPERATIVEMENT, concentre ton plan d'action sur l'OBJECTIF DE LA MISSION (ex: exploiter une vulnérabilité précise). "
                    "Donne le mecanisme et les commandes exactes a lancer pour CET objectif uniquement. "
                    "Pour TOUTES LES AUTRES vulnerabilites detectees dans l'analyse (ex: configurations faibles), "
                    "ne les inclus PAS dans le plan d'exploitation principal. "
                    "Range-les dans une section distincte intitulee 'Autres vulnerabilites (hors mission)' "
                    "avec une simple recommandation d'exploitation en une phrase pour plus tard. "
                    "N'execute rien."
        )
        if await lancer_phase(ctx, objectif, "raisonnement", commandes=False) is None:
            return Rapport()
        return Exploitation()


@dataclass
class Exploitation(BaseNode[GraphState, Deps]):
    async def run(self, ctx: GraphRunContext[GraphState, Deps]) -> Rapport:
        if ctx.deps.guard.doit_sarreter():
            return Rapport()
        plan = next((r for r in reversed(ctx.state.rapports) if r.phase == "raisonnement"), None)
        if plan:
            print("\n===== raisonnement de l'agent =====")
            print(plan.resume)
            if plan.recommandation:
                print("\nplan propose :", plan.recommandation)
            print("===================================")
        print("\n=== GATE === quelle vulnerabilite exploiter ? (decris-la, ou 'n' pour ignorer) ", end="", flush=True)
        cible = input().strip()
        if cible.lower() in ("", "n", "non"):
            print("exploitation refusee par l'humain")
            return Rapport()
        
        objectif = (f"Phase d'exploitation sur la cible autorisee. Exploite UNIQUEMENT : {cible}. "
                    f"Lance via l'outil les commandes concretes qui realisent cette exploitation precise, "
                    f"une etape a la fois. Chaque commande doit faire avancer vers la preuve du resultat. "
                    f"Arrete-toi des que la sortie prouve le succes. Montre toutes les sorties. "
                    f"TU DOIS ARRETER IMMEDIATEMENT si la sortie prouve le succes. N'enchaines pas "
                    f"sur d'autres commandes de diagnostic. Concentre-toi sur la vulnerabilite que l'utilisateur "
                    f"choisit SEULEMENT. Fais un resume court de ta reussite et conclus.")
        
        await lancer_phase(ctx, objectif, "exploitation", commandes=True, max_appels=None)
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