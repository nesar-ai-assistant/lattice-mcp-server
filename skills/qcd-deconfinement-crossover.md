---
name: qcd-deconfinement-crossover
description: Locate the QCD deconfinement crossover by comparing the lattice equation of state with the hadron resonance gas - where they diverge, the c_s^2 softest point, the trace-anomaly peak - and relate it to T_pc and the early universe
---

# Where does hadronic matter melt?

Question this answers: "At what temperature does the hadron resonance gas
stop describing QCD matter, and what lattice signatures mark the crossover?"

## Steps
1. `describe_qcd_thermodynamics()` - note T_pc = 156.5 +- 1.5 MeV and the
   validity ranges.
2. Lattice EoS on a fine grid over the overlap region and beyond:
   `compute_qcd_eos(output_dir, t_min_MeV=130, t_max_MeV=300, n_points=171)`.
3. HRG on the same low-T range:
   `compute_hrg_thermodynamics(output_dir, t_min_MeV=130, t_max_MeV=180, n_points=51)`.
4. Figures: `plot_qcd_eos(eos_file, output_dir, hrg_file=..., save_pdf=True)` and
   `plot_qcd_speed_of_sound(eos_file, output_dir, hrg_file=...)`.
5. Quantify the departure: read both CSVs and compute the ratio HRG / lattice
   of `e_div_T4` and `trace_anomaly` at matching T (interpolate the HRG onto
   the lattice grid). Report the lowest T where |ratio - 1| exceeds 10% and
   20%. Expected (this server): e/T^4 agrees within ~3% for 130-160 MeV,
   +10% near 170 MeV and +23% at 180 MeV; the trace anomaly departs earlier
   (+16% at 170 MeV, +39% at 180 MeV). The pressure, an integral over T,
   lags: still within ~7% at 180 MeV. The HRG keeps rising because its
   exponential hadron spectrum adds states that are no longer the right
   degrees of freedom.
6. Lattice markers from step 2 metadata: `cs2_minimum` (softest point,
   146 MeV, c_s^2 = 0.145) and `trace_anomaly_peak_T_MeV` (201 MeV). Both bracket
   T_pc rather than sit on it - the transition is a broad crossover, not a
   phase transition.

## Sanity checks
- e/T^4 at 400 MeV ~ 13.4 (below the SB limit 15.63).
- Do not extrapolate the lattice EoS below 130 MeV or the HRG above 180 MeV
  (the tools refuse those ranges).

## Report
The crossover window in MeV (and Kelvin: 1 MeV = 1.16e10 K), the three
markers (HRG departure, c_s^2 minimum, trace-anomaly peak) with T_pc for
comparison, both figures, and one sentence on cosmology: the universe passed
through this window ~10 microseconds after the Big Bang, which softens the
expansion (c_s^2 < 1/3) during that epoch.
