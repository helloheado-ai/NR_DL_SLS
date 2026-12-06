"""Link-level PDSCH simulator: one transport block across two slots
("cross-slot PDSCH") vs PDSCH repetition over the same two slots.

The downlink counterpart of the long PUSCH study of UL_SLS
(``ulsls/lls/long_pusch.py``).  One gNB layer (the PDSCH precoder is part
of the effective channel: a single port seen through a TR 38.901 TDL
channel), ``n_rx`` UE receive antennas, CP-OFDM, QPSK and a bit-true NR
LDPC chain (:mod:`nrsls.lls.nr_ldpc`).  A transport block of fixed size is
sent with one of several schemes (:class:`PDSCHScheme`) that all use the
same PRBs in the same two slots at the same EPRE:

* **one slot**: the reference, PDSCH mapping type A on symbols 2-13 (two
  PDCCH symbols at the slot start);
* **repetition** (Rel-15 ``pdsch-AggregationFactor`` / Rel-16
  ``repetitionNumber``, TS 38.214 5.1.2.1): the same symbol allocation in
  each slot, the TB rate matched to one slot and sent once per slot with
  the RV sequence {0, 2, 3, 1}; every slot carries its own DM-RS, and the
  UE estimates each slot on its own (NR has no PDSCH DM-RS bundling);
* **cross-slot TB**: one TB rate matched once (RV 0) over the data REs of
  both slots, like TB processing over multiple slots for PUSCH (Rel-17
  TBoMS), with its own DM-RS pattern and joint channel estimation over the
  two slots.  It either leaves the second slot's PDCCH symbols empty (24
  symbols, the CORESET is still monitored) or also uses them (26 symbols,
  no PDCCH in the second slot).

"Joint CE" on repetition is the what-if of DL DM-RS bundling: the gNB
keeps the precoder and phase over both slots and the UE may assume it.

Receiver
--------
DM-RS type 1, port 1000, one CDM group without data (the usual
single-layer PDSCH configuration of DCI 1_1): the DM-RS sits on the even
subcarriers of its symbols and data on the odd ones, at the same EPRE
(TS 38.214 Table 4.1-1).  ``cdm_groups=2`` gives the DCI 1_0 configuration
instead: no data in DM-RS symbols, DM-RS +3 dB.  Separable 2-D LMMSE
channel estimation (frequency Wiener filter per DM-RS symbol, then time
Wiener interpolation with Jakes correlation over the estimation window,
statistics known); the error variance enters the MRC combiner's SINR and
the LLRs.  The LLRs of all transmissions are combined in the circular
buffer before one decoding.

SNR is the data-RE SNR per UE receive antenna, the same for every scheme
(the gNB transmits the same EPRE), so a required-SNR difference is a
coupling-loss (MCL) difference.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Sequence

import numpy as np
from scipy.special import j0

from nrdlsim.channel_models import TDLChannel

from .nr_ldpc import (code_params, decode_bp, derate_match, lifted_code,
                      rate_match_indices)

QM = 2            # QPSK
N_SYM = 28        # two slots


@dataclass(frozen=True)
class PDSCHScheme:
    """How one TB uses the two slots.

    ``occasions``: per transmission (all of its symbols, its DM-RS symbols),
    absolute symbol indices 0-27; transmission i uses RV
    ``rv[i % len(rv)]``.  ``joint_ce``: estimate the channel jointly over
    all transmissions."""

    name: str
    occasions: tuple
    rv: tuple = (0, 2, 3, 1)
    joint_ce: bool = False

    @property
    def n_occasions(self) -> int:
        return len(self.occasions)

    @property
    def total_symbols(self) -> int:
        """Symbols of the channel the scheme needs (last symbol + 1)."""
        return max(max(s) for s, _ in self.occasions) + 1

    @property
    def n_slots(self) -> int:
        return (self.total_symbols + 13) // 14

    def all_dmrs(self) -> np.ndarray:
        return np.array([l for _, d in self.occasions for l in d])

    @property
    def n_dmrs(self) -> int:
        return int(self.all_dmrs().size)

    @property
    def n_symbols(self) -> int:
        return sum(len(s) for s, _ in self.occasions)


def _slot(syms, off=0):
    return tuple(l + off for l in syms)


S1 = tuple(range(2, 14))                       # one slot, PDCCH on 0-1


def standard_schemes() -> list:
    """The schemes of the study: two 14-symbol slots at 30 kHz, PDCCH
    CORESET on symbols 0-1 of each slot, dmrs-TypeA-Position pos2."""
    s2 = _slot(S1, 14)
    x24 = S1 + s2                               # second CORESET kept
    x26 = tuple(range(2, 28))                   # no PDCCH in slot 2
    rep = lambda d: ((S1, d), (s2, _slot(d, 14)))   # noqa: E731
    return [
        PDSCHScheme("1 slot, pos1", ((S1, (2, 11)),)),
        PDSCHScheme("Rep x2, pos1", rep((2, 11))),
        PDSCHScheme("Rep x2, pos0", rep((2,))),
        PDSCHScheme("Rep x2, pos1, joint CE", rep((2, 11)), joint_ce=True),
        PDSCHScheme("Rep x2, pos0, joint CE", rep((2,)), joint_ce=True),
        PDSCHScheme("Rep x2, pos1, chase", rep((2, 11)), rv=(0,)),
        PDSCHScheme("Cross 24, 4 DM-RS", ((x24, (2, 11, 16, 25)),), joint_ce=True),
        PDSCHScheme("Cross 24, 3 DM-RS", ((x24, (4, 13, 23)),), joint_ce=True),
        PDSCHScheme("Cross 24, 2 DM-RS", ((x24, (8, 21)),), joint_ce=True),
        PDSCHScheme("Cross 24, 1 DM-RS", ((x24, (13,)),), joint_ce=True),
        PDSCHScheme("Cross 26, 3 DM-RS", ((x26, (4, 14, 23)),), joint_ce=True),
        PDSCHScheme("Cross 26, 2 DM-RS", ((x26, (8, 21)),), joint_ce=True),
    ]


def scheme_by_name(name: str) -> PDSCHScheme:
    for s in standard_schemes():
        if s.name == name:
            return s
    raise ValueError(f"unknown scheme {name!r}")


@dataclass
class LinkConfig:
    n_prb: int = 10
    tbs: int = 1064
    scs_khz: float = 30.0
    carrier_hz: float = 3.5e9
    speed_kmh: float = 3.0
    n_rx: int = 4
    tdl: str = "TDL-C"
    delay_spread_ns: float = 300.0
    rx_correlation: str = "low"
    cdm_groups: int = 1             # DM-RS CDM groups without data (1 or 2)
    ideal_ce: bool = False
    max_iter: int = 25

    @property
    def n_sc(self) -> int:
        return 12 * self.n_prb

    @property
    def dmrs_boost_db(self) -> float:
        return 0.0 if self.cdm_groups == 1 else 3.0

    @property
    def symbol_s(self) -> float:
        return 1e-3 / (14 * self.scs_khz / 15.0)

    @property
    def doppler_hz(self) -> float:
        return self.speed_kmh / 3.6 * self.carrier_hz / 299792458.0


def data_mask(cfg: LinkConfig, syms, dmrs) -> np.ndarray:
    """(len(syms), K) data REs of a transmission: all subcarriers of a
    symbol without DM-RS, the odd ones of a DM-RS symbol with one CDM group
    without data, none with two."""
    m = np.ones((len(syms), cfg.n_sc), bool)
    for i, l in enumerate(syms):
        if l in dmrs:
            m[i] = False
            if cfg.cdm_groups == 1:
                m[i, 1::2] = True
    return m


def n_re_per_prb(cfg: LinkConfig, syms, dmrs) -> int:
    """Data REs per PRB of one transmission (TS 38.214 N'_RE, no xOverhead)."""
    return int(data_mask(replace(cfg, n_prb=1), syms, dmrs).sum())


# ----------------------------------------------------------------------------
# channel
# ----------------------------------------------------------------------------

def channel_batch(cfg: LinkConfig, n_symbols: int, rng, batch: int):
    """(H (B, L, K, R), tdl) for ``batch`` independent channel realisations
    that evolve over ``n_symbols`` consecutive symbols."""
    f = np.arange(cfg.n_sc) * cfg.scs_khz * 1e3
    t = np.arange(n_symbols) * cfg.symbol_s
    out = np.empty((batch, n_symbols, cfg.n_sc, cfg.n_rx), complex)
    ch = None
    for b in range(batch):
        ch = TDLChannel(cfg.tdl, cfg.delay_spread_ns, cfg.doppler_hz, 1,
                        cfg.n_rx, cfg.rx_correlation,
                        rng=np.random.default_rng(rng.integers(2**63)))
        taps = ch.taps(t)[:, :, 0, :]                    # (tap, R, L)
        ph = np.exp(-2j * np.pi * f[:, None] * ch.delays_s[None, :])
        out[b] = np.einsum("kt,trl->lkr", ph, taps)
    return out, ch


# ----------------------------------------------------------------------------
# channel estimation
# ----------------------------------------------------------------------------

@dataclass
class CEFilters:
    wf: np.ndarray       # (K, P) frequency Wiener filter
    wt: np.ndarray       # (L, D) time weights per symbol over all DM-RS (0 off-window)
    mse: np.ndarray      # (L, K) estimation-error variance per RE


def _freq_corr(ch: TDLChannel, df_hz: np.ndarray) -> np.ndarray:
    return np.exp(-2j * np.pi * df_hz[..., None] * ch.delays_s) @ ch.powers


def ce_filters(cfg: LinkConfig, scheme: PDSCHScheme, ch, noise_var: float,
               doppler_hz: float | None = None) -> CEFilters:
    """Separable LMMSE filters of ``scheme`` at noise variance ``noise_var``
    (per RE and antenna, data EPRE = 1)."""
    scs = cfg.scs_khz * 1e3
    k = np.arange(cfg.n_sc)
    p = k[::2]                                        # comb-2, CDM group 0
    pil_var = noise_var / 10 ** (cfg.dmrs_boost_db / 10)
    r_pp = _freq_corr(ch, (p[:, None] - p[None, :]) * scs)
    r_kp = _freq_corr(ch, (k[:, None] - p[None, :]) * scs)
    wf = r_kp @ np.linalg.inv(r_pp + pil_var * np.eye(p.size))
    ef = np.clip(1.0 - np.real(np.einsum("kp,kp->k", wf, r_kp.conj())), 0, 1)

    L = scheme.total_symbols
    alld = scheme.all_dmrs()
    fd = cfg.doppler_hz if doppler_hz is None else doppler_hz
    ts = cfg.symbol_s
    wt = np.zeros((L, alld.size))
    mse = np.ones((L, cfg.n_sc))
    e_bar = float(ef.mean())
    start = 0
    for syms, dm in scheme.occasions:
        if scheme.joint_ce:
            cols = np.arange(alld.size)
        else:
            cols = np.arange(start, start + len(dm))
        start += len(dm)
        td = alld[cols]
        r_dd = j0(2 * np.pi * fd * ts * (td[:, None] - td[None, :]))
        inv = np.linalg.inv(r_dd + e_bar * np.eye(td.size))
        for l in syms:
            r_l = j0(2 * np.pi * fd * ts * (l - td))
            w = r_l @ inv
            wt[l, cols] = w
            mse[l] = (1.0 - 2 * w @ r_l + w @ r_dd @ w) + ef * (w @ w)
    return CEFilters(wf, wt, np.clip(mse, 1e-9, 1.0))


def estimate_channel(cfg, scheme, filt: CEFilters, h, noise, noise_var):
    """Channel estimate on every symbol, (B, L, K, R)."""
    alld = scheme.all_dmrs()
    pil_sd = np.sqrt(noise_var / 10 ** (cfg.dmrs_boost_db / 10))
    ls = h[:, alld, ::2, :] + pil_sd * noise[:, alld, ::2, :]   # (B, D, P, R)
    hf = np.einsum("kp,bdpr->bdkr", filt.wf, ls)
    return np.einsum("ld,bdkr->blkr", filt.wt, hf)


# ----------------------------------------------------------------------------
# data detection
# ----------------------------------------------------------------------------

def _qpsk(bits):
    return ((1 - 2 * bits[..., 0]) + 1j * (1 - 2 * bits[..., 1])) / np.sqrt(2)


L2S_CE_WEIGHTS = (1.0, 1.5, 2.0, 3.0, 4.0)


def detect_llrs(cfg: LinkConfig, h, h_est, mse, noise, noise_var, syms, mask, rng,
                snr_out: list | None = None):
    """Code-bit LLRs (positive = 0) of the data REs ``mask`` (len(syms), K)
    of the symbols ``syms``, in mapping order (symbol, subcarrier, I/Q):
    (E, B).  MRC over the receive antennas with the estimated channel; the
    estimation-error variance adds to the noise.

    ``snr_out``: append, for each weight kappa of ``L2S_CE_WEIGHTS``, the
    bit SINRs the system simulator's abstraction uses (same shape): the
    ideal SINR s = |h|^2 / N0 of the RE, degraded by the scaled mean LMMSE
    error variance m' = kappa m of its symbol to s (1 - m') / (1 + m' s /
    N_rx)."""
    b, _, k, _ = h.shape
    syms = list(syms)
    bits = rng.integers(0, 2, size=(b, len(syms), k, 2))   # scrambled bits
    d = _qpsk(bits)
    hs, he = h[:, syms], h_est[:, syms]
    y = hs * d[..., None] + np.sqrt(noise_var) * noise[:, syms]
    s_eff = noise_var + (0.0 if mse is None else mse[syms][None, :, :])
    g2 = np.sum(np.abs(he) ** 2, axis=3)
    dh = np.sum(he.conj() * y, axis=3) / g2
    sinr = g2 / s_eff
    llr = np.stack([2 * np.sqrt(2) * sinr * dh.real,
                    2 * np.sqrt(2) * sinr * dh.imag], axis=-1) * (1 - 2 * bits)
    out = llr[:, mask].reshape(b, -1).T
    if snr_out is not None:
        st = np.sum(np.abs(hs) ** 2, axis=3) / noise_var          # (b, n, k)
        m = (np.zeros(len(syms)) if mse is None else mse[syms].mean(axis=1))
        m = m[None, :, None]
        nr = h.shape[3]
        per_w = []
        for kap in L2S_CE_WEIGHTS:
            mm = np.minimum(kap * m, 0.95)
            sd = st * (1 - mm) / (1 + mm * st / nr)
            per_w.append(np.repeat(sd[:, mask][..., None], 2, axis=-1).reshape(b, -1).T)
        snr_out.append(per_w)
    return out


# ----------------------------------------------------------------------------
# BLER simulation
# ----------------------------------------------------------------------------

@dataclass
class BlerCurve:
    scheme: str
    snr_db: np.ndarray
    bler: np.ndarray
    n_tb: np.ndarray
    code_rate: float            # TBS+CRC over all coded bits sent
    n_dmrs: int
    coded_bits: int
    zc: int
    extra: dict = field(default_factory=dict)

    def required_snr_db(self, target: float = 0.1) -> float:
        """SNR at BLER = ``target`` by log-linear interpolation (nan if the
        grid does not bracket it)."""
        s, p = self.snr_db, np.clip(self.bler, 1e-5, 1)
        for i in range(len(s) - 1):
            if p[i] >= target > p[i + 1] or (p[i] > target >= p[i + 1]):
                y0, y1 = np.log10(p[i]), np.log10(p[i + 1])
                return float(s[i] + (np.log10(target) - y0) * (s[i + 1] - s[i])
                             / (y1 - y0))
        return float("nan")


def scheme_code(cfg: LinkConfig, scheme: PDSCHScheme):
    """(CodeParams, [E per transmission], [rate-matching indices], [data masks])."""
    masks = [data_mask(cfg, s, d) for s, d in scheme.occasions]
    es = [int(m.sum()) * QM for m in masks]
    cp = code_params(cfg.tbs, cfg.tbs / es[0])
    if cp.c != 1:
        raise NotImplementedError("one code block per TB only")
    idx = [rate_match_indices(cp, e, scheme.rv[o % len(scheme.rv)], QM)
           for o, e in enumerate(es)]
    return cp, es, idx, masks


def _grid(snr_db, si):
    if len(snr_db) and np.ndim(snr_db[0]) > 0:
        return list(snr_db[si])
    return list(snr_db)


def predicted_bler(cp, idx, snrs) -> np.ndarray:
    """(B,) BLER the MIB abstraction predicts from each realisation's bit
    SINRs ``snrs`` (one (E, B) array per transmission)."""
    from .l2s import bit_mi, cb_bler
    acc = np.zeros((cp.n, snrs[0].shape[1]))
    for i, s in zip(idx, snrs):
        np.add.at(acc, i, s)
    rho = bit_mi(acc).sum(axis=0) / cp.k_prime
    fill = cp.k_prime / sum(i.size for i in idx)
    return np.array([cb_bler(r, cp.k_prime, fill) for r in rho])


def simulate_point(cfg: LinkConfig, schemes: Sequence[PDSCHScheme], snr_db, h, ch,
                   noise, rng, pred: list | None = None):
    """Block errors of one channel batch, per scheme a list over its grid."""
    b = h.shape[0]
    err = []
    for si, sc in enumerate(schemes):
        grid = _grid(snr_db, si)
        err.append(np.zeros(len(grid), int))
        cp, es, idx, masks = scheme_code(cfg, sc)
        code = lifted_code(cp.bg, cp.zc)
        for qi, snr in enumerate(grid):
            nv = 10 ** (-snr / 10)
            if cfg.ideal_ce:
                he, mse = h, None
            else:
                filt = ce_filters(cfg, sc, ch, nv)
                he = estimate_channel(cfg, sc, filt, h, noise, nv)
                mse = filt.mse
            snrs = [] if pred is not None else None
            llrs = [detect_llrs(cfg, h, he, mse, noise, nv, s, m, rng, snrs)
                    for (s, _), m in zip(sc.occasions, masks)]
            if pred is not None:
                for wi in range(len(L2S_CE_WEIGHTS)):
                    pred[si][wi, qi] += predicted_bler(
                        cp, idx, [x[wi] for x in snrs]).sum()
            full = derate_match(cp, llrs, idx)
            ok = decode_bp(code, full, cp.k_prime, cfg.max_iter)
            err[si][qi] = b - int(ok.sum())
    return err


def simulate_bler(cfg: LinkConfig, schemes: Sequence[PDSCHScheme], snr_db, n_tb: int,
                  seed: int = 1, batch: int = 200, predict: bool = False) -> list:
    """BLER of each scheme on the same channel and noise realisations
    (common random numbers).  ``snr_db``: one grid, or one per scheme.
    ``predict``: also the abstraction's BLER, ``extra['l2s_bler']``, one row
    per weight of ``L2S_CE_WEIGHTS``."""
    rng = np.random.default_rng(seed)
    L = max(s.total_symbols for s in schemes)
    err = [np.zeros(len(_grid(snr_db, i)), int) for i in range(len(schemes))]
    pred = ([np.zeros((len(L2S_CE_WEIGHTS), len(_grid(snr_db, i))))
             for i in range(len(schemes))] if predict else None)
    done = 0
    while done < n_tb:
        bsz = min(batch, n_tb - done)
        h, ch = channel_batch(cfg, L, rng, bsz)
        noise = (rng.standard_normal(h.shape)
                 + 1j * rng.standard_normal(h.shape)) / np.sqrt(2)
        for e, add in zip(err, simulate_point(cfg, schemes, snr_db, h, ch, noise,
                                              rng, pred)):
            e += add
        done += bsz
    out = []
    for si, sc in enumerate(schemes):
        cp, es, _, _ = scheme_code(cfg, sc)
        grid = _grid(snr_db, si)
        out.append(BlerCurve(sc.name, np.asarray(grid, float), err[si] / done,
                             np.full(len(grid), done),
                             (cfg.tbs + (24 if cfg.tbs > 3824 else 16)) / sum(es),
                             sc.n_dmrs, sum(es), cp.zc,
                             extra=({"l2s_bler": pred[si] / done} if predict else {})))
    return out


def auto_grids(cfg: LinkConfig, schemes, coarse, n_pilot: int = 200,
               hi_bler: float = 0.7, lo_bler: float = 0.01,
               margin_db: float = 1.0, step: float = 0.5, seed: int = 99) -> list:
    """Per-scheme SNR grids (step ``step``) from BLER ``hi_bler`` to
    ``margin_db`` past the first point at or below ``lo_bler``, from a short
    pilot run on the ``coarse`` grid."""
    pilot = simulate_bler(cfg, schemes, coarse, n_pilot, seed=seed)
    grids = []
    for c in pilot:
        s, p = c.snr_db, c.bler
        lo = s[p >= hi_bler].max() if (p >= hi_bler).any() else s[0]
        hi = (s[p <= lo_bler].min() if (p <= lo_bler).any() else s[-1]) + margin_db
        lo = np.floor(lo / step) * step
        grids.append(list(np.arange(lo, hi + step / 2, step)))
    return grids


def tbs_for_mcs(n_prb: int, mcs: int, n_re: int, mcs_table: int = 1) -> int:
    """TBS of TS 38.214 5.1.3.2 for ``n_re`` data REs per PRB, one layer."""
    from nrdlsim import mcs_tables, tbs
    m = mcs_tables.get_mcs(mcs, mcs_table)
    return tbs.compute_tbs(n_re, n_prb, m.modulation_order, m.target_code_rate, 1)


def one_slot_tbs(cfg: LinkConfig, mcs: int, mcs_table: int = 1) -> int:
    """TBS of the one-slot reference PDSCH (symbols 2-13, DM-RS 2 and 11)."""
    return tbs_for_mcs(cfg.n_prb, mcs, n_re_per_prb(cfg, S1, (2, 11)), mcs_table)
