"""Fonctions partagées par convertir.py, envoyer.py, publier.py et prevenir.py."""
import json
import os
import re
import subprocess
from pathlib import Path

RESULTAT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "resultat.json"
MODELES_CONVERTIS = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "modeles"  # de convertir.py à envoyer.py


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


BUCKET = "modeles"  # bucket R2 des modèles 3D : <id>/<plat>.glb, et import/<job>/ en attente
TYPE_GLB = "model/gltf-binary"
CACHE_GLB = "public, max-age=86400"


def r2():
    """Client R2 (compatible S3). Les clés viennent des secrets GitHub, jamais affichées."""
    import boto3
    from botocore.config import Config
    return boto3.client(
        "s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        config=Config(request_checksum_calculation="when_required",
                      response_checksum_validation="when_required",
                      retries={"max_attempts": 5, "mode": "standard"}))


def lister(client, prefixe):
    """Toutes les clés qui commencent par prefixe."""
    cles = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefixe):
        cles += [objet["Key"] for objet in page.get("Contents", [])]
    return cles


def envoyer(client, fichier, cle):
    client.upload_file(str(fichier), BUCKET, cle,
                       ExtraArgs={"ContentType": TYPE_GLB, "CacheControl": CACHE_GLB})


def supprimer(client, cles):
    for debut in range(0, len(cles), 1000):
        lot = [{"Key": cle} for cle in cles[debut:debut + 1000]]
        if lot:
            client.delete_objects(Bucket=BUCKET, Delete={"Objects": lot, "Quiet": True})


def lancer(fonction):
    """Exécute une étape et garde son résultat (ou son erreur) pour prevenir.py."""
    try:
        RESULTAT.write_text(json.dumps(fonction(), ensure_ascii=False), "utf-8")
    except Probleme as probleme:
        RESULTAT.write_text(json.dumps({"message": str(probleme)}, ensure_ascii=False), "utf-8")
        raise SystemExit(f"Arrêt : {probleme}")
