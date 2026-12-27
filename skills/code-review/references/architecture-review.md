# Review the design of a change

Use the pinned comparison. Read the [exploration guide](architecture-exploration.md) for unfamiliar
or cross-cutting flows. Keep the baseline in `arch` and the assessment of this change in `design`.

1. Compare observable behavior before and after the patch. Identify who makes the decision and
   who uses it, including unchanged callers. For mixed work, identify preserved behavior, approved
   fixes, additions and removals separately. Match each expected difference to its requirement.
   For a small edit this may take one sentence.
2. Apply the [six dimensions](architecture-rubric.md) separately to the change as a whole. Go deeper
   where a public interface, state owner, dependency, serialization format, default, migration,
   concurrency rule or resource lifetime changes. For a local change briefly explain unaffected
   dimensions. For abstraction, find every implementation of the same decision and compare its
   inputs, guarantees and change reasons. For data models, compare duplicate representations,
   ownership, conversion and memory use. At boundaries, check validation, wrappers, registries,
   language bindings and test-only uses. For evolution, verify migration dates, old callers and
   removal conditions. For complexity, compare reuse with local code, dependency costs and
   measured line changes. For consistency, check similar entry points and shared fixtures against
   the same assertions. Keep independent reference algorithms and necessary boundary checks.
   Use the current session. A SubAgent may help when necessary.
3. Follow a realistic case and an exception through the affected boundaries. Challenge candidates
   against the base, guards, tests, old data and the benefits of the chosen design. For a claimed
   improvement, compare with the simplest alternative that satisfies the same constraints.
   Trace the real configuration or request to its effect. For a cutover, check that the old
   decision was removed or delegated. Identify remaining callers and removal conditions.
   Compare preserved cases against a valid baseline, fixes against a reproducer and the intended
   result, and additions against an independent expectation. Check interactions. A new test-only
   entry point cannot demonstrate that the shipped path works. Before merging tests, map each old
   assertion to its replacement, including negative, boundary and regression cases. Before removing
   a suspected dead path, check the build, exported API, historical inputs and dynamic dispatch.
   Distinguish missing integration from obsolete code. Cite the checks that justify keeping or
   removing it and the callers that now reuse the implementation.
4. Keep a finding only for a newly introduced, worsened or newly reachable issue. Identify the
   changed decision, evidence on both sides of the boundary, concrete impact and smallest remedy.
   For a worsened issue, describe the incremental cost. Report unrelated debt separately only on
   request. Consolidate by root cause and use the existing severities and primary impact categories.

For example, a new workflow runner may pass unit tests while the application still sends jobs to
the old dispatcher. Trace a real launch, progress event and cancellation. If a new fallback can run
the job twice, cite the changed branch and triggering input. If only the new runner exists and the
promised switch is missing, report the delivery gap against the plan. If this stage only compares
decisions, the original path should still act. Check that both versions decide independently on the
same input, a deliberately different decision is detected, and only one path performs side effects.
Verify the switch when it is due.

Adding a model switch in three adapters warrants checking which module owns dispatch.
If an existing registry handles all three and a supported entry point now skips registration,
trace the failing input to the new branch. If each adapter handles a different wire format and the
invariants still hold, describe the tradeoff in the assessment and close the candidate.

## Record the result

Once the unit evidence is current, record one JSON object for each repository with changes, including
metadata-only changes. Use a brief, concrete statement for each dimension, with reasons for any
unaffected areas. Record missing evidence and its effect in the relevant field and the report's
`limitations`. The example illustrates the format. Replace all values with findings from this comparison.

```sh
python3 -B "$review" record "$run" design <<'JSON'
{
  "evidence": "src/items.py:42 list_items, api.py:18 fetch_page, tests/test_items.py:30",
  "abstraction": "list_items still owns limit handling across both entry points.",
  "data_model": "The contract distinguishes an explicit zero from an absent limit.",
  "boundaries": "fetch_page forwards zero. list_items appends a row before checking the limit.",
  "evolution": "Old clients omit the limit and still receive the configured default.",
  "complexity": "A guard before the first append would handle zero with one check.",
  "consistency": "The adjacent search endpoint already treats zero as an empty page."
}
JSON
```

For a read-only, pasted-patch or API-only review, keep equivalent evidence in memory. In the final
review lead with verified findings, summarize relevant checks and gaps, and omit routine internal
notes. When a diagram helps or the user requests one, follow the [image guidance](architecture-exploration.md#架构图)
and keep the image outside the reviewed checkout and the JSON report.
