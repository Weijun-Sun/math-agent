# Number Theory

## 1. Recognition Signals

- divisibility, gcd, lcm, primes
- congruence, modular arithmetic, inverse
- linear congruence, CRT, Euler, Fermat

## 2. Core Objects

- integers, residues, divisors, prime factorization

## 3. Subtypes

- divisibility proofs
- modular computation
- linear congruences
- CRT systems

## 4. Method Selection

- Use the Euclidean algorithm for gcd.
- Use extended Euclid for modular inverses.
- Use congruence reduction before expanding expressions.
- Use CRT only after checking coprimality conditions.

## 5. Standard Flow

1. Reduce the integer statement to gcd/divisibility or congruence form.
2. Normalize mod classes.
3. Compute with Euclid or modular rules.
4. Reconstruct the final integer claim.
5. Verify by substitution.

## 6. Common Errors

- confusing equality with congruence
- using a modular inverse that does not exist
- forgetting to reduce after each step

## 7. Tool Mapping

- gcd and inverse computation
- small residue checks for sanity

## 8. Verification

- plug the result back into the original congruence
- check edge cases such as zero and negative integers

