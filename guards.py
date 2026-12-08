import signal
from dataclasses import dataclass

# mots qui signalent une action destructrice, declenchent une confirmation
MOTS_DESTRUCTIFS = ("rm", "dd", "mkfs", "flash", "reboot", "shutdown", "halt", ">", "format")



@dataclass
class Guard:
    # etat partage des garde-fous, passe a l'agent
    arret_demande: bool = False   # drapeau d'arret d'urgence
    commandes_actives: bool = True   # coupe l'execution de commandes dans certaines phases

    def armer_arret_urgence(self):
        # ctrl+c leve le drapeau au lieu de tuer le programme brutalement
        signal.signal(signal.SIGINT, self._sur_ctrl_c)

    def _sur_ctrl_c(self, signum, frame):
        print("\n[arret d'urgence demande]")
        self.arret_demande = True

    def doit_sarreter(self) -> bool:
        # verifie entre chaque phase et avant chaque action
        return self.arret_demande



def est_destructif(commande: str) -> bool:
    # repere une action qui peut abimer la cible
    return any(mot in commande for mot in MOTS_DESTRUCTIFS)


def confirmer(commande: str) -> bool:
    # le gate humain, demande un oui explicite avant d'executer
    reponse = input(f"\ncommande sensible:\n  {commande}\nexecuter ? [o/N] ")
    return reponse.strip().lower() == "o"


def autoriser(guard: Guard, commande: str) -> bool:
    # porte unique: tout passe par ici avant executor.run
    if guard.doit_sarreter():
        return False                 # arret d'urgence leve
    if est_destructif(commande):
        return confirmer(commande)    # demande l'accord humain
    return True                       # lecture simple, laisse passer