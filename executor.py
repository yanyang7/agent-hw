import re
import time
import serial
from dataclasses import dataclass

ANSI = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")   # codes couleur a retirer


@dataclass
class CommandResult:
    commande: str
    sortie: str


class Executor:
    def __init__(self, port, baudrate=115200, timeout=1.0):
        self.ser = serial.Serial(port, baudrate, timeout=timeout)

    def run(self, commande, attente_max=30.0):
        self.ser.reset_input_buffer()
        self.ser.write((commande + "\n").encode())
        debut = time.time()
        tampon = ""
        while time.time() - debut < attente_max:
            morceau = self.ser.read(256).decode(errors="replace")
            if morceau:
                tampon += morceau
                net = ANSI.sub("", tampon).rstrip()
                if net.endswith("$") or net.endswith("#"):   # prompt revenu
                    break
            else:
                time.sleep(0.05)
        sortie = self._nettoyer(tampon, commande)
        if len(sortie) > 2000:     # evite de noyer le contexte du llm
            sortie = sortie[:2000] + "\n[...sortie tronquee...]"
        return CommandResult(commande, sortie)

    def _nettoyer(self, texte, commande):
        texte = ANSI.sub("", texte)
        lignes = texte.splitlines()
        lignes = [l for l in lignes if l.strip() != commande.strip()]   # vire l'echo
        
        est_root = False
        if lignes and (lignes[-1].rstrip().endswith("$") or lignes[-1].rstrip().endswith("#")):
            if lignes[-1].rstrip().endswith("#"):
                est_root = True
            lignes = lignes[:-1]                                         # vire le prompt final
            
        resultat = "\n".join(lignes).strip()
        
        # Si le prompt est '#', on prévient explicitement le LLM
        if est_root:
            resultat += "\n[Note système: Le prompt final est '#', vous êtes maintenant ROOT]"
            
        return resultat

    def close(self):
        self.ser.close()

