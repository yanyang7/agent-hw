from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext

load_dotenv()   # charge GOOGLE_API_KEY depuis .env avant de creer l'agent

from executor import Executor, CommandResult
from guards import Guard, autoriser

# le persona et le cadrage sont dans persona.md, modifiable sans toucher au code
PERSONA = Path(__file__).with_name("persona.md").read_text(encoding="utf-8")
# la mission de la session, un prompt personnalise dans mission.md
MISSION = Path(__file__).with_name("mission.md").read_text(encoding="utf-8").strip()


@dataclass
class Deps:
    # dependances injectees a chaque execution de l'agent
    executor: Executor   # la main serie vers la cible
    guard: Guard         # les garde-fous


# ============================================================
# CHOIX DU LLM : garde UN seul bloc actif, commente les autres
# ============================================================

# --- option A : gemini en api, necessite GOOGLE_API_KEY dans .env ---
#MODEL = "google:gemini-3.5-flash-lite"

# --- option B : llm local via lm studio, serveur demarre et modele charge ---
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
MODEL = OpenAIChatModel(
    "qwen3.5-4b-uncensored-hauhaucs-aggressive@q4_k_m",
    provider=OpenAIProvider(base_url="http://localhost:1235/v1", api_key="lm-studio"),
)

# --- option C : llm local via ollama, lance d'abord "ollama serve" ---
# from pydantic_ai.models.ollama import OllamaModel
# from pydantic_ai.providers.ollama import OllamaProvider
# MODEL = OllamaModel("qwen3", provider=OllamaProvider(base_url="http://localhost:11434/v1"))


# --- option D : llm en api via unlid, serveur demarre et modele charge ---
#import os
#from pydantic_ai.models.openai import OpenAIChatModel
#from pydantic_ai.providers.openai import OpenAIProvider
#MODEL = OpenAIChatModel(
    #"deepseek-v4.1-flash-abliterated-fast",
    #provider=OpenAIProvider(base_url="https://api.unlid.ai/v1", api_key = os.getenv("UNLID_API_KEY")),
#)
# ============================================================

# l'agent llm, avec son modele, ses dependances et son persona
agent = Agent(
    MODEL,
    deps_type=Deps,
    system_prompt=PERSONA,
)


@agent.tool
def executer_commande(ctx: RunContext[Deps], commande: str) -> str:
    if not ctx.deps.guard.commandes_actives:
        return "phase sans commande : raisonne a partir des infos deja collectees"
    if not autoriser(ctx.deps.guard, commande):
        return "commande refusee par les garde-fous"   # scope, gate ou arret
    
    print(f"cette commande a ete executee $ {commande}", flush=True)
    
    # 1. On récupère le résultat de l'executor
    resultat: CommandResult = ctx.deps.executor.run(commande)
    
    # 2. On extrait la sortie
    sortie = resultat.sortie.strip()
    
    # 3. On gère le cas où c'est vide
    if not sortie:
        return "[Commande exécutée avec succès. (Note: les commandes comme 'sudo -s' ne renvoient pas de texte, le prompt a changé)]"
        
    # 4. On renvoie la sortie
    return sortie