# Knowledge Skills

These are compact reference facts, not worked solutions. Verify that the stated hypotheses match the problem before applying them.

## knowledge.numerical_analysis | Numerical analysis
For a differentiable function, the centered first-difference approximation is \(f'(x)\approx [f(x+h)-f(x-h)]/(2h)\); with sufficient smoothness its leading truncation error is second order in \(h\). This is an approximation to the derivative, not the exact derivative. A matrix condition number is norm-dependent and is commonly defined as \(\kappa(A)=\|A\|\,\|A^{-1}\|\) for an invertible matrix and a specified compatible norm.

## knowledge.measure_integral | Measure and integration
Lebesgue integrability requires measurability and finite integral of the absolute value. A continuous function on a compact interval is Lebesgue integrable. For the Riemann criterion, boundedness on a compact interval is also part of the hypotheses: a bounded function is Riemann integrable exactly when its discontinuity set has measure zero. Almost-everywhere equality preserves the Lebesgue integral when the functions are integrable.

## knowledge.abstract_algebra | Abstract algebra
Element order and group order are different quantities. A subgroup of a nonabelian group need not be abelian; the center, derived subgroup, and normal subgroups answer different questions. For a polynomial over a field, splitting-field degree and Galois status depend on the field, irreducibility, and separability. The notation \(D_n\) is convention-sensitive across texts, so determine whether the subscript denotes polygon sides or group order before using a group-size fact.

## knowledge.mathematical_analysis | Mathematical analysis
In \(\mathbb{R}^n\) with its usual topology, compactness is equivalent to being closed and bounded. In a complete metric space, every Cauchy sequence converges in that space; convergence alone does not characterize completeness unless the quantifiers range over all Cauchy sequences. Preserve the ambient space in compactness and completeness statements.

## knowledge.statistical_inference | Statistical inference
The normal distribution is parameterized by a mean and either a variance or an equivalent standard deviation; variance is the square of standard deviation. Variance, standard deviation, range, and interquartile range are different dispersion summaries. Heteroskedasticity means nonconstant conditional error variance; it invalidates the conventional homoskedastic variance formula, but does not alone imply coefficient bias when the conditional-mean exogeneity assumptions hold.

## knowledge.linear_regression | Linear regression
Ordinary least squares minimizes the residual sum of squares. Under exogeneity, heteroskedasticity need not bias the OLS coefficient estimator, but conventional standard errors and efficiency claims can fail. Variable-selection rules depend on the specified criterion; a single coefficient's nonsignificant t-test is not by itself a universal deletion rule. Nonlinear regression estimation methods are not interchangeable without model and objective assumptions.

## knowledge.operations_research | Operations research
Linear-programming duals depend on primal objective direction, constraint direction, and variable sign restrictions. Weak duality bounds feasible primal and dual objectives; equality of optimal values requires appropriate feasibility and boundedness conditions. Never infer a dual constraint or objective coefficient without first fixing the primal convention.

## knowledge.topology | Topology
Compactness is defined by open covers: every open cover has a finite subcover. In Euclidean \(\mathbb{R}^n\), the Heine-Borel theorem makes compactness equivalent to closedness and boundedness; this equivalence is specific to the usual Euclidean topology and does not hold in every topological space.

## knowledge.higher_algebra | Higher algebra
Matrix quantities such as rank, eigenvalues, and condition numbers depend on their stated definitions and conventions. A condition number is tied to a chosen norm and, for an invertible matrix, has the form \(\|A\|\,\|A^{-1}\|\); do not replace it with a different norm or an unrelated square-root expression.
