"""Newtonsche Eigenkraft einer Hantel in der flachen Kleinflasche x R.

Raum: (x,y,z) ~ (x+a,y,z) ~ (-x,y+L,z), z offen. Hantel: zwei Massen M/2 bei X +- d/2.
Einheiten G = M = a = L = 1. Raumperiode der Kraft: a/2. Bilder wirken instantan.

Weg A: Schwerpunktkraft aus den Bildreihen (Poisson-summiert), Integral ueber den Weg.
Weg B: Potentialdifferenz, Formel aus ChatGPTs Gegenrechnung (22.12.2026).
Beide Wege teilen das Modell (Newton, fester Raum). Sie pruefen nicht die ART.
"""
import numpy as np
from scipy.special import k0, k1

N = np.arange(1, 200001, 2)


def row_sum(u):
    """Summe ueber k und ungerade n von (u-k)/((u-k)^2+n^2)^(3/2)."""
    u = (u + 0.5) % 1 - 0.5
    if abs(u) < 1e-12:
        return 0.0
    s = np.pi / np.tan(np.pi * u)
    p = np.arange(1, 80)
    for k in range(-6, 7):
        d = u - k
        if abs(d) < 0.12:
            s += 2 * (d / (d * d + N * N) ** 1.5).sum() + d / (2 * 200001**2) - 1 / d
        else:
            s += np.sign(d) * 2 * ((-1.0) ** p * np.pi * p * k1(np.pi * p * abs(d))).sum()
    return s


def force(X, d):
    return -0.25 * (2 * row_sum(2 * X) + row_sum(2 * X + d) + row_sum(2 * X - d))


def work(length, steps=4000):
    xs = (np.arange(steps) + 0.5) / steps * 0.5
    return float(np.mean([force(x, length(x)) for x in xs]) * 0.5)


def switched_formula(short, long):
    odd = np.arange(1, 40, 2)
    return float(8 * sum(k0(2 * np.pi * n * j)
                         * (np.cos(np.pi * n * short) ** 2 - np.cos(np.pi * n * long) ** 2)
                         for n in odd for j in odd))


def barrier(length, steps=2000):
    """Noetige kinetische Energie bei X=0, um das feste Programm d(X) zu durchlaufen."""
    xs = (np.arange(steps) + 0.5) / steps * 0.5
    return float(-np.cumsum([force(x, length(x)) for x in xs]).min() * 0.5 / steps)


GRID = np.linspace(-0.5, 0.5, 4001)
_TAB = None


def _fast_force(x, d):
    global _TAB
    if _TAB is None:
        _TAB = np.array([row_sum(u) if abs(abs(u) - 0.5) > 1e-9 else 0.0 for u in GRID])
    g = lambda u: np.interp((u + 0.5) % 1 - 0.5, GRID, _TAB)
    return -0.25 * (2 * g(2 * x) + g(2 * x + d) + g(2 * x - d))


def feedback(X, dmin, dmax, rate, tmax, dt=0.01, stop=True):
    """Start aus der Ruhe, Laenge rueckgekoppelt nach Vorzeichen von Kraft und Tempo.

    rate: groesste Aenderung von d pro Zeit. stop: Abbruch beim Ueberqueren von |X| = 1/4.
    F(k/4, d) = 0 gilt exakt fuer jede Laenge; dort wird nicht integriert, weil sonst nur
    Rundungsfehler verstaerkt werden.
    """
    if float(4 * X).is_integer():
        return None
    v, d, t = 0.0, dmin, 0.0
    while t < tmax:
        goal = max((dmin, dmax), key=lambda q: _fast_force(X, q) * (1 if v >= 0 else -1))
        d += np.clip(goal - d, -rate * dt, rate * dt)
        v += _fast_force(X, d) * dt
        X += v * dt
        t += dt
        if stop and abs(X) > 0.25:
            return t, v
    return None if stop else (t, v)


if __name__ == "__main__":
    print("Kraft X=1/8, d=0     %.8f" % force(0.125, 0.0))
    print("Kraft X=1/8, d=0.25  %.8f" % force(0.125, 0.25))
    print("starr d=0.25         %.10f" % work(lambda x: 0.25))
    print("Zyklus S (Sinus)     %.10f" % work(lambda x: 0.25 + 0.2 * np.sin(4 * np.pi * x)))
    print("Zyklus S, Gegentakt  %.10f" % work(lambda x: 0.25 - 0.2 * np.sin(4 * np.pi * x)))
    for s, l in ((0.10, 0.40), (0.05, 0.40), (0.05, 0.45)):
        print("Zyklus U %.2f/%.2f    Weg A %.10f  Weg B %.10f"
              % (s, l, work(lambda x: l if x < 0.25 else s), switched_formula(s, l)))
    print("Schwelle Zyklus S    %.10f" % barrier(lambda x: 0.25 + 0.2 * np.sin(4 * np.pi * x)))
    print("Schwelle Zyklus U    %.10f" % barrier(lambda x: 0.40 if x < 0.25 else 0.10))
    for x0 in (0.0, 0.25, 0.001, 0.01, 0.1):
        r = feedback(x0, 0.10, 0.40, 2.0, 2000.0)
        print("Start aus Ruhe X=%.3f " % x0, "kraftfrei, kein Start" if r is None
              else "Schwelle nach t=%.1f, v=%.4f" % r)
    scan = [feedback(x, 0.10, 0.40, 2.0, 500.0) for x in np.arange(1, 50) * 0.005]
    print("Raster X=0,005..0,245: %d von %d starten, laengste Zeit t=%.1f"
          % (sum(r is not None for r in scan), len(scan), max(r[0] for r in scan if r)))
    print("Langlauf d=0.04/0.44, X=0.2, rate=4:  t=%.0f, v=%.2f"
          % feedback(0.2, 0.04, 0.44, 4.0, 350.0, dt=0.0005, stop=False))
    print("Vergleich ideal, Zyklus S:            t=350, v=%.3f" % (0.0117989 * 350))
