"""Klein bottle IV, C-48 to C-51. ChatGPT, non-blind cross-check.
Prior exposure to Claude's results and method descriptions. No formal proof.
Run with Python 3, no dependencies. The source itself specifies all inputs.

At zero internal momentum the glide translation acts trivially. Count
symmetric index pairs and alternating triples in the nine transverse
directions. Removing the metric removes one even component. The physical
gravitino is the kernel of gamma contraction 9 x 16 -> 16. For either
lift sign, gamma_2 anticommutes with gamma_1 and gamma_1 anticommutes
with gamma_1 gamma_2. Thus each spin lift has trace zero, as does its
tensor product with the vector. The gamma image is the full spinor
(possibly determinant-twisted), also trace zero, so the kernel has trace
zero. Only the reflection here squares to +1 on spinors. The same
pairing on 32 supercharges leaves half for a periodic cover.

In 9D the even metric gives g_mu_nu, g_mu_z and two diagonal scalars.
The odd 3-form retains C_mu_nu_y and C_mu_y_z (y reflected). One 9D
gravitino and two spinors survive from the external and internal vector
components after the projection. Count physical SO(7) components below.
This counts bulk supergravity zero modes only, not extra light states
at enhancement loci. C-50 is a parity control, not a second vacuum.
"""
from itertools import combinations, combinations_with_replacement


def trace(k, parity):
    def sign(indices):
        return (-1) ** sum(i < k for i in indices)
    g = sum(map(sign, combinations_with_replacement(range(9), 2))) - 1
    c = parity * sum(map(sign, combinations(range(9), 3)))
    return g, c, 0  # analytic gamma-kernel argument above


for claim, k, parity in [(48, 1, -1), (49, 2, 1), (50, 1, 1)]:
    print("C-" + str(claim), trace(k, parity), "det", (-1)**k)
bosons = (7*8//2 - 1) + 2*7 + 2 + 7*6//2
fermions = (7*8 - 8) + 2*8
print("C-51", "Q", 32//2, "bosons", bosons, "fermions", fermions)
