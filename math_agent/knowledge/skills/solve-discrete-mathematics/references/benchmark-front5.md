# Front-5 Benchmark Solution Sketches

Use this file only as a problem-specific reference sketch. The steps still
need to be submitted and verified by the normal Planner/Solver/Verifier loop.

## Coin Flipping Process

Target: prove termination and compute the average of ell(C).

Let m(C) be the number of heads and let S(C) be the sum of the positions of
the heads, using 1-indexed positions. The useful potential is
Phi(C) = 2S(C) - m(C)^2. If k = m(C) > 0 and the kth coin is H, then
S decreases by k and m decreases by 1. If the kth coin is T, then S increases
by k and m increases by 1. In both cases Phi decreases by exactly 1. Also
Phi is a nonnegative integer and Phi = 0 exactly at the all-tails state. Hence
ell(C) = Phi(C), so the process terminates.

For a uniformly random initial configuration, m is Binomial(n, 1/2) and
S has expectation 1/2 * sum_{i=1}^n i = n(n+1)/4. Thus
E[m^2] = Var(m) + E[m]^2 = n/4 + n^2/4 = n(n+1)/4, giving
E[ell(C)] = 2E[S] - E[m^2] = n(n+1)/4.

## Distinct Coordinate Triples

Target: determine N(n) for nonnegative triples (a_i,b_i,c_i) with
a_i + b_i + c_i = n and pairwise distinct a-coordinates, b-coordinates,
and c-coordinates across different triples.

If there are M triples, then each coordinate list contains M distinct
nonnegative integers. Therefore the total of all a_i, b_i, and c_i is at least
3(0+1+...+(M-1)) = 3M(M-1)/2. But this total is also Mn, so
M <= floor((2n+3)/3).

For sharpness, write n by residue class.

If n = 3q, use the 2q+1 triples
(i, 2q-2i, q+i) for 0 <= i <= q, and
(q+1+i, 2q-(2i+1), i) for 0 <= i <= q-1.

If n = 3q+1, use the 2q+1 triples
(i+1, 2q-2i, q+i) for 0 <= i <= q, and
(q+2+i, 2q-(2i+1), i) for 0 <= i <= q-1.

If n = 3q+2, use the special triple (0, 3q+2, 0), together with
(i+1, 2q-2i, q+1+i) for 0 <= i <= q, and
(q+2+i, 2q-(2i+1), i+1) for 0 <= i <= q-1.

In each case the three coordinate lists are visibly pairwise distinct and
every triple sums to n. Hence N(n) = floor((2n+3)/3).

## Permutations With a_1 <= 2a_2 <= ... <= n a_n

Target: count permutations of 1,2,...,n satisfying the weighted inequality
chain. The answer is the Fibonacci number F_{n+1}, with F_1=F_2=1.

One standard route is to construct a recurrence by looking at the location of
the value n. Valid permutations split into two disjoint families: those in
which the last position behaves as an independent singleton, and those in
which the final two positions form the forced adjacent block that accounts for
the extra case. This gives f_n = f_{n-1} + f_{n-2}, with f_1=1 and f_2=2.
Equivalently, valid permutations are in bijection with tilings of a length-n
board by monominoes and dominoes. Therefore f_n = F_{n+1}.

When writing the proof, explicitly prove both directions of the recurrence:
remove the final singleton/block from a valid permutation to get a smaller
valid permutation, and insert it back without violating the inequality chain.

## Social Network Refriending Graph

Target: prove that the graph can be transformed until every vertex has degree
at most 1.

Use the invariant-style condition:
(I) every connected component with at least three vertices is not complete and
has at least one vertex of odd degree.

The initial graph satisfies (I): a complete component containing a vertex of
degree 1009 or 1010 would have size 1010 or 1011, and the given counts of
vertices make a disjoint union of such complete components impossible. Also
the odd-degree vertices are exactly the 1010 vertices of degree 1009, so the
parity condition holds in each nontrivial component.

If a component with at least three vertices is not complete, choose A with two
nonadjacent neighbors B,C and apply the operation. This removes AB and AC and
adds BC, decreases the number of edges by 1, and preserves condition (I) in
the relevant component(s). Since the edge count is a nonnegative integer, the
process terminates. At termination, (I) forbids a complete component of size at
least 3, so every component has size 1 or 2, i.e. every vertex has degree at
most 1.

## Paintful Dyadic Interval Game

Target: decide whether A has a finite winning strategy with 4 units of ink.
The answer is no: B has a strategy to cover [0,1] before or when the pot is
emptied.

The useful viewpoint is dyadic intervals. B can respond in stages on a binary
tree of intervals, always choosing an available dyadic subinterval that
contributes to covering the target interval. The proof should show that for
any finite sequence of dyadic lengths chosen by A with total paint 4, B can
select matching dyadic intervals whose union covers [0,1]. Therefore A cannot
force [0,1] to remain partially unblackened when the pot is empty.

Avoid the false measure-only claim "total length 4 > 1, so B obviously wins";
overlaps matter. The proof needs an explicit covering strategy or a dyadic
tree/charging argument.
