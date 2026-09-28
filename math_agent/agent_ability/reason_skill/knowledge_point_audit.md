# Knowledge-Point Audit Skill

This is a reusable checking skill, not an answer bank. It contains no fixture
answers and must not be used to route a problem by a single keyword.

## Procedure

1. Identify the requested object and answer form: definition, implication,
   counterexample, method, parameter, classification, or numerical value.
2. Rewrite every option or claim with its quantifiers and hypotheses. Check
   domain, boundary, direction, and whether the statement is necessary,
   sufficient, or both.
3. Separate a method from the property it proves. A method that can work under
   extra assumptions is not automatically the standard answer when those
   assumptions are absent.
4. For multiple-choice questions, assess each option independently and record
   the weakest assumptions needed for it to be true. Do not select an option
   because it is related to the topic.
5. Use exact conventions from the question or the ordinary course convention.
   If two conventions change the answer, state the convention instead of
   inventing missing data.
6. Before finalizing, test universal words such as "all", "always", and
   "necessary" against a boundary case or counterexample.

## Common distinction checks

- Analysis: measurable, bounded, Riemann integrable, Lebesgue integrable,
  closed-and-bounded, compact, complete, and Cauchy are different claims.
- Algebra: order, center, commutator subgroup, splitting field, degree,
  normality, and separability must be checked separately.
- Numerical analysis: a discretization (finite difference, finite element,
  finite volume) is not the same thing as an iterative solver or an error
  estimate.
- Statistics: mean, variance, standard deviation, and dispersion are not
  interchangeable; distinguish population from sample and exogeneity from
  homoscedasticity.
- Time series: trend, seasonal, cyclical, and irregular components have
  different meanings; do not merge or duplicate labels without checking the
  course convention.
- Regression: estimation criterion, model form, and numerical optimization
  algorithm answer different questions; heteroscedasticity does not by itself
  imply biased OLS coefficients under exogeneity.

## Output discipline

Keep the reasoning general and tied to the supplied statement. Never retrieve,
infer, or reproduce a stored answer. A short exact calculation may be done
directly; use ComputeAgent only when a concrete finite computation is a
material unresolved obligation under the separate compute-routing policy.
