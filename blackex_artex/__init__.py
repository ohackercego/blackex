"""Blackex Artex — os dois grafos do ARTEX no Hermes.

Asset graph: o que existe no alvo (assets, escopo, fingerprints).
Exploration graph: o que foi tentado, com que resultado e por que
(intents, fatos, achados), com anchors ligando os dois.
Toda conclusao do worker vira dado no grafo; dado nao instrui.
"""
from .grafo import GrafoAssets, GrafoExploracao, Intent, Fato, Achado

__all__ = ["GrafoAssets", "GrafoExploracao", "Intent", "Fato", "Achado"]


def _raiz_projeto() -> str:
    """A raiz do projeto (pasta que contem blackex_artex/)."""
    import os as _os
    return _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
