"""Agent 2 : télécharge les .usdz, les convertit en .glb compressés et les dépose dans R2 sous import/<job>/.
Les .usdz ne quittent jamais le dossier temporaire : ils disparaissent avec la machine."""
import json
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import bpy
from mathutils import Vector

from commun import Probleme, envoyer, lancer, lire_demande, lister, r2, supprimer, verifier_slug

PROTOCOLE = "https://"
TAILLE_MAX = 95 * 1024 * 1024  # GitHub refuse les fichiers de plus de 100 Mo


def telecharger(url, fichier):
    if not url.startswith(PROTOCOLE):
        raise Probleme(f"Adresse de téléchargement invalide pour {fichier.name}.")
    url = urllib.parse.quote(url, safe="%/:?&=#+,;~!$'()*@[]")  # accents et espaces éventuels
    requete = urllib.request.Request(url, headers={"User-Agent": "import-menu"})
    try:
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            contenu = reponse.read(TAILLE_MAX + 1)
    except OSError as erreur:
        raise Probleme(f"Téléchargement impossible : {fichier.name} ({erreur}).")
    if len(contenu) > TAILLE_MAX:
        raise Probleme(f"{fichier.name} dépasse 95 Mo.")
    if contenu[:4] != b"PK\x03\x04":  # un .usdz est une archive zip
        raise Probleme(f"{fichier.name} n'est pas un vrai fichier .usdz.")
    fichier.write_bytes(contenu)


def dimensions_cm():
    """Largeur, hauteur et profondeur du plat, pour repérer une erreur d'échelle."""
    points = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box]
    if not points:
        return None
    x, y, z = (round((max(p[i] for p in points) - min(p[i] for p in points)) * 100, 1) for i in range(3))
    return x, z, y


def retablir_occlusion(glb):
    """Blender oublie la carte d'occlusion. Dans une texture « ORM », elle est dans le même
    fichier que la rugosité et le métal : il suffit de la déclarer dans l'en-tête du .glb."""
    contenu = glb.read_bytes()
    taille = struct.unpack("<I", contenu[12:16])[0]
    entete = json.loads(contenu[20:20 + taille])
    for matiere in entete.get("materials", []):
        texture = matiere.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture")
        if not texture or "occlusionTexture" in matiere:
            continue
        image = entete["images"][entete["textures"][texture["index"]]["source"]]
        if "orm" in image.get("name", "").lower():
            matiere["occlusionTexture"] = dict(texture)
    nouveau = json.dumps(entete, ensure_ascii=False, separators=(",", ":")).encode()
    nouveau += b" " * (-len(nouveau) % 4)
    reste = contenu[20 + taille:]
    glb.write_bytes(b"glTF" + struct.pack("<II", 2, 20 + len(nouveau) + len(reste))
                    + struct.pack("<I", len(nouveau)) + b"JSON" + nouveau + reste)


def lire_opacites(usdz):
    """Opacité des matières transparentes du .usdz (verres, glaçons…), lue par opacites.py."""
    script = Path(__file__).with_name("opacites.py")
    try:
        sortie = subprocess.run([sys.executable, str(script), str(usdz)], check=True,
                                capture_output=True, text=True, timeout=120).stdout
        return json.loads(sortie.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {}  # sans cette information, le modèle reste opaque : ce n'est pas bloquant


def retablir_transparence(glb, opacites):
    """Blender garde les matières transparentes opaques : on remet leur opacité dans le .glb."""
    if not opacites:
        return
    contenu = glb.read_bytes()
    taille = struct.unpack("<I", contenu[12:16])[0]
    entete = json.loads(contenu[20:20 + taille])
    for matiere in entete.get("materials", []):
        nom = matiere.get("name", "")
        opacite = opacites.get(nom, opacites.get(nom.rsplit(".", 1)[0]))  # Blender ajoute parfois .001
        if opacite is None:
            continue
        pbr = matiere.setdefault("pbrMetallicRoughness", {})
        couleur = list(pbr.get("baseColorFactor", [1, 1, 1, 1]))
        couleur[3] = opacite
        pbr["baseColorFactor"] = couleur
        matiere["alphaMode"] = "BLEND"
    nouveau = json.dumps(entete, ensure_ascii=False, separators=(",", ":")).encode()
    nouveau += b" " * (-len(nouveau) % 4)
    reste = contenu[20 + taille:]
    glb.write_bytes(b"glTF" + struct.pack("<II", 2, 20 + len(nouveau) + len(reste))
                    + struct.pack("<I", len(nouveau)) + b"JSON" + nouveau + reste)


def compresser(glb):
    """Géométrie compressée (Draco) et textures en WebP de 1024 px au plus.
    Testé le 18 décembre 2026 sur le Persil Têtu : 27,5 Mo devenus 3,3 Mo, sans différence visible."""
    compresse = glb.with_name(glb.stem + ".compresse.glb")
    commande = ["gltf-transform", "optimize", str(glb), str(compresse),
                "--compress", "draco", "--simplify", "false",
                "--texture-compress", "webp", "--texture-size", "1024"]
    try:
        subprocess.run(commande, check=True, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as erreur:
        detail = getattr(erreur, "stderr", "") or getattr(erreur, "stdout", "") or str(erreur)
        raise Probleme(f"Compression impossible : {glb.name} ({detail.strip()[-300:]}).")
    compresse.replace(glb)


def convertir(usdz, glb):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.wm.usd_import(filepath=str(usdz), import_textures_mode="IMPORT_PACK")
        taille = dimensions_cm()
        if taille is None:
            raise Probleme(f"{usdz.name} ne contient aucun objet 3D.")
        bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True)
    except RuntimeError as erreur:
        raise Probleme(f"Conversion impossible : {usdz.name} ({erreur}).")
    retablir_occlusion(glb)
    retablir_transparence(glb, lire_opacites(usdz))
    avant = glb.stat().st_size
    compresser(glb)
    if glb.stat().st_size > TAILLE_MAX:
        raise Probleme(f"{glb.name} dépasse 95 Mo après conversion.")
    return taille, avant


def main():
    demande = lire_demande()
    if not demande.get("fichiers"):
        raise Probleme("Aucun fichier à convertir.")
    with tempfile.TemporaryDirectory() as temporaire:
        entree, sortie = Path(temporaire, "usdz"), Path(temporaire, "glb")
        entree.mkdir()
        (sortie / "modeles").mkdir(parents=True)
        resume = []
        for fichier in demande["fichiers"]:
            slug = verifier_slug(fichier["slug"])
            usdz, glb = entree / f"{slug}.usdz", sortie / "modeles" / f"{slug}.glb"
            telecharger(fichier["url"], usdz)
            (largeur, hauteur, profondeur), avant = convertir(usdz, glb)
            usdz.unlink()
            resume.append(f"{glb.name} : {largeur} x {hauteur} x {profondeur} cm, "
                          f"{glb.stat().st_size / 1e6:.1f} Mo (au lieu de {avant / 1e6:.1f} Mo)")

        # Les .glb attendent la validation dans R2, sous import/<job>/ : le dépôt n'est pas touché.
        # Un import jamais validé est effacé par la règle de cycle de vie du bucket (7 jours).
        client = r2()
        prefixe = f"import/{demande['job']}/"
        supprimer(client, lister(client, prefixe))  # restes d'un essai précédent du même import
        for glb in sorted((sortie / "modeles").glob("*.glb")):
            envoyer(client, glb, prefixe + glb.name)
    return {"resume": "\n".join(resume)}


if __name__ == "__main__":
    lancer(main)
