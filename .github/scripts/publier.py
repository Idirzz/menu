"""Agent 4 : crée src/<id>/ avec resto.json et modeles/, puis l'envoie sur main."""
import json
import secrets
import subprocess
from pathlib import Path

from commun import Probleme, git, lancer, lire_demande

SITE = "https://idirzz.github.io/menu/"
# Minuscules et chiffres seulement (index.html met l'id en minuscules), sans 0 o 1 l i.
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def nouvel_id(existants):
    while True:
        identifiant = "".join(secrets.choice(ALPHABET) for _ in range(8))
        if identifiant not in existants:
            return identifiant


ORDRE = ["entrees", "plats", "desserts"]  # ordre des onglets du site


def mettre_en_forme(resto):
    """Même présentation que les resto.json existants : un plat par ligne.
    GitHub range les clés reçues par ordre alphabétique : on remet l'ordre de la carte."""
    carte = resto["carte"]
    ordre = [c for c in ORDRE if c in carte] + sorted(c for c in carte if c not in ORDRE)
    # Langues dans l'ordre du restaurateur (liste "langues"), puis celles trouvées dans les plats.
    langues = [l for l in resto.get("langues", []) if isinstance(l, str)]
    for plats in carte.values():
        for plat in plats:
            langues += [l for l in plat["nom"] if l not in langues]
    def ligne(plat):
        noms = ", ".join(f"{json.dumps(l)}: {json.dumps(plat['nom'][l], ensure_ascii=False)}"
                         for l in langues if l in plat["nom"])
        return f'      {{ "nom": {{ {noms} }}, "modele": {json.dumps(plat["modele"])} }}'

    categories = []
    for categorie, plats in ((c, carte[c]) for c in ordre):
        lignes = ",\n".join(ligne(plat) for plat in plats)
        categories.append(f"    {json.dumps(categorie)}: " + (f"[\n{lignes}\n    ]" if plats else "[]"))
    return (f'{{\n  "nom": {json.dumps(resto["nom"], ensure_ascii=False)},\n'
            f'  "langues": {json.dumps(langues)},\n  "carte": {{\n'
            + ",\n".join(categories) + "\n  }\n}\n")


def main():
    demande = lire_demande()
    job, resto = demande["job"], demande["resto"]
    branche = f"refs/heads/import/{job}"
    if not git("ls-remote", "origin", branche):
        raise Probleme("Les modèles de cet import sont introuvables (déjà publié ?).")

    for _ in range(5):
        git("fetch", "--depth", "1", "origin", "+refs/heads/main:refs/remotes/origin/main",
            f"+{branche}:refs/remotes/origin/modeles-importes")
        git("reset", "--hard", "origin/main")

        presents = {Path(f).name for f in git("ls-tree", "-r", "--name-only", "origin/modeles-importes").splitlines()}
        demandes = {plat["modele"] for plats in resto["carte"].values() for plat in plats}
        if presents != demandes:
            raise Probleme("Le JSON et les .glb ne correspondent pas : "
                           + ", ".join(sorted(presents ^ demandes)))

        identifiant = nouvel_id({d.name for d in Path("src").iterdir()})
        git("read-tree", f"--prefix=src/{identifiant}/", "-u", "origin/modeles-importes")
        Path("src", identifiant, "resto.json").write_text(mettre_en_forme(resto), "utf-8")
        git("add", f"src/{identifiant}")
        git("commit", "-m", f"Ajout du restaurant {resto['nom']} ({identifiant})")
        try:
            git("push", "origin", "HEAD:refs/heads/main")
        except subprocess.CalledProcessError:
            continue  # quelqu'un a modifié main entre-temps : on repart de la nouvelle version
        git("push", "origin", "--delete", branche)
        return {"id": identifiant, "url": SITE + identifiant}
    raise Probleme("Impossible d'envoyer le dossier sur main après 5 essais.")


if __name__ == "__main__":
    lancer(main)
