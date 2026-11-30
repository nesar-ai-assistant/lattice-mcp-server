---
name: lattice-tour
description: Two-minute all-local tour of the lattice QCD server - context, HotQCD equation of state vs hadron resonance gas, speed of sound, HRG baryon cumulants and the running coupling, with the numbers to expect
---

# Lattice QCD thermodynamics tour (all local, < 2 min)

Goal: one call per tool so a new user sees every capability and the
headline numbers. Nothing is downloaded (the QMHRG2020 hadron list is
bundled in `data/`). Use one `output_dir`, e.g. `output/tour`.

## 1. Context
`describe_qcd_thermodynamics()` -> validity ranges (lattice EoS 130-400 MeV,
HRG 30-180 MeV), crossover T_pc = 156.5 +- 1.5 MeV, Stefan-Boltzmann limits
p/T^4 = 5.209, e/T^4 = 15.63 (Nc = 3, Nf = 3), and the references.

## 2. Lattice equation of state
`compute_qcd_eos(output_dir, t_min_MeV=130, t_max_MeV=400, n_points=100)`
-> CSV (T_MeV, p_div_T4, e_div_T4, s_div_T3, trace_anomaly, cs2).
Expect `trace_anomaly_peak_T_MeV` = 200.9, the c_s^2 minimum 0.145 at 146 MeV
(the softest point), `e_div_T4_at_Tmax` = 13.37 and `p_div_T4_at_Tmax_over_SB`
= 0.73 (still well below the free gas at 400 MeV).

## 3. Hadron resonance gas
`compute_hrg_thermodynamics(output_dir, t_min_MeV=30, t_max_MeV=180)` ->
same columns, 1194 hadron states (`n_hadron_states`).

## 4. Overlay = deconfinement
`plot_qcd_eos(eos_file=<step 2 CSV>, output_dir, hrg_file=<step 3 CSV>)`.
Solid lattice vs dashed HRG: e/T^4 agrees within a few % up to ~160 MeV, then
the HRG keeps rising (+23% at 180 MeV) where the lattice bends toward the SB limit.
`plot_qcd_speed_of_sound(eos_file=<step 2 CSV>, output_dir, hrg_file=<step 3 CSV>)`
shows c_s^2(T) (conformal 1/3 marked) and the trace anomaly.

## 5. Baryon-number fluctuations (HRG prediction only)
`compute_hrg_baryon_cumulants(output_dir, muB_div_T=0.0)` then
`plot_hrg_baryon_cumulants(cumulants_file=<CSV>, output_dir)`.
chi4B/chi2B = 1 exactly in the Boltzmann HRG; the free-quark value 2/(3 pi^2)
= 0.0675 is drawn as the deconfined reference. No lattice cumulant data are
bundled - quote lattice / STAR / ALICE values from the literature.

## 6. Running coupling
`compute_qcd_running_coupling(output_dir, nf=5, lambda_MeV=210)` -> CSV + PNG,
`alpha_s_at_MZ` ~ 0.117 (PDG world average 0.1180; lambda_MeV ~ 226 matches it).

## Report
List the files written, the trace-anomaly peak, the c_s^2 minimum, where HRG
and lattice part ways, and alpha_s(M_Z). Say that the HotQCD parameterization
carries no uncertainties (published lattice errors are a few %).
