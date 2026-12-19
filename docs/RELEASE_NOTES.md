# Reliable AI Lab v0.3.0

Use your own grounding examples, export an EvalForge report, and compare how an inference queue responds to losing capacity. The bundled benchmark still runs with the same command and fixtures.

## Try a grounding pack

```bash
python -m reliable_ai_lab benchmark --pack examples/benchmark_packs/grounding-mixed.json
```

Expect five of six checks to pass. The example deliberately gives `demo-fail-1` the wrong expectation so you can see how a failed check appears. Reports identify external packs by a SHA-256 digest and keep their results separate from the bundled benchmark. Thanks to [@Binali223](https://github.com/Binali223) for [#44](https://github.com/karthikvraj/reliable-ai-lab/pull/44).

## New in the project downloads

- **ChangeGuard** adds `standard` and `strict` policy profiles. The report includes the selected profile and the thresholds after overrides. [#39](https://github.com/karthikvraj/reliable-ai-lab/pull/39)
- **Inference Twin** compares four synthetic server-loss scenarios on the same workload. It identifies the point where the queue can no longer reach steady state. [#40](https://github.com/karthikvraj/reliable-ai-lab/pull/40)
- **EvalForge** exports a saved result to a single HTML file with metrics, comparison intervals, group results, calibration, risk and limitations. The standalone ZIP includes the renderer and its tests. [#41](https://github.com/karthikvraj/reliable-ai-lab/pull/41)

Thanks to [@cythecode](https://github.com/cythecode) for these three contributions.

## Other changes since v0.2.1

- Budget RAG reports source precision. GPU Guard offers a median absolute deviation detector. [#32](https://github.com/karthikvraj/reliable-ai-lab/pull/32) and [#33](https://github.com/karthikvraj/reliable-ai-lab/pull/33)
- Drift Radar adds a population stability index. Evidence Gate checks whether quantities are attributed to the correct entities. Repair Agent handles malformed local responses. The LangChain example evaluates saved predictions. [#38](https://github.com/karthikvraj/reliable-ai-lab/pull/38)
- Package metadata checks and a wheel installation check prepare the optional manual PyPI workflow. Thanks to [@Binali223](https://github.com/Binali223) for [#45](https://github.com/karthikvraj/reliable-ai-lab/pull/45).

## Downloads and validation

The GitHub release includes the full lab ZIP, thirteen project ZIPs, a Python wheel, a recorded HTML gallery, a manifest and SHA-256 checksums. The release workflow runs on Python 3.10 and 3.12 and tests the extracted project archives. The examples use synthetic or hand-authored data. Their outcomes do not establish production performance.
