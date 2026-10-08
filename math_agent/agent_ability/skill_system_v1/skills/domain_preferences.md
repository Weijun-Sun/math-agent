# Domain Preferences

These snippets only describe what information tends to matter in a domain. They are optional and must yield to the problem statement and evidence.

## domain.discrete_mathematics | Discrete mathematics
Track what makes two objects distinct: labels, order, orientation, repetition, and boundary conventions. Prefer progress that controls a whole family of configurations; when local rules are used globally, check cycles, boundary transitions, and unmodeled arrangements.

## domain.numerical_analysis | Numerical analysis
Keep the mathematical target, discrete approximation, and reported numerical value distinct. Track precision, scaling, stability assumptions, and the meaning of the requested error; do not silently replace a requested local quantity with a global one.

## domain.measure_integral | Measure and integration
Check measurability, the integration notion, domain, boundedness, and whether the claim is pointwise or almost everywhere. Conditions sufficient for one integration notion should not be transferred to another without checking their hypotheses.

## domain.probability | Probability
Make the sample model and event explicit. Check independence, identical distribution, conditioning, and whether the requested quantity is a probability, expectation, or tail event; do not infer assumptions that are absent from the statement.

## domain.abstract_algebra | Abstract algebra
Keep the structure and operation fixed. Distinguish element order from group order, and inspect subgroup, normality, quotient, center, and field-extension claims under their actual definitions. State convention-sensitive notation when it affects the answer.

## domain.random_processes | Random processes
Track state, time, initial distribution, transition rule, and stopping-time meaning. Distinguish first hitting, visiting every state, and return time; a transition-level observation does not settle a long-run or path-level quantity by itself.

## domain.statistical_inference | Statistical inference
Separate the population model, observed data, parameter, estimator, and uncertainty statement. Distinguish variance from standard deviation and descriptive summaries from inferential conclusions; identify assumptions such as independence and variance structure.

## domain.linear_regression | Linear regression
Separate the conditional-mean model, design matrix, error assumptions, estimation target, and inferential procedure. A change in error variance can affect uncertainty and efficiency without by itself changing every property of the coefficient estimate.

## domain.partial_differential_equations | Partial differential equations
Record the domain, differential operator, coefficient assumptions, boundary or initial data, and the requested solution concept. Keep the continuous problem distinct from its discretization and check that any reported quantity respects the stated boundary conditions.

## domain.operations_research | Operations research
Separate decision variables, feasible constraints, objective, and optimization direction. For a transformed or dual model, verify sign and inequality conventions against the exact primal formulation; distinguish feasibility from optimality.

## domain.mathematical_analysis | Mathematical analysis
Check the ambient space, metric/topology, quantifiers, and hypotheses attached to compactness, convergence, continuity, and completeness. A familiar equivalence may depend on the underlying space and should not be transferred without its conditions.

## domain.topology | Topology
Keep the underlying space and its topology explicit. Distinguish open and closed sets, compactness, connectedness, and continuity by their definitions; do not import a Euclidean-space equivalence into a general topological space without its hypotheses.

## domain.higher_algebra | Higher algebra
Keep the vector space, field, linear map, matrix representation, and chosen norm explicit. Distinguish algebraic properties from numerical ones and check which basis or norm conventions the requested quantity depends on.
