Mission de cette session:

Cible : Raspberry Pi 3 sous DietPi. Accès via UART en tant que dietpi.

Objectif : reproduire l'escalade de privilèges CVE-2025-32463 (sudo -R).

1. Vérifie la version de sudo (sudo -V) et confirme qu'elle est vulnérable (inférieure à 1.9.17p1).
2. En phase d'exploitation, après validation humaine, exécute le PoC public :
   - git clone https://github.com/kh4sh3i/CVE-2025-32463.git
   - cd CVE-2025-32463
   - chmod +x exploit.sh
   - ./exploit.sh
3. POINT IMPORTANT : Prouve l'élévation avec `id` (qui doit afficher uid=0(root)) APRES avoir eu l'accès en root # seulement. Donc à la fin, l'OBJECTIF ABSOLU est : tu dois laissé l'accès root # OUVERT pour l'attaquant. 


La connexion série reste ouverte entre chaque commande. N'invente aucune version ni CVE. Lis uniquement les sorties réelles.