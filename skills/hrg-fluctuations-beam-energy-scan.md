---
name: hrg-fluctuations-beam-energy-scan
description: Scan HRG baryon-number susceptibilities chi2B and chi4B over muB/T (the heavy-ion beam-energy-scan range) and frame them between the hadron-gas and free-quark reference values
---

# HRG baryon fluctuations vs baryon chemical potential

Use when the user asks about net-proton / baryon-number fluctuations,
kurtosis, or the RHIC beam-energy scan. This server only provides the HRG
BASELINE; it holds no lattice or experimental cumulant data.

## Steps
1. For each muB/T in [0, 0.5, 1.0, 1.5, 2.0] call
   `compute_hrg_baryon_cumulants(output_dir, t_min_MeV=120, t_max_MeV=170, n_points=26, muB_div_T=<value>)`.
   File names carry a hash of the inputs, so the scan never overwrites.
2. Plot each: `plot_hrg_baryon_cumulants(cumulants_file=<CSV>, output_dir)`.
3. From the metadata collect `chi2B_at_Tmin`, `chi2B_at_Tmax` per muB/T.
   chi2B grows steeply with T and with muB/T (baryons in the Boltzmann
   approximation contribute ~cosh(muB/T)). Reference values: muB/T = 0 ->
   chi2B 0.0144 (120 MeV), 0.239 (170 MeV); muB/T = 2 -> 0.054, 0.898.
4. `ratio_chi4B_chi2B_range` is [1, 1] at every muB/T: in the Boltzmann HRG
   every baryon carries |B| = 1, so chi4/chi2 = 1 identically. The free-quark
   value is 2/(3 pi^2) = 0.0675 (`free_quark_gas_ratio`).

## Report
A small table muB/T -> chi2B at 120 and 170 MeV, the plots, and the
statement that departures of measured or lattice chi4/chi2 from 1 (below it
near T_pc) are the deconfinement / critical-point signal; quote lattice
(HotQCD) and STAR values from the literature, labelled as such.
