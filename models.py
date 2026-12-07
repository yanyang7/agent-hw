from pydantic import BaseModel, Field
from typing import Literal

# valeurs fermees : le llm ne peut choisir que dans ces listes, pas inventer
Bus = Literal["usb", "uart", "jtag", "swd", "spi", "i2c", "gpio", "autre"]
Severite = Literal["info", "faible", "moyenne", "haute", "critique"]
TypeMenace = Literal["physique", "logique"]
Phase = Literal["reconnaissance", "analyse", "raisonnement", "exploitation", "rapport"]


class Device(BaseModel):
    # un peripherique ou une interface detecte pendant la reconnaissance
    bus: Bus                                    # sur quel bus il a ete vu
    identifiant: str = Field(description="adresse, port ou vid:pid")
    details: str = Field(default="", description="infos brutes lues")


class VulnFinding(BaseModel):
    # une piste de vulnerabilite trouvee pendant l'analyse
    cible: str = Field(description="device ou interface concerne")
    type_menace: TypeMenace                     # physique ou logique
    description: str                            # ce qui ne va pas, en clair
    severite: Severite = "info"                 # a quel point c'est grave
    cve: str | None = None                      # reference cve si connue


class ExploitPlan(BaseModel):
    # un plan d'action propose, bloque tant qu'il n'est pas valide
    finding: VulnFinding                        # la faille visee
    commandes: list[str] = Field(default_factory=list, description="commandes ou code proposes")
    destructif: bool = Field(default=False, description="vrai si ecriture, flash ou reset")
    valide: bool = Field(default=False, description="accord humain donne")  # le gate


class PhaseReport(BaseModel):
    # le compte rendu d'une phase du workflow
    phase: Phase                                # quelle phase a produit ce rapport
    resume: str = Field(description="ce qui a ete trouve")
    recommandation: str = ""                    # quoi faire ensuite


class GraphState(BaseModel):
    # l'etat partage, passe de noeud en noeud et persiste apres chaque phase
    cible: str = Field(description="adresse de la cible autorisee")  # scope, verifie partout
    devices: list[Device] = Field(default_factory=list)      # rempli en reconnaissance
    findings: list[VulnFinding] = Field(default_factory=list)  # rempli en analyse
    plans: list[ExploitPlan] = Field(default_factory=list)   # rempli au raisonnement
    rapports: list[PhaseReport] = Field(default_factory=list)  # un par phase
    arret_demande: bool = Field(default=False, description="drapeau d'arret d'urgence")