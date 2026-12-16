# Inference Twin

Simulate queue behavior after server loss.

Karthik Coimbatore Varadaraj · v0.1.1

[Lab README](../../README.md) · [Download ZIP](../../../../releases/download/reliable-ai-lab-v0.1.1/inference-twin-v0.1.1.zip)

## What it does

Capacity loss can push a service from manageable waiting time into an unstable queue.

Simulate Poisson arrivals and exponential service on identical servers. Train a random-forest latency surrogate on independent simulated operating points and report held-out MAE against a constant predictor.

## Run

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m reliable_ai_lab demo inference-twin
python -m reliable_ai_lab sample inference-twin --output input.json
python -m reliable_ai_lab run inference-twin --input input.json --output result.json
python -m reliable_ai_lab serve
```

On Windows, activate with `.venv\Scripts\activate`. The browser app runs at `http://127.0.0.1:8765`. Default examples need no API key or GPU; install the Python dependencies first.

## Inputs

- arrival_rps: positive arrival rate
- service_ms: mean service time in milliseconds
- servers and lost_servers: integer capacity
- requests and seed: finite simulation controls

The `sample` command writes a valid input. See `run()` in the implementation for parameter limits. Matrices use rows for observations and columns in `feature_names` order.

## Try a change

Change lost_servers from 3 to 0. Read offered_utilization and steady_state_possible before interpreting p95 latency.

To compare all four capacity-loss regimes at once, run the [capacity-loss pack](#capacity-loss-scenario-pack) instead of editing one input by hand.

## Capacity-loss scenario pack

`capacity_loss_pack()` returns four synthetic cases on one fixed workload: 8 servers, 100 requests/s, 40 ms mean service time, seed 7. `run_capacity_loss_pack()` runs each case through the same `run()` function and returns a summary per case, labelled `simulation_only`.

| Case | Servers lost | Offered utilization | Expected steady state | Latency multiplier (loss p95 / baseline p95) |
|---|---:|---:|---|---:|
| `no_capacity_loss` | 0 | 0.500 | yes | 1.00 |
| `modest_loss_stable` | 1 | 0.571 | yes | 1.00 |
| `loss_near_stability_boundary` | 3 | 0.800 | yes | 1.37 |
| `loss_removes_steady_state` | 5 | 1.333 | no | 37.6 |

The multipliers come from the seed-7 run in this checkout. Treat them as illustrative of the shape of the curve, not as predictions.

```python
from reliable_ai_lab import inference_twin as twin

for row in twin.run_capacity_loss_pack():
    print(row["name"], row["steady_state_possible"], round(row["failure_latency_multiplier"], 2))
```

The tests in `tests/test_inference_twin.py` check that steady-state flags match each case's expectation, that latency rises with loss while the queue is stable, that the past-capacity case is far worse, and that repeated runs are identical. The model itself is unchanged.

## Assumptions behind the pack

- Arrivals are Poisson, so inter-arrival times are exponential.
- Service times are exponential with the stated mean.
- All servers are identical and independent, and share one FIFO queue.
- There is no batching, prefill/decode separation, networking, memory limit, autoscaling, or admission control.
- Cases are synthetic. Nothing here was measured on a deployed inference system.

## Example results

Seed 7, using synthetic or hand-authored data. These results illustrate the code; they are not production benchmarks. Small numeric differences can occur across dependency versions.

| Metric | Result |
|---|---:|
| synthetic_holdout_mae_ms | 23.0823 |
| constant_baseline_mae_ms | 93.4542 |
| holdout_points | 40 |
| training_points | 120 |
| failure_latency_multiplier | 17.3055 |

## Code and tests

[Implementation](../../reliable_ai_lab/inference_twin.py) · [Tests](../../tests/test_inference_twin.py)

## Limitations

- Not a calibrated digital twin of hardware or an inference engine.
- At utilization >=1 there is no steady state; finite-window latency is illustrative only.
- The random forest learns from this simulator, not real hardware. Surrogate estimates are withheld outside its sampled parameter bounds.

## Next work

Calibrate to measured inference traces, batching and prefill/decode behavior; add repeated simulation intervals and out-of-distribution checks.

## Data and license

The examples contain no employer or customer data. The lab code is MIT-licensed; see [LICENSE](../../LICENSE) and [license scope](../../LICENSE_SCOPE.md). Check third-party data and model licenses before using them.
