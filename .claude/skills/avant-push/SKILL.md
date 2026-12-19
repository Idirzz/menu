---
name: avant-push
description: Vérifications avant d'envoyer la carte ou les scripts sur main (relecture, contrôles, captures, nom de commit proposé). Lancé par Idir avec /avant-push.
disable-model-invocation: true
---

Prépare l'envoi sur main, sans rien envoyer avant l'accord d'Idir. Réponds en français et tutoie-le. Rappelle-lui que ce dépôt est public et que chaque envoi sur main est publié aussitôt sur toutes les cartes.

1. Lis `git status` et `git diff`. Résume ce qui change, fichier par fichier, en mots simples. Signale tout secret, jeton, adresse de webhook ou e-mail qui ne devrait pas être là, et arrête-toi si tu en trouves.
2. Si un nouveau fichier de travail est à la racine, vérifie qu'il est dans `.assetsignore`, sinon il serait publié sur le site.
3. Lance `python3 -m py_compile .github/scripts/*.py` et vérifie que chaque `src/*/resto.json` se lit en JSON. Arrête-toi en cas d'erreur.
4. Si `index.html` ou `404.html` change : lance `npx wrangler dev` à la racine, ouvre `http://localhost:8787/?id=s56b4et5` avec Playwright et prends trois captures : clair, sombre, téléphone (390 px de large). Montre-les à Idir.
5. Si la nouveauté change ce que voient les clients, demande à Idir s'il veut changer de version. Ne change jamais la version sans lui.
6. Propose un nom de commit court, en français. Attends sa réponse : son propre nom, ou « push » ou « good » qui valent accord sur le tien.
7. Après son accord seulement : commit, puis `git push origin HEAD:main`.
