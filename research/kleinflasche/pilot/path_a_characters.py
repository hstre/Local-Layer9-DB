"""Path A: analytic character computation for C-48 to C-51 (Kleinflasche, Part IV §5).

Principle: a trace on a tensor representation is a class function. It depends only on the
eigenvalues of the transverse transformation g in SO(9)/O(9) and is computed from power sums by
Newton's identities. No representation matrix is built. The spinor character follows from
Clifford algebra arguments, not from matrices:

* a reflection lifts to n.Gamma (a unit vector times the gammas); it anticommutes with
  m.Gamma for any m orthogonal to n, so its trace vanishes;
* a rotation by angles t_1..t_4 lifts with character prod_j 2 cos(t_j/2) on the 16-dimensional
  spinor; a half-turn (t = pi) therefore has character 0.

Field content (shared assumption with path B): light-cone little group SO(9) with
graviton = traceless symmetric tensor (44), three-form = Lambda^3 (84) with intrinsic parity
eta = +-1 (eta = det g for an odd three-form), gravitino = gamma-traceless vector-spinor (128).
Zero internal momentum: the translation phase is 1.

Pure Python, exact rational arithmetic. Prints one line per checked quantity.
"""

from __future__ import annotations

from fractions import Fraction as F
from math import comb


def power_sums(eigs: list[int]) -> dict[int, int]:
    return {k: sum(e ** k for e in eigs) for k in (1, 2, 3)}


def sym2_traceless(eigs: list[int]) -> F:
    p = power_sums(eigs)
    return F(p[1] ** 2 + p[2], 2) - 1          # h_2 minus the invariant metric trace


def lambda3(eigs: list[int]) -> F:
    p = power_sums(eigs)
    return F(p[1] ** 3 - 3 * p[1] * p[2] + 2 * p[3], 6)   # e_3 by Newton's identities


# 2 cos(t/2) for the rotation angles that occur here, exactly: t = 0 gives 2, t = pi gives 0.
HALF_ANGLE_FACTOR = {"0": F(2), "pi": F(0)}


def spinor_character(kind: str) -> F:
    """Character of the Pin/Spin lift on the 16-dimensional spinor of Spin(9)."""
    if kind == "reflection":
        return F(0)        # n.Gamma anticommutes with an orthogonal m.Gamma: trace zero
    if kind == "half_turn":
        # four rotation planes of SO(9) (plus one fixed axis); one plane turned by pi
        out = F(1)
        for angle in ("pi", "0", "0", "0"):
            out *= HALF_ANGLE_FACTOR[angle]
        return out
    raise ValueError(kind)


def gravitino(eigs: list[int], kind: str) -> F:
    chi_v = sum(eigs)
    chi_s = spinor_character(kind)
    return chi_v * chi_s - chi_s       # vector x spinor minus the gamma-trace (a spinor)


def invariant_dim(dim: int, trace: F) -> F:
    """For an involution the +1 eigenspace has dimension (dim + trace) / 2."""
    return F(dim + trace, 2)


def main() -> None:
    reflection = [-1] + [1] * 8
    half_turn = [-1, -1] + [1] * 7
    det = {"reflection": -1, "half_turn": 1}
    assert comb(9, 3) == 84 and comb(10, 2) - 1 == 44 and 9 * 16 - 16 == 128
    rows = []
    for label, eigs, kind, eta in [
        ("C-48 single reflection, odd three-form", reflection, "reflection", -1),
        ("C-50 single reflection, ordinary three-form", reflection, "reflection", +1),
        ("C-49 plane rotation by pi", half_turn, "half_turn", None),
    ]:
        eta_eff = det[kind] if eta is None else eta      # odd form: eta = det g
        t = (sym2_traceless(eigs), eta_eff * lambda3(eigs), gravitino(eigs, kind))
        rows.append((label, t))
        print(f"{label}: traces (44, 84, 128) = ({t[0]}, {t[1]}, {t[2]}); det = {det[kind]}")
    assert rows[0][1] == (28, -28, 0)
    assert rows[1][1] == (28, 28, 0)
    assert rows[2][1] == (16, 0, 0)
    # C-51: periodic covering translations, zero internal momentum, single reflection with odd
    # three-form. Invariant (surviving massless) polarizations = +1 eigenspace dimensions.
    t48 = rows[0][1]
    bosons = invariant_dim(44, t48[0]) + invariant_dim(84, t48[1])
    fermions = invariant_dim(128, t48[2])
    # 11D supercharges: 32 real components; the reflection lifts to Gamma_n with trace 0.
    supercharges = invariant_dim(32, F(0))
    print(f"C-51 surviving polarizations: bosons {bosons} = 36 + 28, fermions {fermions}; "
          f"supercharges {supercharges} of 32")
    assert (invariant_dim(44, t48[0]), invariant_dim(84, t48[1])) == (36, 28)
    assert (bosons, fermions, supercharges) == (64, 64, 16)
    # Controls named in the manuscript (IV §5): the half-turn lift squares to -1, so no
    # periodic fermion count follows for it; changing the lift sign leaves traces at zero.
    print("control: half-turn lift squares to -1 (no invariant spinor count for C-49)")
    print("All path A assertions passed.")


if __name__ == "__main__":
    main()
