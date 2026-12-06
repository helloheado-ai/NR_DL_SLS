# Cross-slot PDSCH vs PDSCH repetition over two slots

Study date 2026-12-06. The downlink counterpart of the long PUSCH study in
UL_SLS (`docs/results-long-pusch.md` there). Question: for a cell-edge UE,
does one transport block mapped across two slots ("cross-slot PDSCH", one
TB rate matched once over both slots at a low code rate) cover better than
PDSCH repetition over the same two slots?

**Reading of "cross-slot transmission".** NR has cross-slot *scheduling*
(K0 > 0, the PDSCH in a later slot than its DCI). That is a timing and
power-saving feature and changes nothing about coverage, so it is not the
comparison here. The reading taken is the downlink analogue of TB
processing over multiple slots (Rel-17 TBoMS for PUSCH): one TB whose
codeword runs across both slots. Rel-15 to Rel-18 do not specify this for
PDSCH; it is a candidate technique (it appears in proposals for NR NTN
downlink coverage). The reference is Rel-15 PDSCH repetition
(`pdsch-AggregationFactor`, or Rel-16 `repetitionNumber`), the same TB in
both slots with RV 0 then 2.

## Bottom line

- **Link level: at 3-30 km/h a TB across two slots gains 0.2-0.4 dB over
  Rel-15 PDSCH repetition when it leaves the second slot's PDCCH symbols
  empty (24 symbols), and 0.5-0.7 dB when it also uses them (26 symbols).**
  At 120 km/h the gains are about 0.2 dB and 0.35-0.6 dB.
- **Nearly all of the 24-symbol gain is joint channel estimation over both
  slots (0.15-0.4 dB).** Repetition estimated jointly gets the same: the
  cross-slot TB beats it by -0.06 to +0.11 dB. With ideal estimation the
  cross-slot TB and repetition (RV 0 then 2) are within 0.07 dB, because
  NR LDPC is rate-compatible and RV cycling already forms one low-rate
  codeword. NR has no DM-RS bundling for PDSCH, so in today's standard
  the estimation gain is only reachable with one TB across the slots.
- **The downlink-specific gain is two extra symbols.** Repetition must
  repeat the same symbols in every slot, so symbols 0-1 of the second slot
  stay empty; one cross-slot allocation can fill them (+9 % REs, worth
  0.2-0.5 dB). It costs the second slot's CORESET on those PRBs.
- **Fewer DM-RS do not help in the downlink.** With one CDM group without
  data, a DM-RS symbol still carries data on half its REs, so dropping it
  frees little and hurts estimation: 3 DM-RS over two slots match 4, 2 cost
  up to 0.3 dB at low SNR, 1 fails at 120 km/h.
- Chase repetition (RV 0 twice) loses 0.14 / 0.76 / 1.9 dB at per-slot
  rates 0.2 / 0.38 / 0.69.
- **System level** (UMa at ISD 1,732 m, 8T4R, full buffer, 19 % of UEs in
  coverage mode; at ISD 500 m fewer than 1 % of DL UEs need it):
  - Any two-slot format cuts the coverage UEs' outage against one slot
    (18 % to 9-17 % with no throughput).
  - The cross-slot TB carries 23-37 % more bits per two-slot grant than
    Rel-15 repetition (270 vs 199 bits), lifts the coverage UEs' mean by
    8-11 % and cell throughput by 10 % (38.5 vs 34.9 Mbit/s), but leaves
    more of the deepest UEs with nothing (15 % vs 13 %), because its
    smallest TB is twice repetition's.
  - With TB scaling (S = 0.5, 0.25) below MCS 0, the cross-slot TB beats
    repetition from the 10th percentile up (+47 % at the 10th, +50 % at
    the 20th, +29 % median, +13 % mean) with outage about 1 point higher
    (6.6 % vs 5.5 %).
  - Repetition with joint estimation (a DL DM-RS bundling what-if) is the
    most robust format: lowest outage (9.1 %) and residual BLER, and a mean
    within 2 % of the cross-slot TB's.
- **Compared with the uplink study** the picture is the same: no coding
  gain to speak of; the gain is joint estimation, plus in the downlink the
  second slot's PDCCH symbols. The uplink already has DM-RS bundling for
  repetition; the downlink does not, which makes the cross-slot TB (or a DL
  bundling rule) more valuable here.

## Scenario (link level)

| Item | Value |
| --- | --- |
| gNB | One layer. The precoder is part of the effective channel, so the link is one port to 4 UE receive antennas |
| UE | 4 receive antennas, uncorrelated, MRC with the estimated channel |
| Channel | TDL-C, 300 ns, 3.5 GHz, 30 kHz SCS. Doppler from the speed: 3 / 30 / 120 km/h = 10 / 97 / 389 Hz. The channel evolves continuously over both slots |
| Slot | PDCCH CORESET on symbols 0-1 of every slot, PDSCH mapping type A on symbols 2-13, dmrs-TypeA-Position pos2 |
| Payload | Fixed TBS from a one-slot PDSCH (12 symbols, DM-RS 2 and 11, 132 REs per PRB, 10 PRB) at MCS 2 / 5 / 9 of MCS table 1: TBS 504 / 984 / 1800, per-slot code rate 0.20 / 0.38 / 0.69 |
| Coding | Bit-true NR LDPC (TS 38.212 base graphs, CRC, filler bits, circular-buffer rate matching with the RV starts, bit interleaver, 25-iteration layered decoder, ideal CRC). BG2 at MCS 2 and 5, BG1 at MCS 9 (R > 0.67) |
| DM-RS | Type 1, port 1000, **one CDM group without data**: the DM-RS is on the even subcarriers of its symbols and data on the odd ones, at the same EPRE as data (the usual single-layer DCI 1_1 configuration) |
| Channel estimation | 2-D LMMSE (frequency Wiener filter per DM-RS symbol, then time Wiener interpolation with Jakes correlation over the estimation window, statistics known). The error variance enters the combiner's SINR and the LLRs |
| Metric | SNR per UE receive antenna at 10 % BLER, at the same EPRE for every scheme. A difference in required SNR is a difference in MCL |
| Statistics | 1,000 TBs per SNR point, the same channel and noise realisations for every scheme. Differences of about 0.1 dB or less are within the noise |

Schemes (all on the same 10 PRB in the same two slots):

| Scheme | What it is |
| --- | --- |
| 1 slot, pos1 | Reference: the TB in one slot, DM-RS at symbols 2 and 11 |
| Rep x2, pos1 / pos0 | Rel-15 PDSCH repetition, factor 2, RV 0 then 2, the same symbols (2-13) in each slot, DM-RS at 2 and 11 (pos1) or 2 (pos0) in each slot. Each slot is estimated on its own (NR has no DM-RS bundling for PDSCH) |
| Rep x2, ..., joint CE | What-if: repetition whose two slots are estimated jointly, as DL DM-RS bundling would allow if the gNB kept precoder and phase and the UE could rely on it |
| Rep x2, pos1, chase | Repetition with RV 0 in both slots (pure chase combining) |
| Cross 24, N DM-RS | One TB over symbols 2-13 of both slots (24 symbols; the second slot's CORESET stays, so other UEs can still be scheduled there), rate matched once (RV 0), joint channel estimation. 4 DM-RS at the repetition-pos1 positions {2, 11, 16, 25} (isolates coding and joint estimation from overhead), 3 at {4, 13, 23}, 2 at {8, 21}, 1 at {13} |
| Cross 26, N DM-RS | The same, also using symbols 0-1 of the second slot (26 symbols, no PDCCH needed there): 3 DM-RS at {4, 14, 23}, 2 at {8, 21} |

Resources at MCS 5 (TBS 984, so 1,000 bits with the CRC):

| Scheme | PDSCH symbols / 28 | DM-RS symbols | coded bits | effective code rate |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | 12 | 2 | 2640 | 0.379 |
| Rep x2, pos1 | 24 | 4 | 5280 | 0.189 |
| Rep x2, pos0 | 24 | 2 | 5520 | 0.181 |
| Rep x2, pos1, joint CE | 24 | 4 | 5280 | 0.189 |
| Rep x2, pos0, joint CE | 24 | 2 | 5520 | 0.181 |
| Rep x2, pos1, chase | 24 | 4 | 5280 | 0.189 |
| Cross 24, 4 DM-RS | 24 | 4 | 5280 | 0.189 |
| Cross 24, 3 DM-RS | 24 | 3 | 5400 | 0.185 |
| Cross 24, 2 DM-RS | 24 | 2 | 5520 | 0.181 |
| Cross 24, 1 DM-RS | 24 | 1 | 5640 | 0.177 |
| Cross 26, 3 DM-RS | 26 | 3 | 5880 | 0.170 |
| Cross 26, 2 DM-RS | 26 | 2 | 6000 | 0.167 |

At MCS 5 the BG2 mother code holds 5,200 bits (rate 0.2), so every
two-slot scheme reaches it and RV 0 plus RV 2 cover the buffer. At MCS 9
the code is BG1 (mother rate 1/3, a 5,808-bit buffer): one slot sends
2,640 bits (about 2,760 buffer positions, filler bits skipped) and RV 2
starts at 2,904, so RV 0 plus RV 2 leave a gap of under 150 bits.

## Link-level results

![BLER vs SNR](dl-cross-slot-bler.png)

SNR at 10 % BLER in dB. In brackets, the gain over Rel-15 repetition
("Rep x2, pos1"); positive means the scheme needs less SNR.

MCS 2 (TBS 504, per-slot rate 0.20)

| Scheme | 3 km/h, ideal CE | 3 km/h | 30 km/h | 120 km/h |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | -7.96 (-3.19) | -6.58 (-2.69) | -6.73 (-2.69) | -6.65 (-2.93) |
| Rep x2, pos1 | -11.14 | -9.27 | -9.42 | -9.58 |
| Rep x2, pos0 | -11.29 (+0.15) | -8.76 (-0.51) | -8.88 (-0.54) | -8.46 (-1.12) |
| Rep x2, pos1, joint CE | -11.11 (-0.03) | -9.66 (+0.39) | -9.73 (+0.31) | -9.75 (+0.17) |
| Rep x2, pos0, joint CE | -11.26 (+0.11) | -9.39 (+0.12) | -9.45 (+0.03) | -9.17 (-0.41) |
| Rep x2, pos1, chase | -11.00 (-0.14) | -9.08 (-0.19) | -9.22 (-0.21) | -9.52 (-0.06) |
| Cross 24, 4 DM-RS | -11.14 (-0.00) | -9.68 (+0.41) | -9.76 (+0.34) | -9.77 (+0.19) |
| Cross 24, 3 DM-RS | -11.25 (+0.11) | -9.65 (+0.39) | -9.70 (+0.28) | -9.64 (+0.06) |
| Cross 24, 2 DM-RS | -11.32 (+0.17) | -9.35 (+0.08) | -9.56 (+0.13) | -9.33 (-0.25) |
| Cross 24, 1 DM-RS | -11.44 (+0.30) | -8.74 (-0.53) | -8.81 (-0.61) | -7.84 (-1.74) |
| Cross 26, 3 DM-RS | -11.66 (+0.52) | -9.86 (+0.59) | -10.00 (+0.58) | -9.92 (+0.34) |
| Cross 26, 2 DM-RS | -11.75 (+0.61) | -9.64 (+0.37) | -9.79 (+0.36) | -9.60 (+0.02) |

MCS 5 (TBS 984, per-slot rate 0.38)

| Scheme | 3 km/h, ideal CE | 3 km/h | 30 km/h | 120 km/h |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | -4.52 (-3.79) | -3.47 (-3.36) | -3.81 (-3.30) | -3.68 (-3.59) |
| Rep x2, pos1 | -8.32 | -6.83 | -7.11 | -7.26 |
| Rep x2, pos0 | -8.45 (+0.13) | -6.43 (-0.40) | -6.73 (-0.38) | -6.18 (-1.09) |
| Rep x2, pos1, joint CE | -8.31 (-0.00) | -7.16 (+0.33) | -7.34 (+0.23) | -7.51 (+0.24) |
| Rep x2, pos0, joint CE | -8.53 (+0.21) | -6.95 (+0.12) | -7.15 (+0.04) | -6.94 (-0.32) |
| Rep x2, pos1, chase | -7.56 (-0.76) | -6.12 (-0.71) | -6.42 (-0.68) | -6.75 (-0.52) |
| Cross 24, 4 DM-RS | -8.28 (-0.03) | -7.09 (+0.26) | -7.33 (+0.22) | -7.45 (+0.18) |
| Cross 24, 3 DM-RS | -8.41 (+0.09) | -7.10 (+0.28) | -7.31 (+0.20) | -7.31 (+0.05) |
| Cross 24, 2 DM-RS | -8.46 (+0.14) | -6.97 (+0.15) | -7.11 (-0.00) | -7.05 (-0.21) |
| Cross 24, 1 DM-RS | -8.55 (+0.24) | -6.51 (-0.32) | -6.70 (-0.41) | -5.65 (-1.61) |
| Cross 26, 3 DM-RS | -8.75 (+0.43) | -7.36 (+0.53) | -7.61 (+0.50) | -7.67 (+0.40) |
| Cross 26, 2 DM-RS | -8.81 (+0.50) | -7.24 (+0.41) | -7.41 (+0.30) | -7.37 (+0.11) |

MCS 9 (TBS 1800, per-slot rate 0.69)

| Scheme | 3 km/h, ideal CE | 3 km/h | 30 km/h | 120 km/h |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | -0.26 (-4.91) | 0.43 (-4.65) | 0.39 (-4.67) | 0.31 (-4.81) |
| Rep x2, pos1 | -5.17 | -4.22 | -4.28 | -4.50 |
| Rep x2, pos0 | -5.28 (+0.11) | -3.96 (-0.25) | -3.91 (-0.37) | -3.36 (-1.14) |
| Rep x2, pos1, joint CE | -5.24 (+0.07) | -4.44 (+0.22) | -4.40 (+0.12) | -4.65 (+0.15) |
| Rep x2, pos0, joint CE | -5.24 (+0.07) | -4.36 (+0.14) | -4.18 (-0.09) | -4.18 (-0.32) |
| Rep x2, pos1, chase | -3.25 (-1.92) | -2.31 (-1.91) | -2.48 (-1.80) | -3.07 (-1.43) |
| Cross 24, 4 DM-RS | -5.24 (+0.07) | -4.51 (+0.30) | -4.44 (+0.16) | -4.69 (+0.19) |
| Cross 24, 3 DM-RS | -5.35 (+0.18) | -4.55 (+0.33) | -4.48 (+0.20) | -4.73 (+0.23) |
| Cross 24, 2 DM-RS | -5.50 (+0.33) | -4.49 (+0.27) | -4.41 (+0.13) | -4.56 (+0.06) |
| Cross 24, 1 DM-RS | -5.59 (+0.42) | -4.22 (+0.01) | -4.03 (-0.25) | -2.95 (-1.55) |
| Cross 26, 3 DM-RS | -5.83 (+0.66) | -4.93 (+0.72) | -4.92 (+0.64) | -5.11 (+0.61) |
| Cross 26, 2 DM-RS | -5.89 (+0.72) | -4.84 (+0.62) | -4.82 (+0.54) | -4.96 (+0.46) |

### Where the gain comes from (3 km/h)

The rows compare schemes that differ in one respect at a time.

| Effect | Comparison | MCS 2 | MCS 5 | MCS 9 |
| --- | --- | --- | --- | --- |
| Coding: one codeword vs RV 0 + RV 2 | Cross 24, 4 DM-RS vs Rep pos1, ideal CE | -0.00 | -0.03 | +0.07 |
| Coding: incremental redundancy vs chase | Rep pos1 vs chase, ideal CE | +0.14 | +0.76 | +1.92 |
| Joint estimation over both slots | Rep pos1 joint CE vs Rep pos1 | +0.39 | +0.33 | +0.22 |
| DM-RS 4 to 3 with joint estimation | Cross 24, 3 vs Cross 24, 4 | -0.03 | +0.01 | +0.04 |
| DM-RS 4 to 2 with joint estimation | Cross 24, 2 vs Cross 24, 4 | -0.33 | -0.12 | -0.02 |
| Second slot's PDCCH symbols (24 to 26 symbols) | Cross 26, 3 vs Cross 24, 3 | +0.21 | +0.26 | +0.38 |
| Cross-slot TB vs best repetition with joint CE, same 24 symbols | best Cross 24 vs best Rep joint CE | +0.02 | -0.06 | +0.11 |
| Cross-slot TB on 26 symbols vs best repetition with joint CE | best Cross 26 vs best Rep joint CE | +0.20 | +0.20 | +0.49 |

Reading:

- **Coding.** With ideal channel estimation a 24-symbol cross-slot TB and
  repetition with RV 0 then RV 2 are within 0.07 dB at every rate. NR LDPC
  is rate-compatible, and RV 2 sends the parity that RV 0 did not, so two
  repetitions already form one low-rate codeword. At MCS 9 the code is BG1
  (rate above 0.67), whose RV 2 starts just past where RV 0 ends here, so
  even the 0.28 dB gap seen with BG2 in the uplink study does not appear.
- **Chase vs incremental redundancy.** Repeating RV 0 costs 0.14 / 0.76 /
  1.92 dB. The loss grows with the per-slot code rate, as in the uplink.
- **Channel estimation.** With one CDM group without data the PDSCH DM-RS
  sits on half the REs of its symbol at the data EPRE, so each slot's
  estimate is noisier than the uplink's (+3 dB, full comb). Estimating over
  both slots therefore gains more in the downlink: 0.15-0.4 dB at 3-120
  km/h. Repetition with joint estimation gets the same gain as the
  cross-slot TB.
- **Fewer DM-RS gains little.** Removing a DM-RS symbol frees only 6 REs per
  PRB (the other comb already carries data), and the estimate gets worse.
  Three DM-RS over the two slots match four; two cost up to 0.33 dB at the
  lowest SNRs; one fails at 120 km/h (-1.6 to -1.7 dB). Repetition with one
  DM-RS per slot and per-slot estimation (pos0) loses 0.25-0.55 dB at
  3-30 km/h and 1.1 dB at 120 km/h.
- **The downlink-specific gain is the second slot's PDCCH symbols.** PDSCH
  repetition repeats the same symbol allocation in every slot, so with the
  DCI in symbols 0-1 of the first slot, symbols 0-1 of the second slot stay
  empty. A cross-slot TB has one allocation and can run from symbol 2 of
  the first slot to the end of the second (26 symbols, about 9 % more REs at
  the same EPRE, so more energy per bit). That is worth 0.2-0.5 dB with
  estimation (0.34-0.48 dB with ideal estimation), and it is most of what
  the cross-slot TB has over repetition with joint estimation. It needs
  the gNB to give up the second slot's CORESET on those PRBs.
- **Speed.** Joint estimation helps at every speed. At 120 km/h one DM-RS
  per slot (or per TB) is not enough; three DM-RS over the two slots or
  two per slot are.

### Downlink against uplink

Compared with the uplink study (long PUSCH vs PUSCH repetition, DFT-s-OFDM,
1T4R, `docs/results-long-pusch.md` in UL_SLS), at 3 km/h:

| | Uplink: long PUSCH (28 symbols) | Downlink: cross-slot TB, 24 symbols | Downlink: cross-slot TB, 26 symbols |
| --- | --- | --- | --- |
| Gain over Rel-15 repetition, low rates (MCS 2, 5) | 0.15-0.3 dB | 0.3-0.4 dB | 0.5-0.6 dB |
| Gain over Rel-15 repetition, MCS 9 | 0.4-0.65 dB | 0.3 dB | 0.6-0.7 dB |
| Gain over the best repetition with joint estimation | 0-0.25 dB (bundled) | -0.06 to +0.11 dB | 0.2-0.5 dB |
| Where it comes from | joint estimation, fewer DM-RS, BG2 coding at MCS 9 | joint estimation only | joint estimation plus 2 more symbols |

The conclusion carries over: one TB across two slots is not a coding gain;
what it buys is channel estimation over both slots and, in the downlink,
the two symbols that repetition leaves empty. The difference from the
uplink is that the uplink has a standard way to get the estimation gain
with repetition (Rel-17 DM-RS bundling), and the downlink does not.

## System-level simulation

The link curves fix the SNR. In a system the scheme also changes what
the scheduler, link adaptation and HARQ do, and how many resources the
cell-edge UEs take from everyone else.

### Set-up

| Item | Value |
| --- | --- |
| Layout | UMa (TR 38.901), 19 sites x 3 cells, **ISD 1,732 m**, wrap-around, 80 % indoor (20 % high-loss O2I), 10 UEs per cell |
| Carrier | 3.5 GHz, 20 MHz at 30 kHz (51 PRB), 46 dBm, RBG and CSI sub-band of 4 PRB, 2 PDCCH symbols per slot |
| gNB | 8 ports: 4 columns x 2 polarisations of 8-element vertical sub-arrays, tilt 102 deg. Type-I CSI every 5 ms, 2 ms delay, PF scheduler, OLLA |
| UE | 4 receive ports, MMSE-IRC against the precoders the 8 strongest other cells actually use in the slot (white interference beyond them), 3 km/h |
| Channel | TR 38.901 3-D clustered channel, re-evaluated every 2 slots (1 ms; at 3 km/h the channel moves by 0.01 wavelengths in that time) |
| Coverage mode | A UE reporting rank 1 whose CQI-predicted SINR on a new grant is below -3 dB receives with the scheme under test; the others get a normal one-slot PDSCH (MCS table 2, MIESM). That is 19 % of UEs. The grant keeps its RBGs and precoder for the scheme's two slots |
| Coverage link adaptation | QPSK, MCS table 3 (R = 30/1024 to 602/1024), its own OLLA loop, largest TBS with predicted BLER at most 10 %. TBS from one slot for repetition, from both slots for the cross-slot TB (as TBoMS does for PUSCH) |
| HARQ | Up to 4 transmissions, 8-slot RTT. A retransmission repeats the whole scheme with the next RVs and adds to the same buffer |
| Decoding | MIB abstraction over the LDPC circular buffer (`nrsls/lls/l2s.py`, `nrsls/engine/coverage.py`), per-RE SINR after MMSE-IRC degraded by the DM-RS estimation error of each symbol (scale 2.0, fitted below) |
| Runs | 8 drops x 400 slots (60 warm-up) per scheme, the same drops and random streams for every scheme |

**Why ISD 1,732 m.** The same UMa layout at ISD 500 m (the uplink study's
layout) puts fewer than 1 % of downlink UEs below -3 dB: with 46 dBm per
20 MHz and an 8-port array the downlink of a 500 m grid is interference
limited, not coverage limited. At 1,732 m about 19 % of UEs fall below
-3 dB (the median of their geometry is -20 dB), close to the 20 % of the
uplink run. Many of them are deep indoor UEs that no two-slot format can
serve at all.

### Link-to-system abstraction

Validated against the bit-true link simulator on the same realisations
(`results/dl_cross_slot/l2s_validation_*.json`):

- With ideal channel estimation the abstraction is within 0.2 dB of the
  decoder for every scheme (0.34 dB for chase repetition at MCS 9).
- With DM-RS estimation, scaling the LMMSE error variance by 2.0 brings the
  abstraction to within -0.4 to +0.3 dB at MCS 5 and 9. At MCS 2 (around
  -10 dB SNR, where most coverage UEs operate) it stays 0.2-0.7 dB
  optimistic, and more so for the jointly estimated schemes (about -0.5 to
  -0.7 dB) than for Rel-15 repetition (-0.4 dB). The system results
  therefore favour joint estimation and the cross-slot TB by roughly
  0.1-0.3 dB at the deep edge.

### Results

Throughput in kbit/s. Changes are relative to Rel-15 repetition
("Rep x2, pos1"). "Coverage UEs" are the UEs that used coverage mode
(19 % in every run); "other UEs" are the rest.

| Scheme | Cell throughput (Mbit/s) | Other UEs, mean (kbit/s) | Coverage UEs 10th pct | 20th pct | median | mean | TBS per grant (bits) | RBs per grant | first-tx BLER | residual BLER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 slot, pos1 | 36.86 | 4519 (+6 %) | 0 | 8 (-76 %) | 103 (+8 %) | 151 (+0 %) | 131 | 12.4 | 0.411 | 0.1687 |
| Rep x2, pos1 | 34.89 | 4284 | 0 | 34 | 96 | 150 | 199 | 13.1 | 0.363 | 0.1151 |
| Rep x2, pos1, chase | 34.82 | 4277 (-0 %) | 0 | 35 (+3 %) | 96 (+0 %) | 150 (+0 %) | 197 | 13.1 | 0.361 | 0.1158 |
| Rep x2, pos1, joint CE | 36.84 | 4525 (+6 %) | 4 | 47 (+37 %) | 111 (+16 %) | 165 (+10 %) | 222 | 12.6 | 0.313 | 0.0848 |
| Cross 24, 3 DM-RS | 38.49 | 4729 (+10 %) | 0 | 41 (+22 %) | 119 (+24 %) | 167 (+11 %) | 270 | 11.0 | 0.397 | 0.1404 |
| Cross 26, 2 DM-RS | 38.24 | 4697 (+10 %) | 0 | 12 (-64 %) | 116 (+21 %) | 162 (+8 %) | 272 | 10.8 | 0.412 | 0.1659 |

Share of coverage UEs below a throughput:

| Scheme | < 1 kbit/s | < 10 kbit/s | < 50 kbit/s | < 100 kbit/s |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | 18.0 % | 20.1 % | 28.0 % | 48.6 % |
| Rep x2, pos1 | 12.9 % | 15.5 % | 26.9 % | 51.2 % |
| Rep x2, pos1, chase | 13.2 % | 15.7 % | 27.1 % | 51.4 % |
| Rep x2, pos1, joint CE | 9.1 % | 11.1 % | 22.4 % | 46.2 % |
| Cross 24, 3 DM-RS | 15.0 % | 17.0 % | 21.9 % | 42.5 % |
| Cross 26, 2 DM-RS | 17.5 % | 19.7 % | 25.7 % | 44.2 % |

![Coverage-UE throughput CDF](dl-cross-slot-system-cdf.png)

Paired bootstrap over the 8 drops, 90 % intervals of the change against
Rel-15 repetition:

| Scheme | outage (< 1 kbit/s), points | 20th pct (kbit/s) | mean (kbit/s) |
| --- | --- | --- | --- |
| 1 slot | +4.1 to +6.2 | -29 to -19 | -0.7 to +1.7 |
| Rep, chase | -0.1 to +0.7 | -1.0 to +1.8 | -1.8 to +2.8 |
| Rep, joint CE | -4.6 to -3.0 | +9.7 to +14.8 | +13.9 to +15.7 |
| Cross 24, 3 DM-RS | +1.6 to +2.7 | -8.3 to +11.9 | +15.6 to +18.1 |
| Cross 26, 2 DM-RS | +3.4 to +5.8 | -27 to -16 | +10.4 to +14.1 |

### The smallest TB, and TB scaling

The cross-slot TB takes its TBS from both slots, so at MCS 0 its TB is
twice repetition's (whose TBS comes from one slot and is then sent
twice). For a UE below what MCS 0 over two slots can carry, repetition can
still fall back to a TB half the size; the cross-slot TB cannot, and the
UE fails. That is why, in the table above, the cross-slot TB carries more
bits per grant (270 vs 199) and raises the mean, yet leaves more UEs with
no throughput at all (15.0-17.5 % vs 12.9 %).

TS 38.214 already has a way below MCS 0: the TB scaling factor S of
N_info = S x N_RE x R x Qm x v (0.5 and 0.25, today only for DCI 1_0 with
P-RNTI / RA-RNTI). The same four schemes were run with a coverage link
adaptation that may also use S = 0.5 and 0.25
(`results/dl_cross_slot/system_tb_scaling/`):

| Scheme | Cell throughput (Mbit/s) | Other UEs, mean (kbit/s) | Coverage UEs 10th pct | 20th pct | median | mean | TBS per grant (bits) | RBs per grant | first-tx BLER | residual BLER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 slot, pos1 | 32.09 | 3932 (+1 %) | 5 (-55 %) | 28 (+8 %) | 76 (-0 %) | 137 (-0 %) | 91 | 18.2 | 0.300 | 0.0975 |
| Rep x2, pos1 | 31.76 | 3897 | 10 | 26 | 76 | 137 | 148 | 17.3 | 0.248 | 0.0569 |
| Cross 24, 3 DM-RS | 34.82 | 4275 (+10 %) | 15 (+47 %) | 38 (+50 %) | 98 (+29 %) | 155 (+13 %) | 187 | 14.8 | 0.270 | 0.0619 |
| Cross 26, 2 DM-RS | 34.08 | 4182 (+7 %) | 5 (-49 %) | 34 (+34 %) | 92 (+21 %) | 149 (+8 %) | 182 | 14.8 | 0.297 | 0.0791 |

| Scheme | < 1 kbit/s | < 10 kbit/s | < 50 kbit/s | < 100 kbit/s |
| --- | --- | --- | --- | --- |
| 1 slot, pos1 | 9.3 % | 11.4 % | 33.9 % | 57.6 % |
| Rep x2, pos1 | 5.5 % | 9.8 % | 37.6 % | 58.8 % |
| Cross 24, 3 DM-RS | 6.6 % | 8.9 % | 26.1 % | 50.6 % |
| Cross 26, 2 DM-RS | 8.8 % | 10.9 % | 28.3 % | 53.3 % |

![Coverage-UE throughput CDF with TB scaling](dl-cross-slot-system-cdf-tb-scaling.png)

Bootstrap against repetition (with scaling): Cross 24, 3 DM-RS changes
the outage by +0.6 to +1.6 points, the 20th percentile by +11.7 to +13.8
kbit/s (+45-53 %) and the mean by +17.0 to +18.8 kbit/s (+12-14 %).

Reading:

- **Two slots help the edge, one TB across them helps throughput.** Any
  two-slot scheme cuts the outage of the coverage UEs against one slot
  (18.0 % to 9-17 %; with TB scaling 9.3 % to 5.5-8.8 %). Among the
  two-slot schemes, the cross-slot TB carries 23-37 % more bits per grant
  than Rel-15 repetition and raises the coverage UEs' mean by 8-13 % and their median by
  21-29 %, but repetition's smaller minimum TB keeps more of the deepest
  UEs alive.
- **With TB scaling, the cross-slot TB (24 symbols, 3 DM-RS) is the best
  format above the bottom 7 %:** +47 % at the 10th percentile, +50 % at
  the 20th, +29 % at the median, +13 % mean, and 26 % instead of 38 % of
  coverage UEs below 50 kbit/s. Its outage stays about 1 point above
  repetition's (6.6 % vs 5.5 %).
- **Repetition with joint estimation is the most robust format.** Without
  TB scaling it has the lowest outage (9.1 %) and the lowest residual BLER
  (8.5 %), and it is within 1-2 % of the cross-slot TB's mean throughput.
  It is not in the standard: it needs a DL DM-RS bundling rule (the UE may
  assume the same precoder and phase over the repetitions).
- **The 26-symbol cross-slot TB does worse in the system than on the link.**
  Its 2 DM-RS cost up to 0.3 dB at the -10 dB SNRs where coverage UEs sit
  (see the link table at MCS 2), which eats the gain of the two extra
  symbols. A 26-symbol TB with 3 DM-RS (better at the link level) was not
  run at system level.
- **Chase repetition equals RV cycling here.** Coverage UEs run at MCS 0-2
  of table 3, where one slot already sends the whole mother code, so the
  RVs add nothing (the link-level chase loss appears only at higher
  per-slot rates).
- **The rest of the cell notices.** In the downlink, PF gives coverage UEs
  wide grants, and a two-slot grant holds them for two slots. Rel-15
  repetition lowers the cell throughput by 5 % against one slot (34.9 vs
  36.9 Mbit/s); the cross-slot TB, which turns the same resources into
  more bits, raises it by 4 % (38.2-38.5 Mbit/s), and the other UEs gain
  about 10 % against repetition. TB scaling costs 9-13 % of cell throughput
  in every scheme, since the deepest UEs then hold resources for small TBs
  instead of failing.


## Caveats

- One code block per TB at link level (TBS up to 1,800 bits). The
  system level splits larger TBs evenly over code blocks.
- One layer with the precoder folded into a TDL channel at link level;
  the system level uses Type-I rank-1 precoders, fixed over the two slots.
  Joint estimation assumes the gNB keeps precoder and phase across the
  slots and the UE may rely on it, which the cross-slot TB would have to
  specify (as Rel-17 DM-RS bundling does for PUSCH).
- The receiver knows the channel statistics. A mismatched estimator would
  penalise sparse DM-RS more at high speed.
- 1,000 TBs per point and common random numbers resolve about 0.1 dB.
- The cross-slot TB's TBS follows the repetition reference at link level.
  At system level it is sized from both slots, as TBoMS does for PUSCH.
- System level: full buffer only, 8 drops x 400 slots, 3 km/h, a fixed
  -3 dB switch into coverage mode, the PDCCH assumed decodable (in a real
  coverage-limited downlink the PDCCH may limit first). Tilt 102 deg was
  kept from the uplink study; at ISD 1,732 m it leaves many far UEs below
  the main lobe, which deepens the edge. The abstraction favours the
  jointly estimated schemes by roughly 0.1-0.3 dB at the deep edge (see
  the validation above).
- TB scaling below MCS 0 is used today only for paging and random-access
  PDSCH; using it for unicast coverage is an assumption of the second
  system run.

## Reproduce

```bash
pip install -e ".[lls,plot,test]"
# link level: 12 cases x 12 schemes, 1,000 TBs per point (~1.5 h on 4 cores)
python examples/dl_cross_slot_lls.py --out results/dl_cross_slot --n-tb 1000 --jobs 4
# link-to-system abstraction against the bit-true decoder
python examples/dl_cross_slot_l2s_validation.py --n-tb 400 --jobs 4
# system level: 6 schemes x 8 drops x 400 slots (~21 min per scheme on 4 cores)
python examples/dl_cross_slot_system.py --drops 8 --jobs 4 --slots 400 \
    --out results/dl_cross_slot/system
python examples/dl_cross_slot_system.py --drops 8 --jobs 4 --slots 400 --tb-scaling 1,0.5,0.25 \
    --schemes "Rep x2, pos1;Cross 24, 3 DM-RS;Cross 26, 2 DM-RS;1 slot, pos1" \
    --out results/dl_cross_slot/system_tb_scaling
# figures and tables
python examples/dl_cross_slot_plot.py --out docs
python examples/dl_cross_slot_plot.py --system results/dl_cross_slot/system_tb_scaling --out docs \
    --cdf-name dl-cross-slot-system-cdf-tb-scaling.png --cdf-note ", TB scaling 1 / 0.5 / 0.25"
```
