# B. Coding standards

Apply the project’s conventions and the rules relevant to the change. Keep the real caller,
observable result and cost of maintaining the code in view.

## B.1 Validation and cleanup

Before adding a defensive check or a test for a failure case, identify a reachable trigger,
an interface contract it protects or a past failure it reproduces.

Validate input at trust boundaries and enforce invariants where code owns them. Reuse established
checks when their guarantees hold. Handle missing data, invalid input and broken internal
assumptions according to the caller’s expectations. Catch specific failures where recovery is
possible and preserve their cause. Release files, locks and other resources on success, failure
and cancellation.

## B.2 Concurrency and retries

Prefer independent worker state, immutable inputs and a clear owner for updates. Synchronize
shared initialization and writes. Avoid holding locks across slow I/O. Distinguish the timeout
of one operation from a batch deadline that includes queuing and successive waves of work.

Handle cancellation, late completion, partial writes and retries without publishing stale results
or duplicating effects. For example, recheck the active request before applying a late response
after cancellation. Test ordering and recovery as well as the successful path.

## B.3 Functions and interfaces

Give each decision one owner. Separate outcomes that callers handle differently, such as missing
data, an empty result and a skipped operation. Preserve meaningful zero and false values.
Choose defaults consistent with supported callers. Name significant constants and units.

Before changing an interface, trace imports, direct callers, registration, serialized data,
bindings and supported external consumers. Change jointly released callers together. For
independent releases, support the agreed version combinations. Give a compatibility adapter a
real caller and a retirement condition. Keep failures observable after switching implementations.

## B.4 Names and intent

Use names that describe meaning in the project’s vocabulary. Keep parameter names, units and
operator behavior consistent across equivalent implementations. Explain a surprising constraint,
tradeoff or ordering requirement once, close to the code that depends on it.

## B.5 Reuse and dead code

Search for an existing implementation before adding another. Share a rule when inputs, semantics,
ownership and failure handling match. Keep independent reference algorithms and distinct boundary
checks when they catch different mistakes.

For cleanup use project checks and, when applicable, the static scans in `$code-review`. Trace
warnings and removed callers across both revisions. Check plugins, public exports, imports with
side effects, build targets, configuration, bindings and tests. Connect required functionality
that was never wired up. Remove verified obsolete code and associated parameters, fixtures or
dependencies in scope. Verify affected entry points.

## B.6 Readability and design

Prefer a direct call when there is one implementation and no reason for another layer. Introduce
an interface or shared helper when it simplifies actual callers or isolates a meaningful decision.
Group parameters that form a coherent value. Split functions at meaningful boundaries. Use early
returns or merge branches when evaluation order, side effects and errors stay correct.

Keep temporary diagnostics separate from shipped behavior. Reuse the existing build, fixtures
and logs. Add extension points, persistent state or orchestration only for a demonstrated need.
Preserve readable names, formatting and useful tests when reducing code size.

## B.7 Performance

Measure the user’s operation early with representative data. Include startup, preparation,
computation, conversions, storage and result processing. Separate one-time costs, repeated work
and waiting. Compare the whole path as well as the suspected hot spot. If one run threatens the
budget, check timings or profile a small reproducer before starting more expensive runs.

Prioritize by user impact, frequency and total remaining cost.

| Path | Decision |
| --- | --- |
| Production | Address severe latency, memory growth, algorithmic scaling and repeated work on the real path first. |
| Daily development and tests | Measure rebuilds, fixture setup and repeated I/O. Reuse compatible artifacts and isolate mutable state. |
| Reference algorithm | Preserve independent expectations. Optimize only if its cost blocks needed checks or repeated use justifies the work. |
| One-off validation | Prefer a direct comparison. Spend more only when it materially improves a required result or reduces an actual bottleneck. |

Look first for costs that grow too quickly with input size, architectural bottlenecks and frequent
repeated work. For example, a faster lookup may lose time if every request rebuilds the index.
Include construction, copies, invalidation and memory in the comparison.

For an optional optimization, estimate the savings over all likely uses. Weigh those savings
against implementation, measurement and maintenance costs. Set an experiment budget up front.
Stop when the gain is within noise, the experiment budget is spent or the result cannot change
the decision. Prefer the simpler compliant version. If a hard target is still unmet, change
approach or report the gap with evidence and a lower-cost option.

Confirm gains on equivalent inputs, outputs, work and resource limits. Keep cold and warm runs
distinct. Use the required environment, isolation and sample count for formal measurements.
Report variability when it affects the conclusion.

## B.8 Diagnostics

Include enough context to locate the failing operation and input safely. Handle or propagate
failures consistently. Avoid duplicate logging across layers. Bound external waits where needed
and report timeouts distinctly. Use concise summaries in normal runs and keep detailed diagnostics
available on demand.

## B.9 Security and dependencies

Preserve authorization, isolation and validation requirements. Use parameterized queries, enforce
allowed filesystem locations and use safe parsers for untrusted input. Keep credentials out of
code, logs and reports. Reuse supported dependencies. Check packaging, version support and the
unavailable case before adding an optional dependency.
