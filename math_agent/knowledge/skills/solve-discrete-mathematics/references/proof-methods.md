# Proof Methods

## 1. Recognition Signals

- proof, show, verify, derive, prove existence, if and only if
- contradiction, contrapositive, induction, invariant, extremal argument

## 2. Core Objects

- claims, assumptions, lemmas, conclusion
- quantifiers, implications, equivalences

## 3. Subtypes

- direct proof
- contradiction
- contrapositive
- cases
- induction
- construction + verification

## 4. Method Selection

- Use direct proof for local algebraic or structural facts.
- Use contradiction for global impossibility statements.
- Use contrapositive for implications with negative conditions.
- Use induction for recursive or size-parameterized statements.
- Use an invariant for iterative or algorithmic claims.

## 5. Standard Flow

1. Restate the claim precisely.
2. Name the assumptions.
3. Choose the proof style.
4. Prove each step with explicit dependencies.
5. Conclude with the original statement.

## 6. Common Errors

- skipping a theorem hypothesis
- proving a stronger statement than needed without checking it
- using examples as proof
- mixing the forward and reverse directions of an equivalence

## 7. Tool Mapping

- search small examples when a counterexample might exist
- use computation only to sanity-check a claim

## 8. Verification

- check the proof against a minimal example
- verify each quantified statement separately
- confirm the conclusion follows from the last line only

