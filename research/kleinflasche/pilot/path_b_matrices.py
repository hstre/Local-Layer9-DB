"""Path B: explicit matrix representation with projection onto the physical polarization spaces,
for C-48 to C-51 (Kleinflasche, Part IV §5).

Principle: build the representation matrices themselves and project. Exact rational arithmetic,
pure Python, no floating point.

* Transverse space V = Q^9. The reflection is taken along a *non-axis* unit vector
  n = (1, 2, 2, 0, ...)/3 and the half-turn in the plane of n and m = (2, 1, -2, 0, ...)/3, so the
  matrices are not diagonal (a deliberate difference from the axis-aligned scripts in the
  manuscript repository). Axis-aligned versions are run as controls.
* Graviton: Sym^2 V (45), projected along the invariant metric onto the traceless part (44).
* Three-form: Lambda^3 V (84) through 3x3 minors, times the intrinsic parity.
* Gravitino: V (x) S (144) with S the real 16-dimensional spinor of Spin(9); real Clifford
  generators from octonion left multiplications; projection onto the gamma-traceless kernel
  (128) by P = 1 - T^t T / 9, where T is the gamma-trace map.
* Supercharges: real 32-dimensional Majorana representation of Cl(10,1).
* Pin lift of a reflection: n.Gamma (squares to +1, Pin+ convention); both signs are run. The
  half-turn lifts to (n.Gamma)(m.Gamma), which squares to -1.

Each quantity is a trace or the rank of a projector, computed from the matrices.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import combinations, combinations_with_replacement

Matrix = list[list[F]]


# ── exact linear algebra ──────────────────────────────────────────────────────────────────────

def zeros(r: int, c: int) -> Matrix:
    return [[F(0)] * c for _ in range(r)]


def eye(n: int) -> Matrix:
    m = zeros(n, n)
    for i in range(n):
        m[i][i] = F(1)
    return m


def mul(a: Matrix, b: Matrix) -> Matrix:
    out = zeros(len(a), len(b[0]))
    cols = len(b[0])
    for i, row in enumerate(a):
        oi = out[i]
        for k, x in enumerate(row):
            if x:
                bk = b[k]
                for j in range(cols):
                    if bk[j]:
                        oi[j] += x * bk[j]
    return out


def add(a: Matrix, b: Matrix, s: F = F(1)) -> Matrix:
    return [[x + s * y for x, y in zip(ra, rb, strict=True)] for ra, rb in zip(a, b, strict=True)]


def scale(a: Matrix, s: F) -> Matrix:
    return [[s * x for x in r] for r in a]


def tr(a: Matrix) -> F:
    return sum((a[i][i] for i in range(len(a))), F(0))


def transpose(a: Matrix) -> Matrix:
    return [list(r) for r in zip(*a, strict=True)]


def kron(a: Matrix, b: Matrix) -> Matrix:
    rb, cb = len(b), len(b[0])
    out = zeros(len(a) * rb, len(a[0]) * cb)
    for i, ra in enumerate(a):
        for j, x in enumerate(ra):
            if x:
                for k in range(rb):
                    for m in range(cb):
                        if b[k][m]:
                            out[i * rb + k][j * cb + m] = x * b[k][m]
    return out


def rank(a: Matrix) -> int:
    m = [list(r) for r in a]
    rows, cols, r = len(m), len(m[0]), 0
    for c in range(cols):
        piv = next((i for i in range(r, rows) if m[i][c]), None)
        if piv is None:
            continue
        m[r], m[piv] = m[piv], m[r]
        inv = 1 / m[r][c]
        m[r] = [x * inv for x in m[r]]
        for i in range(rows):
            if i != r and m[i][c]:
                f = m[i][c]
                m[i] = [x - f * y for x, y in zip(m[i], m[r], strict=True)]
        r += 1
        if r == rows:
            break
    return r


def det(a: Matrix) -> F:
    m = [list(r) for r in a]
    n, d = len(m), F(1)
    for c in range(n):
        piv = next((i for i in range(c, n) if m[i][c]), None)
        if piv is None:
            return F(0)
        if piv != c:
            m[c], m[piv] = m[piv], m[c]
            d = -d
        d *= m[c][c]
        for i in range(c + 1, n):
            f = m[i][c] / m[c][c]
            if f:
                m[i] = [x - f * y for x, y in zip(m[i], m[c], strict=True)]
    return d


def equal(a: Matrix, b: Matrix) -> bool:
    return all(x == y for ra, rb in zip(a, b, strict=True) for x, y in zip(ra, rb, strict=True))


# ── Clifford algebra: real 16-dim spinor of Spin(9) from octonions ───────────────────────────

# Cayley multiplication: e_i e_j = e_k for (i, j, k) cyclic in these triples, e_i^2 = -1.
TRIPLES = [(1, 2, 3), (1, 4, 5), (1, 7, 6), (2, 4, 6), (2, 5, 7), (3, 4, 7), (3, 6, 5)]


def octonion_left(i: int) -> Matrix:
    prod: dict[tuple[int, int], tuple[int, int]] = {}
    for a, b, c in TRIPLES:
        for x, y, z in ((a, b, c), (b, c, a), (c, a, b)):
            prod[(x, y)] = (1, z)
            prod[(y, x)] = (-1, z)
    m = zeros(8, 8)
    for j in range(8):          # column: e_i * e_j
        if j == 0:
            s, k = 1, i
        elif j == i:
            s, k = -1, 0
        else:
            s, k = prod[(i, j)]
        m[k][j] = F(s)
    return m


def gammas9() -> list[Matrix]:
    z8, i8 = zeros(8, 8), eye(8)
    out = []
    for i in range(1, 8):
        L = octonion_left(i)
        out.append([ra + rb for ra, rb in zip(z8, L, strict=True)]
                   + [ra + rb for ra, rb in zip(transpose(L), z8, strict=True)])
    out.append([ra + rb for ra, rb in zip(z8, i8, strict=True)]
               + [ra + rb for ra, rb in zip(i8, z8, strict=True)])
    out.append([ra + rb for ra, rb in zip(i8, z8, strict=True)]
               + [ra + rb for ra, rb in zip(z8, scale(i8, F(-1)), strict=True)])
    return out


def check_clifford(g: list[Matrix], signature: list[int]) -> None:
    n = len(g[0])
    for a in range(len(g)):
        for b in range(a, len(g)):
            ab = add(mul(g[a], g[b]), mul(g[b], g[a]))
            want = scale(eye(n), F(2 * signature[a])) if a == b else zeros(n, n)
            assert equal(ab, want), (a, b)


def gammas11(g9: list[Matrix]) -> list[Matrix]:
    sz = [[F(1), F(0)], [F(0), F(-1)]]
    sx = [[F(0), F(1)], [F(1), F(0)]]
    ep = [[F(0), F(1)], [F(-1), F(0)]]          # squares to -1: the time direction
    i16 = eye(16)
    return [kron(x, sz) for x in g9] + [kron(i16, sx), kron(i16, ep)]


# ── the transverse transformations ────────────────────────────────────────────────────────────

def vec(*xs: int, d: int = 1) -> list[F]:
    return [F(x, d) for x in xs] + [F(0)] * (9 - len(xs))


def reflection(n: list[F]) -> Matrix:
    nn = sum(x * x for x in n)
    return [[(F(1) if i == j else F(0)) - 2 * n[i] * n[j] / nn for j in range(9)]
            for i in range(9)]


def lift(n: list[F], g: list[Matrix]) -> Matrix:
    """n.Gamma for a unit vector n (Pin lift of the reflection along n)."""
    out = zeros(16, 16)
    for a in range(9):
        if n[a]:
            out = add(out, g[a], n[a])
    return out


# ── representations and projections ───────────────────────────────────────────────────────────

def sym2(R: Matrix) -> tuple[Matrix, Matrix]:
    """Matrix of R on Sym^2 V (monomial basis e_i e_j, i <= j) and the projector onto the
    traceless part along the invariant metric."""
    basis = list(combinations_with_replacement(range(9), 2))
    idx = {b: n for n, b in enumerate(basis)}
    S = zeros(45, 45)
    for col, (i, j) in enumerate(basis):
        for k in range(9):
            for m in range(9):
                c = R[k][i] * R[m][j]
                if c:
                    S[idx[(min(k, m), max(k, m))]][col] += c
    tau = [F(1) if i == j else F(0) for i, j in basis]          # trace functional
    delta = [[F(1)] if i == j else [F(0)] for i, j in basis]    # the metric
    P = add(eye(45), mul(delta, [tau]), F(-1, 9))
    return S, P


def lambda3(R: Matrix) -> Matrix:
    basis = list(combinations(range(9), 3))
    return [[det([[R[a][i] for i in col] for a in row]) for col in basis] for row in basis]


def gamma_trace_projector(g: list[Matrix]) -> Matrix:
    T = zeros(16, 144)                       # T(e_a (x) psi) = Gamma_a psi
    for a in range(9):
        for r in range(16):
            for s in range(16):
                if g[a][r][s]:
                    T[r][a * 16 + s] = g[a][r][s]
    assert equal(mul(T, transpose(T)), scale(eye(16), F(9)))
    return add(eye(144), mul(transpose(T), T), F(-1, 9))


def physical(R: Matrix, U: Matrix, eta: int, P_grav: Matrix) -> dict[str, F | int]:
    S, P = sym2(R)
    assert equal(mul(S, P), mul(P, S)) and equal(mul(P, P), P) and rank(P) == 44
    L3 = scale(lambda3(R), F(eta))
    M = kron(R, U)
    assert equal(mul(M, P_grav), mul(P_grav, M))
    out: dict[str, F | int] = {
        "graviton": tr(mul(S, P)), "three_form": tr(L3), "gravitino": tr(mul(M, P_grav)),
        "det": det(R),
    }
    if equal(mul(M, M), eye(144)):                 # an involution: count invariant states
        half = F(1, 2)
        out["inv_graviton"] = rank(mul(scale(add(eye(45), S), half), P))
        out["inv_three_form"] = rank(scale(add(eye(84), L3), half))
        out["inv_gravitino"] = rank(mul(scale(add(eye(144), M), half), P_grav))
    return out


def main() -> None:
    g9 = gammas9()
    check_clifford(g9, [1] * 9)
    g11 = gammas11(g9)
    check_clifford(g11, [1] * 10 + [-1])
    P_grav = gamma_trace_projector(g9)
    assert equal(mul(P_grav, P_grav), P_grav) and rank(P_grav) == 128
    n, m = vec(1, 2, 2, d=3), vec(2, 1, -2, d=3)
    assert sum(x * y for x, y in zip(n, m, strict=True)) == 0
    e1, e2 = vec(1), vec(0, 1)
    results = {}
    for tag, nn, mm in (("non-axis", n, m), ("axis control", e1, e2)):
        Rn, Rm = reflection(nn), reflection(mm)
        Un, Um = lift(nn, g9), lift(mm, g9)
        assert equal(mul(Un, Un), eye(16))
        for sign in (1, -1):
            r48 = physical(Rn, scale(Un, F(sign)), -1, P_grav)
            r50 = physical(Rn, scale(Un, F(sign)), +1, P_grav)
            half = mul(Rn, Rm)
            Uh = scale(mul(Un, Um), F(sign))
            assert equal(mul(Uh, Uh), scale(eye(16), F(-1)))       # lift squares to -1
            r49 = physical(half, Uh, int(det(half)), P_grav)
            results[(tag, sign)] = (r48, r50, r49)
            print(f"[{tag}, lift sign {sign:+d}] "
                  f"C-48 ({r48['graviton']}, {r48['three_form']}, {r48['gravitino']}) "
                  f"det {r48['det']}; C-50 ({r50['graviton']}, {r50['three_form']}, "
                  f"{r50['gravitino']}); C-49 ({r49['graviton']}, {r49['three_form']}, "
                  f"{r49['gravitino']}) det {r49['det']}")
            assert (r48["graviton"], r48["three_form"], r48["gravitino"]) == (28, -28, 0)
            assert (r50["graviton"], r50["three_form"], r50["gravitino"]) == (28, 28, 0)
            assert (r49["graviton"], r49["three_form"], r49["gravitino"]) == (16, 0, 0)
            assert r48["det"] == -1 and r49["det"] == 1
            assert "inv_gravitino" not in r49            # no periodic fermion count for C-49
            inv = (r48["inv_graviton"], r48["inv_three_form"], r48["inv_gravitino"])
            print(f"    C-51 projected dimensions graviton {inv[0]}, three-form {inv[1]}, "
                  f"gravitino {inv[2]}: bosons {inv[0] + inv[1]}, fermions {inv[2]}")
            assert inv == (36, 28, 64)
    # supercharges: reflection of a transverse spatial direction on the 32 Majorana components
    for sign in (1, -1):
        L = zeros(32, 32)
        for a in range(9):
            if n[a]:
                L = add(L, g11[a], n[a] * sign)
        assert equal(mul(L, L), eye(32))
        kept = rank(scale(add(eye(32), L), F(1, 2)))
        print(f"C-51 supercharges kept by the reflection projector (lift sign {sign:+d}): "
              f"{kept} of 32")
        assert kept == 16
    print("All path B assertions passed.")


if __name__ == "__main__":
    main()
