# Problem-Type Preferences

## type.quick_objective | Quick objective question
Parse whether the item asks for one choice, multiple choices, truth value, or a short blank. Check the exact quantifier and conditions, compare plausible distractors against the definition, perform one low-cost consistency check, then answer without expanding into an unnecessary long derivation.

## type.exact_calculation | Exact or numerical calculation
Identify the requested quantity, units, exact-versus-approximate form, and rounding rule before calculating. Keep intermediate precision until the end and check the result with an independent bound, substitution, or equivalent expression when inexpensive.

## type.counting | Counting question
Define the counted object and when two outputs count as the same. Make order, labels, repetition, orientation, and boundary conditions explicit before counting; audit both omission and duplicate counting.

## type.structural_reasoning | Structural reasoning question
Track the target, current representation, supported facts, unresolved answer dependencies, bottleneck, and stopping condition. Prefer an action that removes a substantial part of the remaining uncertainty; if detail grows without changing the bottleneck, reconsider the representation or scope.
