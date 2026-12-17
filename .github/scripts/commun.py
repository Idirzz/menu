"""Fonctions partagées par convertir.py, publier.py et prevenir.py."""
import json
import os
import re
import subprocess
from pathlib import Path

RESULTAT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "resultat.json"


class Probleme(Exception):
    """Erreur à renvoyer telle quelle à la personne qui suit l'import."""


def lire_demande():
    """Données envoyées par Make. Elles sont lues dans le fichier de l'événement, jamais
    dans une variable d'environnement : les logs d'un dépôt public sont publics."""
    demande = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))["client_payload"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", demande.get("job", "")):
        raise Probleme("Numéro d'import (job) absent ou invalide.")
    return demande


def verifier_slug(slug):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug or ""):
        raise Probleme(f"Nom de fichier invalide : {slug!r}")
    return slug


def git(*arguments, **options):
    commande = ["git", "-c", "user.name=github-actions[bot]",
                "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com", *arguments]
    return subprocess.run(commande, check=True, text=True, stdout=subprocess.PIPE, **options).stdout.strip()


def lancer(fonction):
    """Exécute une étape et garde son résultat (ou son erreur) pour prevenir.py."""
    try:
        RESULTAT.write_text(json.dumps(fonction(), ensure_ascii=False), "utf-8")
    except Probleme as probleme:
        RESULTAT.write_text(json.dumps({"message": str(probleme)}, ensure_ascii=False), "utf-8")
        raise SystemExit(f"Arrêt : {probleme}")
