"""Cross-slot PDSCH (one TB over two slots) vs PDSCH repetition: link-level
BLER campaign, the downlink counterpart of UL_SLS's long PUSCH study.

    python examples/dl_cross_slot_lls.py --out results/dl_cross_slot --n-tb 1000 --jobs 4

Each case fixes the TBS from a one-slot PDSCH (symbols 2-13, DM-RS 2 and 11
with one CDM group without data, 132 REs per PRB, 10 PRB) at MCS 2 / 5 / 9
of MCS table 1 (QPSK, R = 0.19 / 0.37 / 0.66), then sends that TB over two
slots with every scheme of ``standard_schemes``.  One JSON file per case.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool

import numpy as np

from nrsls.lls.cross_slot_pdsch import (LinkConfig, auto_grids, one_slot_tbs,
                                        simulate_bler, standard_schemes)


def cases():
    out = []
    for mcs in (5, 2, 9):
        for speed in (3.0, 30.0, 120.0):
            out.append(dict(name=f"mcs{mcs}_{int(speed)}kmh", mcs=mcs,
                            speed_kmh=speed, ideal_ce=False))
        out.append(dict(name=f"mcs{mcs}_3kmh_idealce", mcs=mcs, speed_kmh=3.0,
                        ideal_ce=True))
    return out


def run_case(args):
    case, n_tb, out_dir, seed, n_rx = args
    path = os.path.join(out_dir, case["name"] + ".json")
    if os.path.exists(path):
        print("skip", path)
        return
    cfg = LinkConfig(n_prb=10, speed_kmh=case["speed_kmh"], ideal_ce=case["ideal_ce"],
                     n_rx=n_rx)
    tbs = one_slot_tbs(cfg, case["mcs"])
    cfg.tbs = tbs
    schemes = standard_schemes()
    t0 = time.time()
    grids = auto_grids(cfg, schemes, np.arange(-16.0, 4.01, 1.0))
    curves = simulate_bler(cfg, schemes, grids, n_tb, seed=seed)
    res = dict(case=case, tbs=tbs, n_prb=cfg.n_prb, n_rx=cfg.n_rx,
               tdl=f"{cfg.tdl} {cfg.delay_spread_ns:.0f} ns",
               carrier_ghz=cfg.carrier_hz / 1e9, scs_khz=cfg.scs_khz,
               doppler_hz=cfg.doppler_hz, cdm_groups=cfg.cdm_groups,
               n_tb=n_tb, seed=seed, seconds=time.time() - t0,
               curves=[dict(scheme=c.scheme, snr_db=c.snr_db.tolist(),
                            bler=c.bler.tolist(), code_rate=c.code_rate,
                            n_dmrs=c.n_dmrs, coded_bits=c.coded_bits, zc=c.zc,
                            snr10=c.required_snr_db(0.1),
                            snr01=c.required_snr_db(0.01))
                       for c in curves])
    with open(path, "w") as fh:
        json.dump(res, fh, indent=1)
    lines = [f"{case['name']} TBS {tbs} {res['seconds']:.0f} s"]
    for c in res["curves"]:
        lines.append(f"  {c['scheme']:24s} R={c['code_rate']:.3f} "
                     f"SNR@10%={c['snr10']:6.2f} dB  SNR@1%={c['snr01']:6.2f} dB")
    print("\n".join(lines), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/dl_cross_slot")
    ap.add_argument("--n-tb", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--n-rx", type=int, default=4)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--only", default=None, help="comma-separated case names")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    todo = [(c, a.n_tb, a.out, a.seed, a.n_rx) for c in cases()
            if not a.only or c["name"] in a.only.split(",")]
    if a.jobs > 1:
        with Pool(a.jobs) as p:
            p.map(run_case, todo, chunksize=1)
    else:
        for t in todo:
            run_case(t)


if __name__ == "__main__":
    main()
