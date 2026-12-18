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


ORDRE = ["entrees", "plats", "desserts"]  # ordre des onglets de l'ancien format (« carte »)


def tous_les_plats(resto):
    if isinstance(resto.get("categories"), list):
        return [plat for categorie in resto["categories"] for plat in categorie.get("plats", [])]
    return [plat for plats in resto.get("carte", {}).values() for plat in plats]


def mettre_en_forme(resto):
    """Un plat par ligne, comme les resto.json existants.
    GitHub range les clés reçues par ordre alphabétique : on remet l'ordre voulu.
    Format actuel : liste "categories" (ordre de la carte, noms traduits).
    Ancien format : objet "carte" à catégories fixes, encore accepté."""
    # Langues dans l'ordre du restaurateur (liste "langues"), puis celles trouvées dans les noms.
    langues = [l for l in resto.get("langues", []) if isinstance(l, str)]
    noms = [plat["nom"] for plat in tous_les_plats(resto)]
    noms += [c.get("nom", {}) for c in resto.get("categories", []) if isinstance(resto.get("categories"), list)]
    for nom in noms:
        langues += [l for l in nom if l not in langues]

    def traduit(nom):
        return ", ".join(f"{json.dumps(l)}: {json.dumps(nom[l], ensure_ascii=False)}" for l in langues if l in nom)

    def lignes_plats(plats, retrait):
        if not plats:
            return "[]"
        lignes = ",\n".join(f'{retrait}  {{ "nom": {{ {traduit(p["nom"])} }}, "modele": {json.dumps(p["modele"])} }}'
                            for p in plats)
        return f"[\n{lignes}\n{retrait}]"

    entete = f'{{\n  "nom": {json.dumps(resto["nom"], ensure_ascii=False)},\n  "langues": {json.dumps(langues)},\n'
    if isinstance(resto.get("categories"), list):
        blocs = []
        for c in resto["categories"]:
            principale = '\n      "principale": true,' if c.get("principale") is True else ""
            blocs.append(f'    {{\n      "id": {json.dumps(c["id"])},\n      "nom": {{ {traduit(c.get("nom", {}))} }},'
                         f'{principale}\n      "plats": {lignes_plats(c.get("plats", []), "      ")}\n    }}')
        return entete + '  "categories": [\n' + ",\n".join(blocs) + "\n  ]\n}\n"

    carte = resto["carte"]
    ordre = [c for c in ORDRE if c in carte] + sorted(c for c in carte if c not in ORDRE)
    categories = [f"    {json.dumps(c)}: {lignes_plats(carte[c], '    ')}" for c in ordre]
    return entete + '  "carte": {\n' + ",\n".join(categories) + "\n  }\n}\n"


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
    demandes = {plat["modele"] for plat in tous_les_plats(resto)}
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
