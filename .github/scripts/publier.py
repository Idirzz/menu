"""Agent 4 : copie les modèles dans R2 sous <id>/, puis envoie src/<id>/resto.json sur main."""
import json
import secrets
import subprocess
from pathlib import Path

from commun import BUCKET, Probleme, git, lancer, lire_demande, lister, r2, supprimer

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


def ids_existants():
    git("fetch", "--depth", "1", "origin", "+refs/heads/main:refs/remotes/origin/main")
    git("reset", "--hard", "origin/main")
    return {d.name for d in Path("src").iterdir()}


def main():
    demande = lire_demande()
    job, resto = demande["job"], demande["resto"]
    client = r2()
    prefixe = f"import/{job}/"
    attente = lister(client, prefixe)
    if not attente:
        raise Probleme("Les modèles de cet import sont introuvables (déjà publié, ou plus de 7 jours d'attente ?).")
    presents = {cle[len(prefixe):] for cle in attente}
    demandes = {plat["modele"] for plats in resto["carte"].values() for plat in plats}
    if presents != demandes:
        raise Probleme("Le JSON et les .glb ne correspondent pas : " + ", ".join(sorted(presents ^ demandes)))

    # Les modèles sont copiés à leur place définitive (<id>/) avant que le restaurant apparaisse.
    identifiant = nouvel_id(ids_existants() | {c.split("/")[0] for c in lister(client, "")})
    for nom in sorted(presents):
        client.copy_object(Bucket=BUCKET, Key=f"{identifiant}/{nom}",
                           CopySource={"Bucket": BUCKET, "Key": prefixe + nom})

    for essai in range(5):
        if essai and identifiant in ids_existants():
            raise Probleme(f"L'id {identifiant} a été pris entre-temps : relancer la publication.")
        Path("src", identifiant).mkdir(parents=True, exist_ok=True)
        Path("src", identifiant, "resto.json").write_text(mettre_en_forme(resto), "utf-8")
        git("add", f"src/{identifiant}")
        git("commit", "-m", f"Ajout du restaurant {resto['nom']} ({identifiant})")
        try:
            git("push", "origin", "HEAD:refs/heads/main")
        except subprocess.CalledProcessError:
            continue  # quelqu'un a modifié main entre-temps : on repart de la nouvelle version
        supprimer(client, attente)
        return {"id": identifiant, "url": SITE + identifiant}
    raise Probleme("Impossible d'envoyer le dossier sur main après 5 essais.")


if __name__ == "__main__":
    lancer(main)
