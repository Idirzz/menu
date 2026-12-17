"""Envoie le résultat de l'étape à l'orchestrateur Make. Usage : prevenir.py converti|publie"""
import json
import os
import sys
import urllib.request

from commun import RESULTAT, lire_demande

resultat = json.loads(RESULTAT.read_text("utf-8")) if RESULTAT.exists() else {}
reussi = os.environ["STATUT"] == "success"
evenement = {"cle": os.environ["MAKE_CLE"], "job": lire_demande()["job"],
             "type": sys.argv[1] if reussi else "erreur", **resultat}
if not reussi:
    evenement.setdefault("message", "Erreur inattendue.")
    evenement["message"] += "\nDétails : {GITHUB_SERVER_URL}/{GITHUB_REPOSITORY}/actions/runs/{GITHUB_RUN_ID}".format(**os.environ)

requete = urllib.request.Request(os.environ["MAKE_WEBHOOK"], json.dumps(evenement).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "import-menu"})
with urllib.request.urlopen(requete, timeout=60) as reponse:
    print("Make prévenu :", evenement["type"], reponse.status)
