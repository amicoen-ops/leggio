"""Correzioni di compatibilita' per madmom 0.16.1 con Python >= 3.10 e numpy >= 2.

madmom 0.16.1 usa alias rimossi (`collections.MutableSequence`, `np.float`, ...) e un
`np.asarray` su liste irregolari che con numpy 2 da' errore. Uso:

    from leggio import compat
    compat.applica_alias()                      # PRIMA di importare madmom
    from madmom.features.downbeats import DBNDownBeatTrackingProcessor, RNNDownBeatProcessor
    battiti = compat.battiti_madmom(wav)        # matrice (tempo_s, numero_battito_nella_battuta)
"""
from __future__ import annotations

import collections
import collections.abc
import itertools

import numpy as np


def applica_alias() -> None:
    for n in ("MutableSequence", "Iterable", "Callable", "Mapping", "MutableMapping"):
        if not hasattr(collections, n):
            setattr(collections, n, getattr(collections.abc, n))
    for n, t in (("float", float), ("int", int), ("bool", bool), ("object", object)):
        if n not in vars(np):
            setattr(np, n, t)


def dbn_downbeat(proc, act) -> np.ndarray:
    """Come `DBNDownBeatTrackingProcessor.process` (correct=True) ma senza np.asarray su liste irregolari."""
    from madmom.features.downbeats import _process_dbn

    act = np.asarray(act)
    risultati = list(map(_process_dbn, zip(proc.hmms, itertools.repeat(act))))
    best = int(np.argmax([r[1] for r in risultati]))
    path = risultati[best][0]
    st = proc.hmms[best].transition_model.state_space
    om = proc.hmms[best].observation_model
    numeri = st.state_positions[path].astype(int) + 1
    in_battito = (om.pointers[path] >= 1).astype(int)
    idx = np.nonzero(np.diff(in_battito))[0] + 1
    if in_battito[0]:
        idx = np.r_[0, idx]
    if in_battito[-1]:
        idx = np.r_[idx, in_battito.size]
    battiti = np.array([int(np.argmax(act[a:b])) // 2 + a for a, b in idx.reshape((-1, 2))], dtype=int)
    return np.vstack((battiti / float(proc.fps), numeri[battiti])).T


def battiti_madmom(wav) -> np.ndarray:
    """Battiti e numero del battito nella battuta (3 o 4 battiti per battuta).

    Con madmom da git (0.17.dev0, scelto) la chiamata nativa funziona; con 0.16.1 serve la correzione."""
    applica_alias()
    from madmom.features.downbeats import DBNDownBeatTrackingProcessor, RNNDownBeatProcessor

    act = RNNDownBeatProcessor()(str(wav))
    proc = DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100)
    try:
        return np.asarray(proc(act))
    except ValueError:  # madmom 0.16.1 + numpy 2
        return dbn_downbeat(proc, act)
