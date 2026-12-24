"""Link-level add-on (nrsls.lls) and coverage-mode PDSCH (engine/coverage.py):
cross-slot TB vs PDSCH repetition."""

import numpy as np
import pytest

from nrsls.lls import nr_ldpc as L
from nrsls.lls.cross_slot_pdsch import (LinkConfig, ce_filters, channel_batch,
                                        data_mask, n_re_per_prb, one_slot_tbs,
                                        scheme_by_name, scheme_code, simulate_bler,
                                        standard_schemes)
from nrsls.engine.coverage import CoverageLink


def test_vendored_ldpc_decodes():
    cp = L.code_params(1064, 0.37)
    assert (cp.bg, cp.c, cp.k_prime, cp.zc) == (2, 1, 1080, 112)
    code = L.lifted_code(cp.bg, cp.zc)
    idx = L.rate_match_indices(cp, 2880, 0, 2)
    rng = np.random.default_rng(3)
    n0 = 10 ** (-1.0 / 10)
    y = 1 / np.sqrt(2) + np.sqrt(n0 / 2) * rng.standard_normal((2880, 32))
    full = L.derate_match(cp, [2 * np.sqrt(2) * y / n0], [idx])
    assert L.decode_bp(code, full, cp.k_prime).all()


def test_dmrs_with_one_cdm_group_carries_data():
    cfg = LinkConfig(n_prb=1)
    one = scheme_by_name("1 slot, pos1")
    syms, dm = one.occasions[0]
    m = data_mask(cfg, syms, dm)
    assert m.sum() == 132                       # 12 x 12 - 2 x 6
    assert (m[0] == (np.arange(12) % 2 == 1)).all()
    assert n_re_per_prb(LinkConfig(cdm_groups=2), syms, dm) == 120


def test_schemes_share_the_two_slots():
    cfg = LinkConfig()
    cfg.tbs = one_slot_tbs(cfg, 5)
    assert cfg.tbs == 984
    bits = {s.name: sum(scheme_code(cfg, s)[1]) for s in standard_schemes()}
    assert bits["Rep x2, pos1"] == 2 * bits["1 slot, pos1"] == bits["Cross 24, 4 DM-RS"]
    assert bits["Cross 24, 2 DM-RS"] == bits["Rep x2, pos0"]
    # the cross-slot TB also uses the second slot's PDCCH symbols
    assert bits["Cross 26, 2 DM-RS"] == bits["Cross 24, 2 DM-RS"] + 2 * 2 * 120
    for s in standard_schemes():
        assert s.total_symbols <= 28
        assert all(l % 14 >= 2 or s.name.startswith("Cross 26")
                   for syms, _ in s.occasions for l in syms)


def test_joint_estimation_beats_per_slot():
    cfg = LinkConfig(speed_kmh=3.0)
    _, ch = channel_batch(cfg, 28, np.random.default_rng(0), 1)
    per = ce_filters(cfg, scheme_by_name("Rep x2, pos0"), ch, 10 ** 0.8)
    joint = ce_filters(cfg, scheme_by_name("Rep x2, pos0, joint CE"), ch, 10 ** 0.8)
    used = [l for l in range(28) if l % 14 >= 2]
    assert joint.mse[used].mean() < per.mse[used].mean()


def test_repetition_gains_over_one_slot():
    cfg = LinkConfig()
    cfg.tbs = one_slot_tbs(cfg, 5)
    sch = [scheme_by_name("1 slot, pos1"), scheme_by_name("Rep x2, pos1"),
           scheme_by_name("Cross 26, 2 DM-RS")]
    one, rep, cross = simulate_bler(cfg, sch, [-6.0], 100, seed=2)
    assert one.bler[0] > 0.3 and rep.bler[0] < 0.2 and cross.bler[0] < 0.2


def test_coverage_link_tbs_and_bler():
    rep = CoverageLink("Rep x2, pos1", 4, 30e3, 3.5e9)
    cross = CoverageLink("Cross 26, 2 DM-RS", 4, 30e3, 3.5e9)
    assert rep.n_slots == cross.n_slots == 2
    assert rep.re_occ == 132 and cross.re_occ == 300
    # TBS of the cross-slot TB from both slots: about twice repetition's
    assert 2.0 <= cross.tbs(4, 8) / rep.tbs(4, 8) <= 2.5
    p = [rep.predict_bler(4, 8, 10 ** (x / 10), 3.0) for x in (-12, -6, 0)]
    assert p[0] > 0.9 > p[1] > p[2] and p[2] < 0.01
    # repetition needs less SINR than one slot for the same MCS
    one = CoverageLink("1 slot, pos1", 4, 30e3, 3.5e9)
    assert one.select_mcs(10 ** -0.6, 8, 3.0) <= rep.select_mcs(10 ** -0.6, 8, 3.0)
