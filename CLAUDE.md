# Menu : la carte des restaurants en réalité augmentée

Dépôt public : tout ce qui est poussé ici est visible par tous. Chaque envoi sur main est publié aussitôt sur toutes les cartes (Workers Builds vers carte-ar.idir-chemmoul.workers.dev, et GitHub Pages). Les statistiques et le panneau d'administration sont dans un autre dépôt, Idirzz/dashboard.

- `index.html` : la carte, une seule page sans build ni bibliothèque (sauf model-viewer). Elle lit `src/<id>/resto.json`, affiche les modèles 3D servis par R2 (constante `MODELES`) et envoie les gestes au collecteur (constante `STATS`).
- `404.html` : renvoie `/<id>` vers `/?id=<id>`.
- `src/<id>/resto.json` : un restaurant par dossier, écrit par le pipeline et non à la main. Ids de 8 caractères parmi `abcdefghjkmnpqrstuvwxyz23456789`.
- `.github/workflows` et `.github/scripts` : les agents GitHub Actions appelés par Make. `convertir.yml` (agent 2) transforme les .usdz en .glb compressés dans une tâche sans aucun secret, puis `envoyer.py` les vérifie et les range dans R2 depuis une autre tâche ; `publier.yml` écrit le resto.json sur main et range les modèles de `import/` dans `<id>/`.
- `.assetsignore` : les fichiers jamais publiés sur le site. Tout nouveau fichier de travail à la racine doit y être ajouté.

## Commandes

- Vérifier les scripts : `python3 -m py_compile .github/scripts/*.py`
- Vérifier les resto.json : `python3 -c "import json,glob;[json.load(open(f,encoding='utf-8')) for f in glob.glob('src/*/resto.json')]"`
- Carte en local : `npx wrangler dev` à la racine, puis `http://localhost:8787/?id=s56b4et5` (Le Persil Têtu). Le collecteur refuse les gestes envoyés depuis localhost : ils ne faussent pas les statistiques.

## Règles du projet

- Répondre en français et tutoyer Idir. Il débute : expliquer pas à pas, sans jargon, et proposer des options avec un avis argumenté.
- Version du site : elle ne change que si Idir le décide. Les commits de nouveautés suivent la forme « Version x.y : … ».
- Aucune dépense : rien de payant n'est construit. Aucune bibliothèque sans l'accord d'Idir.
- Git : jamais d'envoi sans accord. Proposer un nom de commit et attendre celui d'Idir (« push » ou « good » sans nom vaut accord sur le nom proposé), puis envoyer directement sur main, sans branche ni pull request.
- Avant un envoi qui change la carte : captures Playwright en clair, en sombre et sur téléphone.
- Prévenir Idir avant toute opération lourde, et quand une étape casse temporairement le pipeline.
- Secrets : ne jamais afficher ni demander les jetons, la clé secrète ou les adresses des webhooks. Les journaux de GitHub Actions sont publics : rien de secret ne doit y être écrit.
- Les adresses workers.dev et github.io sont provisoires : ne jamais les imprimer sur un QR code.
- Les fichiers .usdz viennent de l'extérieur (formulaire Tally) : ne pas les ouvrir dans une étape qui détient des secrets.

## Pour en savoir plus

- Mémoire du projet (historique, décisions, Make, Tally) : https://claude.ai/artifact/J1U4Cyi48zRsU86kjnuEAD
- Audit sécurité et performance du 19 décembre, avec son plan d'action : https://claude.ai/artifact/1hLWPj7SpoiFE4RYuw1rLG
- Plan du MVP (Whiteboard) : https://claude.ai/artifact/E6o3iBwB5TKpSdD5FzxhrY
