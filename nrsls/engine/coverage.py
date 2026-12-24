"""Coverage-mode PDSCH in the full-buffer slot loop: one slot, PDSCH
repetition over two slots, or one TB across two slots (cross-slot PDSCH),
decoded with the MIB link-to-system abstraction of :mod:`nrsls.lls.l2s`.

The downlink counterpart of UL_SLS's ``ulsls/engine/coverage.py``.  A UT in
coverage mode receives one transport block per grant with one of the
link-level schemes of :func:`nrsls.lls.cross_slot_pdsch.standard_schemes`
(QPSK, CP-OFDM, one layer with the UT's reported rank-1 precoder).  The
grant keeps its RBGs and precoder in every slot the scheme spans.  In each
of those slots the engine hands this module the post-IRC SINR of the UT's
frequency points against the interference actually transmitted in that
slot, and the module turns it into the SINR of every data RE:

* DM-RS channel estimation: the LMMSE error variance m_l of data symbol l
  (the scheme's DM-RS pattern and estimation window, at the UT's speed and
  its SNR per receive antenna, :func:`nrsls.lls.cross_slot_pdsch.ce_filters`)
  degrades the SINR to s (1 - m') / (1 + m' s / N_rx), m' = lambda m, with
  lambda fitted to the bit-true link simulator
  (``examples/dl_cross_slot_l2s_validation.py``);
* CP-OFDM: each RE keeps its own SINR; a DM-RS symbol carries data on half
  of its REs (one CDM group without data).

The REs' bits go to the LDPC circular buffer with the TS 38.212 rate
matching of the scheme's RVs (time-first over the symbols as TS 38.211
maps a PDSCH, split evenly over the code blocks), the mutual information
per payload bit is accumulated per code block, and the TB is decoded (one
Bernoulli draw) after the transmission's last slot.  A HARQ retransmission
sends the whole scheme again with the next RVs of {0, 2, 3, 1} and adds
to the same buffers.

Link adaptation picks the QPSK MCS of MCS table 3 (MCS 0-14) with the
largest TBS whose predicted BLER, at the CQI-predicted SINR minus the UT's
OLLA offset of its own coverage loop, is within the target.  The TBS
follows TS 38.214 for the data REs of one transmission: one slot for the
one-slot PDSCH and repetition, both slots for the cross-slot TB (as TB
processing over multiple slots does for PUSCH).
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from nrdlsim import mcs_tables, tbs as tbs_mod

from ..lls import nr_ldpc as L
from ..lls.cross_slot_pdsch import (LinkConfig, ce_filters, channel_batch,
                                    data_mask, scheme_by_name)
from ..lls.l2s import bit_mi, cb_bler

RV_SEQ = (0, 2, 3, 1)
# scale lambda of the LMMSE error variance in the abstraction's SINR,
# fitted to the bit-true link simulator (docs/results-dl-cross-slot.md)
CE_WEIGHT = 2.0
MCS_TABLE = 3
MAX_MCS = 14


class CoverageLink:
    """Per-scheme tables and the TB life cycle of coverage-mode PDSCH."""

    def __init__(self, scheme: str, n_rx: int, scs_hz: float, carrier_hz: float,
                 target_bler: float = 0.1, ce_weight: float = CE_WEIGHT,
                 tb_scaling: tuple = (1.0,)):
        self.sc = scheme_by_name(scheme)
        # TB scaling factors S the link adaptation may use (TS 38.214
        # 5.1.3.2: N_info = S N_RE R Qm v; S = 0.5 / 0.25 exist for DCI 1_0
        # with P-RNTI / RA-RNTI), to go below MCS 0's TBS
        self.tb_scaling = tuple(sorted(tb_scaling, reverse=True))
        self.n_slots = self.sc.n_slots
        self.n_rx = n_rx
        self.scs_hz = scs_hz
        self.carrier_hz = carrier_hz
        self.target = target_bler
        self.ce_weight = ce_weight
        one = LinkConfig(n_prb=1)
        # per occasion: (symbol, data REs per PRB, which REs (12,)) in order
        self.occ = []
        for syms, dm in self.sc.occasions:
            m = data_mask(one, syms, dm)
            self.occ.append([(int(l), m[i]) for i, l in enumerate(syms)])
        self.re_occ = int(sum(m.sum() for o in self.occ for _, m in o)
                          // len(self.occ))
        self._mse_cache = {}

    # --- resources --------------------------------------------------------

    def tbs(self, mcs: int, m_rb: int, scale: float = 1.0) -> int:
        info = mcs_tables.get_mcs(mcs, MCS_TABLE)
        return tbs_mod.compute_tbs(self.re_occ * scale, m_rb, info.modulation_order,
                                   info.target_code_rate, 1)

    @lru_cache(maxsize=4096)
    def code(self, tbs: int, m_rb: int, rate: float):
        """(CodeParams, C, E per CB per transmission)."""
        e = 2 * self.re_occ * m_rb
        cp = L.code_params(tbs, rate)
        e_cb = 2 * (e // (2 * cp.c))
        return cp, cp.c, e_cb

    @lru_cache(maxsize=8192)
    def indices(self, tbs: int, m_rb: int, rate: float, rv: int):
        cp, c, e_cb = self.code(tbs, m_rb, rate)
        return L.rate_match_indices(cp, e_cb, rv, 2)

    def rv(self, n_tx: int, occ: int) -> int:
        if self.sc.rv == (0,):
            return 0
        return RV_SEQ[(n_tx * self.sc.n_occasions + occ) % 4]

    # --- channel estimation -------------------------------------------------

    def mse(self, speed_kmh: float, snr_ant_db: float) -> np.ndarray:
        """(28,) mean LMMSE error variance per symbol."""
        key = (round(speed_kmh, 1), round(float(np.clip(snr_ant_db, -25, 30)) * 2) / 2)
        if key not in self._mse_cache:
            cfg = LinkConfig(n_prb=4, scs_khz=self.scs_hz / 1e3,
                             carrier_hz=self.carrier_hz, speed_kmh=key[0])
            f = ce_filters(cfg, self.sc, _tdl_stats(cfg.scs_khz, cfg.carrier_hz),
                           10 ** (-key[1] / 10))
            m = np.ones(28)
            m[:f.mse.shape[0]] = f.mse.mean(axis=1)
            self._mse_cache[key] = m
        return self._mse_cache[key]

    # --- TB life cycle ---------------------------------------------------------

    def new_tb(self, mcs: int, m_rb: int, scale: float = 1.0) -> dict:
        info = mcs_tables.get_mcs(mcs, MCS_TABLE)
        tbs = self.tbs(mcs, m_rb, scale)
        cp, c, e_cb = self.code(tbs, m_rb, info.target_code_rate)
        return dict(cov=True, info=info, bits=tbs, m_rb=m_rb, cov_ntx=0, part=0,
                    acc=np.zeros((c, cp.n)), sinr_f=[])

    def add_part(self, tb: dict, sinr_f: np.ndarray, nrb_f: np.ndarray,
                 speed_kmh: float) -> None:
        """Slot ``tb['part']`` of the transmission: the post-IRC SINR
        ``sinr_f`` of the UT's frequency points (``nrb_f`` RBs each)."""
        w = nrb_f / nrb_f.sum()
        snr_ant = 10 * np.log10(max(float(np.dot(w, sinr_f)) / self.n_rx, 1e-6))
        tb["sinr_f"].append((np.asarray(sinr_f, float), np.asarray(nrb_f, int),
                             self.mse(speed_kmh, snr_ant)))
        tb["part"] += 1

    def _occasion_bits(self, tb: dict, o: int) -> np.ndarray:
        """Per-bit SINR of transmission ``o`` in mapping order."""
        out = []
        for l, re_mask in self.occ[o]:
            s, nrb, m = tb["sinr_f"][l // 14]
            ml = min(self.ce_weight * m[l], 0.95)
            sd = s * (1 - ml) / (1 + ml * s / self.n_rx)
            # REs of the symbol: each point's RBs, the symbol's REs of each RB
            k = int(re_mask.sum())
            out.append(np.repeat(sd, k * nrb))
        return np.repeat(np.concatenate(out), 2)

    def finish(self, tb: dict) -> float:
        """After the transmission's last slot: put its bits into the buffers
        and return the TB BLER."""
        tbs, m_rb, rate = tb["bits"], tb["m_rb"], tb["info"].target_code_rate
        cp, c, e_cb = self.code(tbs, m_rb, rate)
        for o in range(self.sc.n_occasions):
            per_bit = self._occasion_bits(tb, o)
            idx = self.indices(tbs, m_rb, rate, self.rv(tb["cov_ntx"], o))
            for j in range(c):
                np.add.at(tb["acc"][j], idx, per_bit[j * e_cb:(j + 1) * e_cb])
        tb["sinr_f"] = []
        tb["part"] = 0
        tb["cov_ntx"] += 1
        tb["ntx"] = tb.get("ntx", 0) + 1
        e_tot = e_cb * self.sc.n_occasions * tb["cov_ntx"]
        ok = 1.0
        for j in range(c):
            rho = bit_mi(tb["acc"][j]).sum() / cp.k_prime
            ok *= 1.0 - cb_bler(rho, cp.k_prime, cp.k_prime / e_tot)
        return 1.0 - ok

    # --- link adaptation --------------------------------------------------------

    def predict_bler(self, mcs: int, m_rb: int, sinr: float, speed_kmh: float,
                     scale: float = 1.0) -> float:
        key = (mcs, m_rb, round(10 * np.log10(max(sinr, 1e-6)) * 4) / 4,
               round(speed_kmh, 1), scale)
        return self._predict(*key)

    @lru_cache(maxsize=200000)
    def _predict(self, mcs, m_rb, sinr_db, speed_kmh, scale=1.0):
        tb = self.new_tb(mcs, m_rb, scale)
        s = np.array([10 ** (sinr_db / 10)])
        for _ in range(self.n_slots):
            self.add_part(tb, s, np.array([m_rb]), speed_kmh)
        return self.finish(tb)

    def select_mcs(self, sinr: float, m_rb: int, speed_kmh: float) -> int:
        """Largest MCS (S = 1) meeting the target, 0 if none."""
        return self._select_plain(sinr, m_rb, speed_kmh)

    def _select_plain(self, sinr, m_rb, speed_kmh):
        best = 0
        for mcs in range(MAX_MCS + 1):
            if self.predict_bler(mcs, m_rb, sinr, speed_kmh) <= self.target:
                best = mcs
        return best

    def select(self, sinr: float, m_rb: int, speed_kmh: float) -> tuple:
        """(MCS, S) of the largest TBS meeting the target over the MCSs and
        the TB scaling factors; (0, smallest S) if none does."""
        if self.tb_scaling == (1.0,):
            return self._select_plain(sinr, m_rb, speed_kmh), 1.0
        best, best_tbs = (0, self.tb_scaling[-1]), -1
        for s in self.tb_scaling:
            for mcs in range(MAX_MCS + 1):
                t = self.tbs(mcs, m_rb, s)
                if t > best_tbs and \
                        self.predict_bler(mcs, m_rb, sinr, speed_kmh, s) <= self.target:
                    best, best_tbs = (mcs, s), t
        return best


@lru_cache(maxsize=None)
def _tdl_stats(scs_khz, carrier_hz):
    """A TDL instance whose delays and powers give the channel statistics."""
    cfg = LinkConfig(n_prb=1, scs_khz=scs_khz, carrier_hz=carrier_hz)
    _, ch = channel_batch(cfg, 1, np.random.default_rng(0), 1)
    return ch
