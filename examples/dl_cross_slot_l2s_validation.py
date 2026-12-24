"""Validate the MIB link-to-system abstraction of the coverage-mode PDSCH
(engine/coverage.py) against the bit-true link simulator: for each scheme,
the BLER the abstraction predicts from every realisation's bit SINRs vs the
BLER the LDPC decoder measures, on the same realisations, for several
scales of the channel-estimation error variance.

    python examples/dl_cross_slot_l2s_validation.py --n-tb 400 --jobs 4 \
        --out results/dl_cross_slot/l2s_validation.json
"""

from __future__ import annotations

import argparse
import json
import os
from multiprocessing import Pool

import numpy as np

from nrsls.lls.cross_slot_pdsch import (L2S_CE_WEIGHTS, BlerCurve, LinkConfig,
                                        one_slot_tbs, simulate_bler, standard_schemes)

CASES = [("mcs2_3kmh_idealce", 2, 3.0, True), ("mcs9_3kmh_idealce", 9, 3.0, True),
         ("mcs2_3kmh", 2, 3.0, False), ("mcs2_120kmh", 2, 120.0, False),
         ("mcs5_3kmh", 5, 3.0, False), ("mcs5_120kmh", 5, 120.0, False),
         ("mcs9_3kmh", 9, 3.0, False), ("mcs9_120kmh", 9, 120.0, False)]


def snr_at(snr, bler, target=0.1):
    return BlerCurve("", np.asarray(snr), np.asarray(bler), None, 0, 0, 0, 0
                     ).required_snr_db(target)


def run(args):
    (name, mcs, speed, ideal), lls, n_tb = args
    ref = json.load(open(os.path.join(lls, name + ".json")))
    grids = [c["snr_db"] for c in ref["curves"]]
    cfg = LinkConfig(speed_kmh=speed, ideal_ce=ideal)
    cfg.tbs = one_slot_tbs(cfg, mcs)
    curves = simulate_bler(cfg, standard_schemes(), grids, n_tb, seed=11, predict=True)
    rows = []
    for c in curves:
        sim = snr_at(c.snr_db, c.bler)
        pred = [snr_at(c.snr_db, p) for p in c.extra["l2s_bler"]]
        rows.append(dict(scheme=c.scheme, snr_db=c.snr_db.tolist(), bler=c.bler.tolist(),
                         l2s=c.extra["l2s_bler"].tolist(), ce_weights=list(L2S_CE_WEIGHTS),
                         snr10_sim=sim, snr10_l2s=pred))
    lines = [name]
    for r in rows:
        err = " ".join(f"{p - r['snr10_sim']:+.2f}" for p in r["snr10_l2s"])
        lines.append(f"  {r['scheme']:24s} sim {r['snr10_sim']:6.2f}  L2S error "
                     f"(kappa {L2S_CE_WEIGHTS}) {err}")
    print("\n".join(lines), flush=True)
    return name, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lls", default="results/dl_cross_slot")
    ap.add_argument("--n-tb", type=int, default=400)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out", default="results/dl_cross_slot/l2s_validation.json")
    ap.add_argument("--only", default=None, help="comma-separated case names")
    a = ap.parse_args()
    todo = [(c, a.lls, a.n_tb) for c in CASES
            if not a.only or c[0] in a.only.split(",")]
    if a.jobs > 1:
        with Pool(a.jobs) as p:
            res = dict(p.map(run, todo, chunksize=1))
    else:
        res = dict(map(run, todo))
    json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
