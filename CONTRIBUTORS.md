# Contributors

Reliable AI Lab recognizes external contributors for merged, verifiable work.

## Community contributors

### [@PandaHUN777](https://github.com/PandaHUN777)

Merged contributions:

- [#14 — Prompt Boundary: cover response marker leaks](https://github.com/karthikvraj/reliable-ai-lab/pull/14)
  - Added a synthetic saved trace where a protected marker appears in the final response.
  - Added regression coverage for literal marker leakage in response text.
  - Updated documentation to explain the scope and limitations of the signal.

- [#15 — Rollout Lab: add a noisy staged-rollout guardrail example](https://github.com/karthikvraj/reliable-ai-lab/pull/15)
  - Added a synthetic single-outlier latency scenario.
  - Added regression coverage for the existing p95 rollout guardrail behavior.
  - Updated documentation to explain why the sample remains a promotion candidate under the stated fixture policy.

- [#26 — Add a downstream GitHub Actions example](https://github.com/karthikvraj/reliable-ai-lab/pull/26)
  - Added a copyable, read-only downstream CI example pinned to a released version.
  - Demonstrated deterministic Evidence Gate execution and JSON artifact upload.
  - Kept any downstream failure policy explicit and opt-in.

- [#27 — Evidence Gate: compare equivalent time quantities](https://github.com/karthikvraj/reliable-ai-lab/pull/27)
  - Added normalization for full singular/plural spellings of seconds, minutes and hours.
  - Preserved the original claim and evidence while reducing false review flags for equivalent time quantities.
  - Added regression coverage for equivalent conversions, changed quantities and unsupported units.

These contributions were reviewed, validated through the repository test/build/package workflow, and merged into `main`.

### [@cythecode](https://github.com/cythecode)

- [#39](https://github.com/karthikvraj/reliable-ai-lab/pull/39) added named ChangeGuard policies and tests for explicit overrides.
- [#40](https://github.com/karthikvraj/reliable-ai-lab/pull/40) added four server-loss examples and simulation checks to Inference Twin.
- [#41](https://github.com/karthikvraj/reliable-ai-lab/pull/41) added a standalone HTML report for EvalForge results.

### [@Binali223](https://github.com/Binali223)

- [#44](https://github.com/karthikvraj/reliable-ai-lab/pull/44) added external grounding benchmark packs and a worked example.
- [#45](https://github.com/karthikvraj/reliable-ai-lab/pull/45) added metadata checks and a wheel smoke test to the manual PyPI workflow.

### Earlier contributions included in v0.3.0

- [@tylrcc](https://github.com/tylrcc) added source precision to Budget RAG in [#32](https://github.com/karthikvraj/reliable-ai-lab/pull/32).
- [@Mayor-Isaac](https://github.com/Mayor-Isaac) added an optional median absolute deviation detector to GPU Guard in [#33](https://github.com/karthikvraj/reliable-ai-lab/pull/33).

## How credits are maintained

Contributors are credited for merged pull requests or other clearly attributable work. Descriptions here are factual summaries of accepted contributions and do not imply employment, endorsement, or production validation.

If you contribute a merged change and your credit is missing or inaccurate, open an issue or pull request to correct it.
