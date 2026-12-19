"""Agent 2, seconde moitié : envoie dans R2 les .glb produits par convertir.py.
Tourne dans une tâche à part, la seule qui détient les clés R2 : les .usdz venus du formulaire
ne sont jamais ouverts là où se trouvent les secrets. Les .glb reçus sont donc vérifiés ici."""
import json

from commun import MODELES_CONVERTIS, RESULTAT, Probleme, envoyer, lancer, lire_demande, lister, r2, supprimer, verifier_slug

TAILLE_MAX = 95 * 1024 * 1024


def main():
    demande = lire_demande()
    resultat = json.loads(RESULTAT.read_text("utf-8"))
    attendus = {verifier_slug(fichier["slug"]) + ".glb" for fichier in demande.get("fichiers", [])}
    glbs = sorted(MODELES_CONVERTIS.glob("*.glb"))
    if not attendus or {glb.name for glb in glbs} != attendus:
        raise Probleme("Les modèles convertis ne correspondent pas aux fichiers demandés.")
    for glb in glbs:
        if glb.stat().st_size > TAILLE_MAX or glb.read_bytes()[:4] != b"glTF":
            raise Probleme(f"{glb.name} n'est pas un modèle .glb valide.")

    # Les .glb attendent la validation dans R2, sous import/<job>/ : le dépôt n'est pas touché.
    # Un import jamais validé est effacé par la règle de cycle de vie du bucket (7 jours).
    client = r2()
    prefixe = f"import/{demande['job']}/"
    supprimer(client, lister(client, prefixe))  # restes d'un essai précédent du même import
    for glb in glbs:
        envoyer(client, glb, prefixe + glb.name)
    return resultat


if __name__ == "__main__":
    lancer(main)
