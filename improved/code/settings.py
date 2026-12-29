"""Every parameter and open choice, with its place in the paper (NBER WP 35630, August 2026).

Printed values come from Table 1 and Section 4. Values the paper does not print are marked NOT PRINTED:
they are switches of ours, set before any run, and never tuned toward a figure of the paper.
"""

# ---- Printed parameters (Table 1, Section 4) ----
beta = 0.99        # discount factor
sigma = 1.0        # inverse IES
phi_L = 1.0        # inverse Frisch elasticity
h = 0.75           # habit
nu = 0.40          # materials share in gross output
alpha = 0.33       # capital share in value added
eps_Y = 1.0        # elasticity VA / materials (Cobb-Douglas; the code requires 1)
eps_k = 1.0        # elasticity capital / labor (Cobb-Douglas, eq. D.14)
delta_k = 0.025    # capital depreciation
gamma_I = 1.7      # capital adjustment cost (eq. 13, 15)
eps = 6.0          # elasticity across varieties (20 percent markup)
kappa = 500.0      # Rotemberg cost, domestic prices, both countries
kappa_star2 = 500.0  # Rotemberg cost, foreign exports to the U.S. (dollar prices)
kappa_star1 = 0.0    # U.S. exports: law of one price (eq. D.26)
kappa_w = 500.0    # Rotemberg cost, wages
eta = 5.0          # Armington elasticity, all three uses
omega_c11 = 0.94   # home bias, consumption (U.S.)
omega_m11 = 0.91   # home bias, materials (U.S.)
omega_I11 = 0.70   # home bias, investment (U.S.)
psi = 2.0          # import adjustment cost, all three uses
chi = 0.0046       # inventory share in materials
eps_S = 1.0        # elasticity inventories / purchases (the code requires 1)
gamma_s = 1.2      # inventory adjustment cost
delta_s = 0.0      # inventory depreciation
rho_r = 0.75       # interest smoothing
kappa_pi = 1.5     # Taylor coefficient on four-quarter domestic inflation
rho = 0.95         # persistence of tariff, MEI and UIP processes
n1, n2 = 0.25, 0.75  # population shares

# ---- NOT PRINTED: the two adjustment costs (switches, round values set before any run) ----
phi_B = 0.01       # bond holding cost phi_i (eq. 18, D.4, D.35); Table 1 gives no value
iota1 = 1.0        # utilization cost curvature iota_1 (eq. D.17, D.39); iota_0 follows from u = 1 in steady state

# ---- Other values the paper leaves open (choices, see out/choices.tsv) ----
eps_w = 6.0        # wage elasticity: not printed; set so that (eps_w - 1)/kappa_w = 0.01, the slope Table 1 states
bbar = 0.0         # steady-state U.S. bond holdings of the Rest of the World (balanced trade in steady state)
RoW_import_weights = "balanced"  # omega_21^x = (n1/n2) * omega_12^x: balanced trade, same per-capita steady state
tau_ss = 1.0       # steady-state gross tariff (zero tariff); the shocks are deviations from 2024Q4
uip_entry = "multiplicative"  # (1 + phi_B (B - bbar)) * xi_UIP; the printed D.4 form has no first-order effect
inv_cost_units = "proportional"  # gamma_s applies to Is / Is_ss - 1 (each pair normalised to 1)
domestic_foc = "full"  # second check, 29 Dec: D.8 printed for a general source j leaves out that home purchases enter
#   Psi_ij (eq. 3, D.7); without that term the CPI is not the share-weighted price index that the paper writes to
#   first order (page 18) and a 10 percent consumption tariff raises the CPI by 0.13, not about 0.6 (Figure 4).
#   "printed" keeps the build's first version (diagnostic).

# ---- Data and filtering (Section 6, Appendix A) ----
TARIFF_SOURCE = "author_repo"  # "author_repo" (author's public files, commit of 10 Aug 2026) or "census" (Appendix A build)
TARIFF_SCALE = 0.8             # footnote 5 and Appendix A: services share of imports
VINTAGE = "2026-08-01"         # ALFRED vintage: release in force when the paper appeared
INVESTMENT_TARGET = "I_only"  # model counterpart of I*: "I_only" (second check) or "I_plus_inventories" (first version)
INVESTMENT_SERIES = "equipment_ipp"  # second check, 29 Dec: equipment + IPP without the change in inventories
#   reproduces the data line of Figure 8 (2025Q1 to 2026Q1 within about 0.15 point); Appendix A lists the change in
#   inventories too, which gives 7.1 percent in 2025Q1 against about 1.9 in Figure 8. "with_inventories" = first version.
T_HORIZON = 400                # periods of the stacked linear solution
