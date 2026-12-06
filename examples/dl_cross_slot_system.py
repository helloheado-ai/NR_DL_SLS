"""System-level evaluation: cross-slot PDSCH vs PDSCH repetition for
cell-edge UTs, the downlink counterpart of UL_SLS's long PUSCH system run.

    python examples/dl_cross_slot_system.py --drops 8 --jobs 4 --slots 400 \
        --out results/dl_cross_slot/system

Multi-cell UMa (19 sites x 3 cells, wrap-around, 80 % indoor, 20 % of the
buildings high-loss) with ISD 1732 m (``--isd``), 3.5 GHz, 20 MHz at
30 kHz (51 PRB), 46 dBm, 10 UTs per cell, full buffer.  gNB: 8 ports (4
columns x 2 polarisations of 8-element vertical sub-arrays, tilt 102 deg),
Type-I CSI; UT: 4 receive ports, 3 km/h.  The slot loop schedules with PF,
computes MMSE-IRC SINRs against the precoders the other cells actually
use, and re-evaluates the fast fading every ``--channel-update`` slots.

A UT reporting rank 1 whose predicted SINR on a new grant is below
``--threshold`` dB receives with the coverage scheme of the run
(``nrsls.engine.coverage``); the others get a normal one-slot PDSCH.
Every run sees the same drops and random streams, so the runs differ only
in what the coverage-mode UTs receive.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import replace

import numpy as np
from nrdlsim.config import CarrierConfig

from nrsls.config.scenario import BSAntennaConfig, get_preset
from nrsls.engine.fullbuffer import FullBufferConfig, run_full_buffer

SCHEMES = ("1 slot, pos1", "Rep x2, pos1", "Rep x2, pos1, joint CE",
           "Cross 24, 3 DM-RS", "Cross 26, 2 DM-RS", "Rep x2, pos1, chase")


def scenario(isd_m: float = 1732.0, n_rb: int = 51, ue_per_cell: int = 10):
    ant = BSAntennaConfig(M=8, N=4, P=2, Mp=1, Np=4, dV=0.5, dH=0.5,
                          electrical_tilt_deg=102.0)
    cfg = get_preset("system", bs_antenna=ant, isd_m=isd_m,
                      carrier=CarrierConfig(mu=1, n_size_grid=n_rb),
                      bs_tx_power_dbm=46.0, ue_per_cell=ue_per_cell)
    return replace(cfg, name=f"UMa ISD {isd_m:.0f} m, 3.5 GHz 8T4R")


def summary(agg: dict, seconds: float) -> dict:
    out = {k: v for k, v in agg.items() if isinstance(v, (int, float))}
    out["ue_se"] = agg["ue_se"].tolist()
    out["coverage_ue"] = np.concatenate([r.coverage_ue for r in agg["drops"]]).tolist()
    out["geometry_db"] = np.concatenate([r.geometry_db for r in agg["drops"]]).tolist()
    out["seconds"] = seconds
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drops", type=int, default=8)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--slots", type=int, default=400)
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--threshold", type=float, default=-3.0)
    ap.add_argument("--isd", type=float, default=1732.0)
    ap.add_argument("--channel-update", type=int, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tb-scaling", default="1",
                    help="TB scaling factors the coverage LA may use, e.g. 1,0.5,0.25")
    ap.add_argument("--schemes", default=";".join(SCHEMES), help="names separated by ;")
    ap.add_argument("--out", default="results/dl_cross_slot/system")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cfg = scenario(a.isd)
    scaling = tuple(float(x) for x in a.tb_scaling.split(","))
    for name in a.schemes.split(";"):
        tag = name.lower().replace(", ", "_").replace(" ", "")
        path = os.path.join(a.out, f"{tag}.json")
        if os.path.exists(path):
            print("skip", path)
            continue
        fb = FullBufferConfig(n_slots=a.slots, warmup_slots=a.warmup,
                              channel_update_slots=a.channel_update, rbg_size=4,
                              csi_period_slots=10, csi_delay_slots=4, pdcch_symbols=2,
                              mcs_table=2, coverage_scheme=name,
                              coverage_sinr_db=a.threshold,
                              coverage_tb_scaling=scaling)
        t0 = time.time()
        agg = run_full_buffer(cfg, fb, a.drops, seed=a.seed, n_jobs=a.jobs)
        s = summary(agg, time.time() - t0)
        s.update(scheme=name, tb_scaling=list(scaling), threshold_db=a.threshold, slots=a.slots, drops=a.drops,
                 isd_m=a.isd, bandwidth_hz=agg["drops"][0].bandwidth_hz)
        json.dump(s, open(path, "w"))
        bw = s["bandwidth_hz"]
        print(f"{name:24s} cell {s['cell_se'] * bw / 1e6:6.2f} Mb/s  UE p5 "
              f"{s['ue_se_p5'] * bw / 1e3:7.1f} kb/s  cov-UE p5 "
              f"{s.get('coverage_ue_se_p5', 0) * bw / 1e3:7.1f} kb/s  share "
              f"{100 * s.get('coverage_ue_share', 0):4.1f}%  TBS "
              f"{s.get('coverage_mean_tbs', 0):6.0f}  BLER1 "
              f"{s.get('coverage_bler_first', 0):.3f}  resid "
              f"{s.get('coverage_residual', 0):.4f}  {s['seconds']:.0f} s", flush=True)


if __name__ == "__main__":
    main()
