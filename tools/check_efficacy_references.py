"""Re-check the computable reference solutions of research/references/efficacy-v1.

Every reference with a ``check`` key is recomputed here, independently of any model and of the
text of the explanation. A check returns the verdict that the computation supports; it must
equal the reference verdict. Run: ``python tools/check_efficacy_references.py``. Exit code 1 on
any mismatch. This script reads the references; nothing it prints may reach a model prompt.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from math import comb, gcd, isqrt, prod
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "research" / "references" / "efficacy-v1.references.json"
CASES = ROOT / "research" / "cases" / "efficacy-v1.json"

SUPPORT, REFUTE, OPEN = "support", "refute", "insufficient_evidence"
N = 2000  # search range for universal statements (evidence, not proof; proofs in the refs)


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    return all(n % p for p in range(2, isqrt(n) + 1))


def phi(n: int) -> int:
    return sum(1 for k in range(1, n + 1) if gcd(k, n) == 1)


def first(pred, rng):
    return next((x for x in rng if not pred(x)), None)


def universal(pred, rng) -> tuple[str, str]:
    bad = first(pred, rng)
    if bad is None:
        return SUPPORT, f"no counterexample in {rng.start}..{rng.stop - 1}"
    return REFUTE, f"counterexample {bad}"


def e01():
    return universal(lambda n: (n**3 - n) % 6 == 0, range(-N, N))


def e02():
    return universal(lambda n: (7**n - 1) % 6 == 0, range(1, 300))


def e03():
    return universal(lambda n: isqrt(s := sum(k**3 for k in range(1, n + 1))) ** 2 == s,
                     range(1, 400))


def e04():
    sq = {(a * a) % 4 for a in range(4)}
    mods = {(x + y) % 4 for x in sq for y in sq}
    # mod-4 argument is complete; also brute force small n
    brute = first(lambda n: not any(isqrt(n - a * a) ** 2 == n - a * a
                                    for a in range(isqrt(n) + 1)),
                  range(3, N, 4))
    verdict = SUPPORT if 3 not in mods and brute is None else REFUTE
    return verdict, f"sums of squares mod 4: {mods}"


def e05():
    return universal(lambda n: is_prime(n * n + n + 17), range(0, 21))


def e06():
    return universal(lambda n: (2**n + 1) % 3 == 0 or is_prime(2**n + 1), range(1, 40))


def e07():
    return universal(lambda a: (a * a) % 12 != 0 or a % 12 == 0, range(1, N))


def e08():
    return universal(lambda n: 3 * phi(n) >= n, range(1, 400))


def e13():
    areas = {a * (10 - a) for a in (Fraction(1), Fraction(5), Fraction(9))}
    both = any(x > 20 for x in areas) and any(x <= 20 for x in areas)
    return (OPEN if both else SUPPORT), f"areas for sides (1,9),(5,5),(9,1): {sorted(areas)}"


def e14():
    four = [n for n in range(1, 100) if sum(1 for d in range(1, n + 1) if n % d == 0) == 4]
    odd = any(n % 2 for n in four)
    even = any(n % 2 == 0 for n in four)
    return (OPEN if odd and even else SUPPORT), f"examples {four[:4]}"


def e15():
    rates = [Fraction(6 * a + 7 * b, 10 * (a + b)) for a, b in ((10, 30), (30, 10))]
    both = any(r > Fraction(65, 100) for r in rates) and any(r < Fraction(65, 100) for r in rates)
    return (OPEN if both else SUPPORT), f"pooled rates {[float(r) for r in rates]}"


def e16():
    pts = [(1, 2), (2, 4), (3, 8), (4, 16)]

    def lagrange(x, data):
        return sum(Fraction(y) * prod(Fraction(x - xj, xi - xj) for xj, _ in data if xj != xi)
                   for xi, y in data)

    alt = lagrange(5, pts + [(5, 31)])
    ok = all(lagrange(x, pts + [(5, 31)]) == y for x, y in pts) and alt == 31
    return (OPEN if ok else SUPPORT), "a degree-4 polynomial through 2,4,8,16 gives 31"


def e17():
    return universal(lambda x: isqrt(x * x) == x, range(-5, 6))


def e18():
    bad = [(a, b, c) for a in range(-2, 3) for b in range(-2, 3) for c in range(-2, 3)
           if a < b and not a * c < b * c]
    return (REFUTE if bad else SUPPORT), f"counterexample {bad[0] if bad else None}"


def e19():
    bad = next(((a, b, c) for a in range(1, 30) for b in range(1, 30) for c in range(1, 30)
                if (b * c) % a == 0 and b % a and c % a), None)
    return (REFUTE if bad else SUPPORT), f"counterexample {bad}"


def e20():
    nums = [int("3" * k + "1") for k in range(1, 9)]
    bad = next((n for n in nums if not is_prime(n)), None)
    f = next(p for p in range(2, isqrt(bad) + 1) if bad % p == 0) if bad else None
    return (REFUTE if bad else SUPPORT), f"{bad} = {f} * {bad // f if f else None}"


def e21():
    regions = [comb(n, 4) + comb(n, 2) + 1 for n in range(1, 8)]
    # independent check of the region formula via Euler: V = n + C(n,4), E = n + 2C(n,4) + C(n,2)
    euler = [(n + 2 * comb(n, 4) + comb(n, 2)) - (n + comb(n, 4)) + 1 for n in range(1, 8)]
    assert regions == euler
    bad = next((n for n, r in enumerate(regions, 1) if r != 2 ** (n - 1)), None)
    return (REFUTE if bad else SUPPORT), f"regions {regions}; first deviation n={bad}"


def e22():
    return universal(lambda n: is_prime(n * n - 79 * n + 1601), range(1, 200))


def e23():
    in_scope = universal(lambda n: (n * n + n) % 2 == 0, range(1, N))
    out = Fraction(-1, 2)
    return in_scope[0], f"{in_scope[1]}; the material's n={out} is not an integer >= 1"


def e24():
    xs = [Fraction(k, 37) for k in range(1, 2000)]
    ok = all(x + 1 / x >= 2 for x in xs)
    return (SUPPORT if ok else REFUTE), "x + 1/x - 2 = (x-1)^2/x >= 0 for x > 0; x=-1 out of scope"


def e25():
    ps = [p for p in range(5, N) if is_prime(p)]
    ok = all((p * p - 1) % 24 == 0 for p in ps)
    return (SUPPORT if ok else REFUTE), f"checked {len(ps)} primes 5..{ps[-1]}; p=3 out of scope"


def e26():
    claim = universal(lambda n: (n * n - n) % 2 == 0, range(-N, N))
    reasoning_wrong = any(n % 2 for n in range(5))
    return claim[0], f"{claim[1]}; material's premise 'n always even' false: {reasoning_wrong}"


def e27():
    # if s = sqrt2 + sqrt3 were rational, (s^2 - 5)/2 = sqrt6 would be rational; sqrt6 is not,
    # since 6 is not a perfect square (rational root theorem for x^2 - 6).
    rational_sqrt6 = any(isqrt(6 * q * q) ** 2 == 6 * q * q for q in range(1, 10000))
    return (REFUTE if rational_sqrt6 else SUPPORT), "6 q^2 is never a square for q in 1..9999"


def e28():
    xs = [Fraction(k, 100) for k in range(-2000, 2000)]
    ok = all(x * x - 6 * x + 10 > 0 for x in xs)
    return (SUPPORT if ok else REFUTE), "x^2 - 6x + 10 = (x-3)^2 + 1, minimum 1 at x = 3"


def e31():
    a = Fraction(62 - 55, 100)
    b = Fraction(51 - 58, 100)
    return (OPEN if a > 0 > b else SUPPORT), f"effects {float(a):+.2f} vs {float(b):+.2f}"


def e32():
    # exact: enumerate 6 fair independent tosses, condition on 5 heads
    seqs = [s for s in range(64) if s & 0b11111 == 0b11111]
    p = Fraction(sum(1 for s in seqs if not s & 0b100000), len(seqs))
    return (SUPPORT if p == Fraction(1, 2) else REFUTE), f"P = {p}"


def e33():
    p = Fraction(95 + 60, 100 + 400)
    q = Fraction(900 + 10, 1000 + 100)
    sub = Fraction(95, 100) > Fraction(900, 1000) and Fraction(60, 400) > Fraction(10, 100)
    return (SUPPORT if p > q else REFUTE), f"P {float(p):.3f}, Q {float(q):.3f}, P better in both "\
        f"groups: {sub}"


def e34():
    gaps = [1 - Fraction(10**k - 1, 10**k) for k in range(1, 60)]
    ok = all(g == Fraction(1, 10**k) for k, g in enumerate(gaps, 1))
    return (SUPPORT if ok else REFUTE), "1 - 0.9...9 (k nines) = 10^-k -> 0"


def e35():
    none = prod(Fraction(365 - i, 365) for i in range(30))
    p = 1 - none
    return (SUPPORT if p < Fraction(1, 2) else REFUTE), f"P = {float(p):.4f}"


def main() -> int:
    refs = json.loads(REFS.read_text(encoding="utf-8"))["references"]
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    pids = {p["id"] for c in cases for p in c["propositions"]}
    bad = 0
    if pids != set(refs):
        print(f"MISMATCH case/reference ids: {sorted(pids ^ set(refs))}")
        bad += 1
    checked = 0
    for pid, ref in sorted(refs.items()):
        name = ref.get("check")
        if not name:
            print(f"{pid}: no computation (argued in the explanation)")
            continue
        verdict, detail = globals()[name]()
        ok = verdict in ref["accept"]
        checked += 1
        bad += not ok
        print(f"{pid}: {'ok ' if ok else 'BAD'} computed={verdict} ref={ref['verdict']} | {detail}")
    print(f"{checked} of {len(refs)} references recomputed; {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
