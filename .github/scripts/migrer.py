"""Copie les modèles des restaurants du dépôt (src/<id>/modeles/*.glb) vers R2 (<id>/<plat>.glb).
Lancé à la main depuis l'onglet Actions. Peut être relancé sans risque : il remplace les fichiers."""
from pathlib import Path

from commun import envoyer, lister, r2

client = r2()
total = 0
for glb in sorted(Path("src").glob("*/modeles/*.glb")):
    identifiant = glb.parent.parent.name
    cle = f"{identifiant}/{glb.name}"
    envoyer(client, glb, cle)
    total += 1
    print(f"{cle} : {glb.stat().st_size / 1e6:.1f} Mo")

restaurants = sorted({p.parent.name for p in Path("src").glob("*/resto.json")})
manquants = []
for identifiant in restaurants:
    attendus = {f"{identifiant}/{g.name}" for g in Path("src", identifiant, "modeles").glob("*.glb")}
    manquants += sorted(attendus - set(lister(client, f"{identifiant}/")))
if manquants:
    raise SystemExit("Absents de R2 après l'envoi : " + ", ".join(manquants))
print(f"{total} modèles envoyés sur R2 pour {len(restaurants)} restaurants, tous vérifiés.")
