"""The one-sector two-country model of Section 3 and Appendix D.1, written from the paper.

Country 1 is the U.S., country 2 the Rest of the World. Variables are per capita; each country's prices are in
units of its own consumption bundle (p^c_i = 1, eq. D.8). Q is Q_21 (units of RoW consumption per unit of U.S.
consumption; a rise is a real dollar appreciation; Q_12 = 1/Q_21, eq. D.28). B is B_21, RoW holdings of U.S. bonds.

The model is solved to first order: the nonlinear equations below are differentiated numerically at the steady
state, and responses to known shock paths are computed by solving the stacked linear system (perfect foresight
in the linear model; surprise shocks enter from the quarter they occur, which is exact in a linear model).
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

EXO = ["tc", "tm", "tI", "mei", "uip"]  # log U.S. tariffs on RoW goods (c, m, I), log U.S. MEI, log UIP


def var_names():
    base = ["C", "Uc", "R", "pi", "pid", "pd", "w", "piw", "L", "Y", "V", "M", "mc", "pv", "pm", "u", "rk", "K",
            "I", "Qk", "pI", "Cd", "Cf", "Id", "If", "Md", "Mf",
            "pmd", "Mtd", "Sd", "Isd", "qsd", "pmf", "Mtf", "Sf", "Isf", "qsf", "pf", "pidl1", "pidl2", "pidl3"]
    names = [f"{v}1" for v in base] + ["pif1"] + [f"{v}2" for v in base] + ["Q", "B"]
    return names


class Model:
    def __init__(self, s):
        if s.eps_Y != 1.0 or s.eps_S != 1.0 or s.eps_k != 1.0:
            raise SystemExit("this code implements the printed Table 1 case eps_Y = eps_S = eps_k = 1")
        self.s = s
        self.names = var_names()
        self.ix = {n: k for k, n in enumerate(self.names)}
        self.n = len(self.names)
        self.level_vars = {"B"}  # all other variables are in logs
        # home-bias weights: U.S. printed (Table 1); RoW from balanced steady-state trade (choice)
        self.om = {}
        for x, w11 in [("c", s.omega_c11), ("m", s.omega_m11), ("I", s.omega_I11)]:
            w12 = 1 - w11
            w21 = (s.n1 / s.n2) * w12
            self.om[(1, x)] = (w11, w12)          # (own, foreign) for country 1
            self.om[(2, x)] = (1 - w21, w21)      # (own, foreign) for country 2
        self.steady_state()

    # ------------------------------------------------------------------ steady state (Section 4, derivation)
    def steady_state(self):
        s = self.s
        b = s.beta
        ss = {}
        sk = b * s.chi / ((1 - b) * (1 - s.chi))       # S / Mt from (D.21), (D.22), (D.24) with delta_s = 0
        k = (1 / (1 - s.chi)) ** (1 - s.chi) * (sk / s.chi) ** s.chi  # M_ij / Mt_ij from (D.20)
        pm = 1 / ((1 - s.chi) * k)                     # (D.21) with q^s = 1
        mc = (s.eps - 1) / s.eps                       # (D.25) with p_ii = 1
        pv = (mc / pm ** s.nu) ** (1 / (1 - s.nu))     # unit cost of the Cobb-Douglas gross output (D.11)
        rk = 1 / b - (1 - s.delta_k)                   # (D.5) with Q^k = 1
        K = (pv * s.alpha / rk) ** (1 / (1 - s.alpha))  # (D.16) with L = u = 1
        V = K ** s.alpha
        w = pv * (1 - s.alpha) * V
        Y = pv * V / ((1 - s.nu) * mc)
        M = s.nu * mc * Y / pm
        I = s.delta_k * K
        C = Y - I - M / k
        Uc = (C * (1 - s.h)) ** (-s.sigma) * (1 - b * s.h)
        self.phibar = w * Uc * (s.eps_w - 1) / s.eps_w  # (D.9): labor disutility scale, sets L = 1
        self.iota0 = rk / s.iota1                       # (D.17) with u = 1
        self.k_inv, self.sk = k, sk
        for i in (1, 2):
            g = lambda v: f"{v}{i}"
            for v, val in dict(C=C, Uc=Uc, R=1 / b, pi=1, pid=1, pd=1, w=w, piw=1, L=1, Y=Y, V=V, M=M, mc=mc, pv=pv,
                               pm=pm, u=1, rk=rk, K=K, I=I, Qk=1, pI=1, pf=1, pidl1=1, pidl2=1, pidl3=1).items():
                ss[g(v)] = val
            for x, Z in [("C", C), ("I", I), ("M", M)]:
                key = {"C": "c", "I": "I", "M": "m"}[x]
                wd, wf = self.om[(i, key)]
                ss[g(x + "d")], ss[g(x + "f")] = wd * Z, wf * Z
            for X in ("d", "f"):
                Mx = ss[g("M" + X)]
                Mt = Mx / k
                ss[g("pm" + X)], ss[g("Mt" + X)], ss[g("S" + X)], ss[g("Is" + X)], ss[g("qs" + X)] = pm, Mt, sk * Mt, Mt, 1.0
        ss["pif1"], ss["Q"], ss["B"] = 1.0, 1.0, s.bbar
        self.ss_level = ss
        self.xss = np.array([ss[n] if n in self.level_vars else np.log(ss[n]) for n in self.names])

    # ------------------------------------------------------------------ equations
    def _lv(self, x):
        out = {}
        for n, k in self.ix.items():
            out[n] = x[k] if n in self.level_vars else np.exp(x[k])
        return out

    def residuals(self, xm, x, xp, e):
        s = self.s
        a, A, P = self._lv(xm), self._lv(x), self._lv(xp)   # lag, current, lead
        ex = dict(zip(EXO, e))
        r = []
        b = s.beta
        for i in (1, 2):
            o = 2 if i == 1 else 1
            v = lambda d, n: d[f"{n}{i}"]
            Lam = v(P, "Uc") / v(A, "Uc")                  # (D.1)
            xi = np.exp(ex["mei"]) if i == 1 else 1.0
            xi_p = 1.0  # xi_{t+1} does not enter
            tau = {"c": np.exp(ex["tc"]) if i == 1 else s.tau_ss, "m": np.exp(ex["tm"]) if i == 1 else s.tau_ss,
                   "I": np.exp(ex["tI"]) if i == 1 else s.tau_ss}
            C, Cm, Cp = v(A, "C"), v(a, "C"), v(P, "C")
            # (D.2) marginal utility with habits
            r.append(v(A, "Uc") - ((C - s.h * Cm) ** (-s.sigma) - b * s.h * (Cp - s.h * C) ** (-s.sigma)))
            # (D.3) Euler equation, domestic bond
            r.append(1 - b * Lam * v(A, "R") / v(P, "pi"))
            # (D.40) / (16) inertial Taylor rule on four-quarter domestic inflation
            pi4 = np.log(v(A, "pid")) + np.log(v(A, "pidl1")) + np.log(v(A, "pidl2")) + np.log(v(A, "pidl3"))
            r.append(np.log(v(A, "R")) - ((1 - s.rho_r) * np.log(1 / b) + s.rho_r * np.log(v(a, "R"))
                                          + (1 - s.rho_r) * s.kappa_pi * pi4))
            r.append(np.log(v(A, "pidl1")) - np.log(v(a, "pid")))   # lags for pi4 (auxiliary)
            r.append(np.log(v(A, "pidl2")) - np.log(v(a, "pidl1")))
            r.append(np.log(v(A, "pidl3")) - np.log(v(a, "pidl2")))
            # (D.5) return on capital
            r.append(1 - b * Lam * (v(P, "rk") + (1 - s.delta_k) * v(P, "Qk")) / v(A, "Qk"))
            # (D.9) wage Phillips curve, (D.10) wage inflation
            piw, piwp = v(A, "piw"), v(P, "piw")
            r.append((piw - 1) * piw - ((s.eps_w - 1) / s.kappa_w * (s.eps_w / (s.eps_w - 1) * self.phibar
                                                                     * v(A, "L") ** s.phi_L / v(A, "Uc") - v(A, "w"))
                                        + b * Lam * (piwp - 1) * piwp * v(P, "L") / v(A, "L")))
            r.append(np.log(piw) - (np.log(v(A, "w")) - np.log(v(a, "w")) + np.log(v(A, "pi"))))
            # (D.11)-(D.17) production
            Y, V, M, mc, pv, pm = (v(A, n) for n in ("Y", "V", "M", "mc", "pv", "pm"))
            r.append(np.log(Y) - ((1 - s.nu) * np.log(V / (1 - s.nu)) + s.nu * np.log(M / s.nu)))   # (D.11), eps_Y = 1
            r.append(np.log(M) - np.log(s.nu * mc * Y / pm))                                         # (D.12)
            r.append(np.log(V) - np.log((1 - s.nu) * mc * Y / pv))                                   # (D.13)
            r.append(np.log(V) - (s.alpha * np.log(v(A, "u") * v(a, "K")) + (1 - s.alpha) * np.log(v(A, "L"))))  # (D.14)
            r.append(np.log(v(A, "w")) - np.log(pv * (1 - s.alpha) * V / v(A, "L")))                # (D.15)
            r.append(np.log(v(A, "rk")) - np.log(pv * s.alpha * V / v(a, "K")))                     # (D.16)
            r.append(v(A, "rk") / v(A, "u") - self.iota0 * s.iota1 * np.exp(s.iota1 * (v(A, "u") - 1)))  # (D.17)
            # (D.31) capital accumulation with MEI, (D.32) price of capital
            I, Im, Ip = v(A, "I"), v(a, "I"), v(P, "I")
            g, gp = I / Im, Ip / I
            r.append(v(A, "K") - (I * xi + (1 - s.delta_k) * v(a, "K")))
            r.append(v(A, "Qk") * xi - ((1 + s.gamma_I / 2 * (g - 1) ** 2 + s.gamma_I * g * (g - 1)) * v(A, "pI")
                                        - b * Lam * s.gamma_I * gp ** 2 * (gp - 1) * v(P, "pI")))
            # (D.25) domestic Phillips curve; pi_ii = (p_ii / p_ii,-1) pi_i
            Xd = v(A, "Cd") + v(A, "Isd") + v(A, "Id")
            Xdp = v(P, "Cd") + v(P, "Isd") + v(P, "Id")
            pid, pidp = v(A, "pid"), v(P, "pid")
            r.append((pid - 1) * pid - ((s.eps - 1) / s.kappa * (mc * s.eps / (s.eps - 1) - v(A, "pd"))
                                        + b * Lam * (pidp - 1) * pidp * Xdp / Xd))
            r.append(np.log(pid) - (np.log(v(A, "pd")) - np.log(v(a, "pd")) + np.log(v(A, "pi"))))
            # end-use bundles: (D.6)-(D.8) consumption, (D.29)-(D.30) investment, (D.18)-(D.19) materials
            for Z, key, pZ, pZp, pdsrc, pfsrc in [
                ("C", "c", 1.0, 1.0, v(A, "pd"), tau["c"] * v(A, "pf")),
                ("I", "I", v(A, "pI"), v(P, "pI"), v(A, "pd"), tau["I"] * v(A, "pf")),
                ("M", "m", v(A, "pm"), v(P, "pm"), v(A, "pmd"), v(A, "pmf"))]:
                wd, wf = self.om[(i, key)]
                et = s.eta
                Zt, Zp = v(A, Z), v(P, Z)
                Zd, Zf, Zdm, Zfm, Zdp, Zfp = (v(A, Z + "d"), v(A, Z + "f"), v(a, Z + "d"), v(a, Z + "f"),
                                              v(P, Z + "d"), v(P, Z + "f"))
                rr = (Zf / Zfm) * (Zdm / Zd)
                rrp = (Zfp / Zf) * (Zd / Zdp)
                Ps, Psp = s.psi / 2 * (rr - 1) ** 2, s.psi / 2 * (rrp - 1) ** 2
                agg = (wd ** (1 / et) * Zd ** ((et - 1) / et) + wf ** (1 / et) * ((1 - Ps) * Zf) ** ((et - 1) / et)) \
                    ** (et / (et - 1))
                r.append(np.log(Zt) - np.log(agg))
                if s.domestic_foc == "printed":
                    # domestic source: printed form, no adjustment-cost term (Psi_ii = 0)
                    r.append(np.log(pdsrc) - np.log(pZ * wd ** (1 / et) * (Zt / Zd) ** (1 / et)))
                else:
                    # full cost minimisation: Z_ii enters Psi_ij today and tomorrow (eq. 3, D.7)
                    cross = (pZ * wf ** (1 / et) * (Zt / ((1 - Ps) * Zf)) ** (1 / et) * Zf * s.psi * (rr - 1) * rr / Zd
                             - b * Lam * pZp * wf ** (1 / et) * (Zp / ((1 - Psp) * Zfp)) ** (1 / et) * Zfp * s.psi
                             * (rrp - 1) * rrp / Zd)
                    r.append(np.log(pdsrc) - np.log(pZ * wd ** (1 / et) * (Zt / Zd) ** (1 / et) + cross))
                # foreign source: derivative of the aggregator with the quadratic cost, today and tomorrow
                lhs = pfsrc
                rhs = (pZ * wf ** (1 / et) * (Zt / ((1 - Ps) * Zf)) ** (1 / et) * ((1 - Ps) - s.psi * (rr - 1) * rr)
                       + b * Lam * pZp * wf ** (1 / et) * (Zp / ((1 - Psp) * Zfp)) ** (1 / et)
                       * s.psi * (rrp - 1) * rrp * Zfp / Zf)
                r.append(lhs / rhs - 1)
            # inventories, (D.20)-(D.24), for the domestic (d) and imported (f) materials of country i
            for X, price, tm in [("d", v(A, "pd"), 1.0), ("f", v(A, "pf"), tau["m"])]:
                MX, Mt, S, Is, qs, pmX = (v(A, n + X) for n in ("M", "Mt", "S", "Is", "qs", "pm"))
                Sm = v(a, "S" + X)
                IsSS = self.ss_level[f"Is{X}{i}"]
                r.append(np.log(MX) - ((1 - s.chi) * np.log(Mt / (1 - s.chi)) + s.chi * np.log(Sm / s.chi)))  # (D.20)
                r.append(np.log(Mt) - np.log((1 - s.chi) * (pmX / qs) * MX))                              # (D.21)
                r.append(qs - b * Lam * (v(P, "pm" + X) * s.chi * v(P, "M" + X) / S + (1 - s.delta_s) * v(P, "qs" + X)))  # (D.22)
                if s.inv_cost_units == "proportional":
                    r.append(qs - (1 + s.gamma_s * (Is / IsSS - 1)) * tm * price)                         # (D.23)
                else:
                    r.append(qs - (1 + s.gamma_s * (Is - IsSS)) * tm * price)
                r.append(S - ((1 - s.delta_s) * Sm + Is - Mt))                                            # (D.24)
            # (D.33) goods market clearing, with the utilization cost a(u) K of (D.39)
            n_i, n_o = (s.n1, s.n2) if i == 1 else (s.n2, s.n1)
            exports = (n_o / n_i) * (A[f"Cf{o}"] + A[f"Isf{o}"] + A[f"If{o}"])
            au = self.iota0 * (np.exp(s.iota1 * (v(A, "u") - 1)) - 1) * v(a, "K")
            r.append(np.log(Y) - np.log(Xd + exports + au))
            # import prices
            if i == 1:
                # (D.27): RoW exporters set dollar prices with Rotemberg costs; pi_12 = (p_12/p_12,-1) pi_1
                Xf, Xfp = A["Cf1"] + A["Isf1"] + A["If1"], P["Cf1"] + P["Isf1"] + P["If1"]
                Lam2 = P["Uc2"] / A["Uc2"]
                pif, pifp = A["pif1"], P["pif1"]
                r.append((pif - 1) * pif - ((s.eps - 1) / s.kappa_star2 * (A["mc2"] * s.eps / (s.eps - 1) - A["Q"] * A["pf1"])
                                            + b * Lam2 * (pifp - 1) * pifp * Xfp / Xf))
                r.append(np.log(pif) - (np.log(A["pf1"]) - np.log(a["pf1"]) + np.log(A["pi1"])))
            else:
                # (D.26): law of one price for U.S. exports, Q_12 p_21 = p_11
                r.append(np.log(A["pf2"]) - np.log(A["Q"] * A["pd1"]))
        # (D.4) RoW Euler equation for U.S. bonds with the holding cost and the UIP shock
        Lam2 = P["Uc2"] / A["Uc2"]
        wedge = 1 + s.phi_B * (A["B"] - s.bbar)
        if s.uip_entry == "multiplicative":
            lhs = wedge * np.exp(ex["uip"])
        else:  # as printed: the shock scales phi_B, which has no first-order effect when B = bbar
            lhs = 1 + s.phi_B * np.exp(ex["uip"]) * (A["B"] - s.bbar)
        r.append(lhs - b * Lam2 * A["R1"] / P["pi1"] * P["Q"] / A["Q"])
        # (D.35)-(D.37) RoW balance of payments
        EX2 = A["pd2"] * A["Y2"] - A["pd2"] * (A["Cd2"] + A["Isd2"] + A["Id2"])
        IM2 = A["pf2"] * (A["Cf2"] + A["Isf2"] + A["If2"])
        r.append(A["B"] + s.phi_B / 2 * (A["B"] - s.bbar) ** 2 - a["B"] * (A["Q"] / a["Q"]) * a["R1"] / A["pi1"]
                 - (EX2 - IM2))
        return np.array(r)

    # ------------------------------------------------------------------ linearization and solution
    def jacobians(self, h=1e-6):
        x = self.xss
        e0 = np.zeros(len(EXO))
        f0 = self.residuals(x, x, x, e0)
        n = self.n
        J = [np.zeros((len(f0), n)) for _ in range(3)]
        for k in range(n):
            for pos in range(3):
                xs = [x.copy(), x.copy(), x.copy()]
                xs[pos][k] += h
                fp = self.residuals(*xs, e0)
                xs[pos][k] -= 2 * h
                fm = self.residuals(*xs, e0)
                J[pos][:, k] = (fp - fm) / (2 * h)
        Je = np.zeros((len(f0), len(EXO)))
        for k in range(len(EXO)):
            ep, em = e0.copy(), e0.copy()
            ep[k] += h
            em[k] -= h
            Je[:, k] = (self.residuals(x, x, x, ep) - self.residuals(x, x, x, em)) / (2 * h)
        self.f0 = f0
        self.Jm, self.J0, self.Jp, self.Je = J[0], J[1], J[2], Je
        return f0

    def solve_path(self, epath, T=None):
        """Deviations from steady state (logs; level for B) for a known path of exogenous log deviations.

        epath: array (T_e, 5), period 0 is the first quarter of the experiment. Agents know the whole path in
        period 0 (perfect foresight in the linear model)."""
        T = T or self.s.T_HORIZON
        n = self.n
        E = np.zeros((T, len(EXO)))
        E[:min(T, len(epath))] = epath[:T]
        blocks = []
        Jm, J0, Jp = sp.csr_matrix(self.Jm), sp.csr_matrix(self.J0), sp.csr_matrix(self.Jp)
        A = sp.kron(sp.eye(T), J0) + sp.kron(sp.eye(T, k=-1), Jm) + sp.kron(sp.eye(T, k=1), Jp)
        rhs = -(E @ self.Je.T).ravel()
        dx = spla.spsolve(A.tocsc(), rhs)
        return dx.reshape(T, n)
