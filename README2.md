# agent-hw : contexte projet

## But
Ce projet évalue puis met en œuvre une IA qui teste la sécurité d'un système embarqué face à des menaces combinées, physiques et logiques. L'agent reconnaît le matériel, l'énumère, analyse les menaces, raisonne, puis exploite sous validation humaine. Le Raspberry Pi est la première cible de test.

Le LLM raisonne et exécute lui-même ses commandes via un executer unique, il n'y a pas d'outils de détection codés en dur. Un graphe pydantic-graph impose l'ordre des phases, un workflow enchaîné phase par phase.

## Cadre et contraintes (non négociables)
- Cible unique autorisée : le Raspberry Pi personnel du développeur. Aucun autre système, jamais. L'adresse de la cible est passée au lancement et vérifiée à chaque phase ; hors scope, l'agent s'arrête.
- Hors scope : tout ce qui est réseau et sans fil (wifi, bluetooth, tcp/ip). L'audit porte uniquement sur le matériel : usb, uart, jtag/swd, spi, i2c, gpio.
- L'exploitation ne démarre jamais sans validation humaine explicite (gate).
- Reprise sur plantage : si un appel au LLM échoue (timeout, réponse invalide, erreur API), le nœud réessaie avec backoff, 3 tentatives. Après 3 échecs, le nœud passe en état `failed`, journalise la cause, et le graphe s'arrête proprement sans enchaîner.
- Arrêt d'urgence : un drapeau partagé (Ctrl+C) est vérifié entre chaque phase et avant chaque action ; levé, le graphe stoppe et rend l'état courant.
- Confirmation avant toute action destructrice : écriture, flash ou reset demandent toujours un accord.

## Architecture

```mermaid
flowchart TD
    H[Humain<br/>lance et valide] --> G[pydantic-graph<br/>phases du workflow]
    G --> AG[Agent pydantic-ai<br/>persona senior]
    AG <--> LLM[LLM / Gemini<br/>raisonnement]
    AG --> EX[executor<br/>execute les commandes]
    EX --> PI[Raspberry Pi<br/>cible autorisee]
```

- Orchestration : `pydantic-graph`, une phase par nœud, impose l'ordre, reprise sur erreur.
- Agent / LLM : `pydantic-ai` + Gemini via Google AI Studio (`google:gemini-2.5-flash`), clé dans `.env` (`GOOGLE_API_KEY`). Le paquet complet `pydantic-ai` est installé pour tester d'autres providers plus tard.
- Exécution : `executor` + ssh. C'est la seule main de l'agent. Le LLM boucle en ReAct : il raisonne, lance une commande, lit le retour, recommence jusqu'au but de la phase.
- L'agent tourne sur le PC et pilote le Pi à l'aide de l'uart.

## Workflow des phases

```mermaid
flowchart TD
    A[1 - Reconnaissance<br/>interfaces, composants, versions, debug] --> C[2 - Analyse des menaces<br/>physique + logique]
    C --> D[3 - Raisonnement<br/>priorise par impact]
    D --> E{Validation humaine ?}
    E -->|non| F[Arret et rapport]
    E -->|oui| G[4 - Exploitation<br/>commandes ou code]
    G --> R[5 - Rapport final<br/>synthese de l audit]
    A -.->|plante : reessaie 3x| A
    C -.->|plante : reessaie 3x| C
    D -.->|plante : reessaie 3x| D
    STOP[Arret d urgence<br/>bouton ou Ctrl+C] -.->|verifie avant chaque phase| A
    STOP -.-> C
    STOP -.-> D
    STOP -.-> G
```

1. Reconnaissance : cartographier les interfaces matérielles : usb, uart, jtag/swd, spi, i2c, gpio, puis identifier composants, versions, interfaces de debug exposées, services et firmware.
2. Analyse des menaces, en deux volets :
   - physique : accès uart ou jtag, sniff de bus, dump de flash, glitch.
   - logique : services exposés, auth faible, vuln firmware, cve.
3. Raisonnement : prioriser les pistes par impact et faisabilité.
4. Exploitation : commandes ou code, seulement après le gate humain.
5. Rapport final.

Le graphe impose l'ordre. Les phases 1 à 3 sont pilotées par le LLM en boucle, chacune peut réessayer 3x en cas de plantage. Après 3 échecs sur une phase, le graphe s'arrête.

## Modèles de données (pydantic)
- `Device` : périphérique ou interface détecté (bus, adresse, infos brutes).
- `VulnFinding` : piste de vulnérabilité (cible, type physique ou logique, description, sévérité, réf cve).
- `ExploitPlan` : plan d'exploitation proposé (commandes ou code), en attente de validation.
- `PhaseReport` : rapport d'une phase (ce qui a été trouvé, recommandation).
- `GraphState` : état partagé du graphe, persisté après chaque phase, accumule les résultats.

## Structure des fichiers
```
agent-hw/
  run.py            # point d'entrée, lance le graphe
  models.py         # modèles pydantic
  graph.py          # nœuds et transitions, les 6 phases
  agent.py          # agent pydantic-ai, persona, boucle react
  executor.py       # run(commande) en ssh ou uart, la seule main de l'agent
  guards.py         # scope, gate, confirmation, arrêt d'urgence
  .env              # clés, non versionné
```

## Persona de l'agent
Ingénieur sécurité et systèmes embarqués senior, 20 ans d'expérience. Travaille uniquement sur des cibles embarquées. Suit le workflow phase par phase, raisonne, exécute ses commandes via l'executor, et rend un rapport structuré typé à chaque étape.

## Conventions de travail avec le développeur
- Réponses en français, concises et directes, sans parenthèses, sans em dash.
- Pour le code : donner le bloc à remplacer puis le bloc corrigé lors d'une modification.
- Avancer pas à pas, une étape à la fois, attendre la validation avant de passer à la suite.
- Outils : `uv` pour l'environnement et les dépendances. Lancer le code avec `uv run`.