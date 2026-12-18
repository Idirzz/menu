"""Lit l'opacité des matières d'un .usdz et l'affiche en JSON : {"verre": 0.22, ...}.
Blender repère les matières transparentes mais oublie leur valeur : convertir.py la remet ensuite.
Lancé à part (bibliothèque usd-core), pour ne pas mélanger avec la version d'USD intégrée à Blender.
Usage : python opacites.py fichier.usdz"""
import json
import sys

from pxr import Usd, UsdShade

scene = Usd.Stage.Open(sys.argv[1])  # gardée en variable : sinon la scène disparaît pendant la lecture
opacites = {}
for prim in scene.Traverse():
    if not prim.IsA(UsdShade.Material):
        continue
    surface = UsdShade.Material(prim).ComputeSurfaceSource()[0]
    entree = surface.GetInput("opacity") if surface else None
    if entree and not entree.HasConnectedSource():
        valeur = entree.Get()
        if valeur is not None and 0 <= valeur < 1:
            opacites[prim.GetName()] = round(float(valeur), 3)
print(json.dumps(opacites))
