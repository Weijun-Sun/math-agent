# General Knowledge Audit Skill

This skill contains no benchmark answers, problem identifiers, or mappings. It
documents the reusable checks that the Reasoner applies to short definition,
multiple-choice, judgment, and textbook-method questions.

## Decision Procedure

1. Identify what is being asked: a definition, necessary or sufficient
   condition, theorem hypothesis, estimation criterion, numerical algorithm,
   model class, property, or conventional textbook term.
2. Fix the mathematical object and all stated assumptions. Do not add an
   unstated distribution, smoothness condition, function form, or data type.
3. For every option, state the weakest assumptions under which it is true.
4. Reject an option if it needs an assumption absent from the statement.
5. Check absolute words such as "always", "every", and "must" by looking for a
   counterexample.
6. Distinguish mathematical truth from a course convention. For terse
   fill-in-the-blank questions, use the standard term at the same level of
   specificity as the prompt.
7. Only after each option is audited should the final set of choices be formed.

## High-Risk Distinctions

- Definition versus consequence; necessary versus sufficient condition.
- Unbiasedness and consistency versus efficiency and variance estimation.
- Estimation criterion versus the numerical algorithm used to optimize it.
- A model with a specified functional form versus a nonparametric or
  semiparametric relation whose form is unknown.
- Variance versus standard deviation and the notation used for a normal
  distribution's second parameter.
- Trend, seasonal, cyclical, and irregular/random time-series components;
  aliases must be interpreted in the course context.
- Closed, bounded, sequentially compact, and open-cover compact properties in
  the ambient space stated by the problem.
- A field containing one root versus the full splitting field; degree,
  normality, and separability must all be checked.
- A mathematical estimation method versus a finite-difference, finite-element,
  or finite-volume discretization method.

## Output Discipline

- Keep a short reason for every selected and rejected option.
- Do not invoke ComputeAgent for a pure concept distinction.
- If the statement is genuinely ambiguous, state the adopted standard
  convention in the reasoning instead of inventing a hidden premise.
