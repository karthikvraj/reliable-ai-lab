import pytest
from reliable_ai_lab import inference_twin as m

def test_capacity_loss_and_out_of_domain_guard():
    r=m.run(m.sample())
    assert r['server_loss_scenario']['p95_latency_ms']>r['baseline']['p95_latency_ms']
    assert not r['server_loss_scenario']['steady_state_possible']
    assert r['server_loss_scenario']['surrogate_p95_ms'] is None
    assert r['metrics']['training_points']==120 and r['metrics']['holdout_points']==40

def test_identical_scenarios_when_no_loss():
    p=m.sample();p['lost_servers']=0;r=m.run(p)
    assert r['baseline']==r['server_loss_scenario']

def test_more_capacity_does_not_increase_sample_path_wait():
    a=m.simulate(100,30,3,500,9);b=m.simulate(100,30,8,500,9)
    assert b['p95_wait_ms']<=a['p95_wait_ms']

def test_single_server_default_is_valid():
    r=m.run({'arrival_rps':5,'service_ms':40,'servers':1,'requests':100})
    assert r['baseline']['servers']==1

@pytest.mark.parametrize('key,value',[('servers',0),('lost_servers',8),('service_ms',0),('arrival_rps',-1),('requests',5)])
def test_parameter_validation(key,value):
    p=m.sample();p[key]=value
    with pytest.raises(ValueError):m.run(p)


@pytest.fixture(scope="module")
def pack_results():
    return {row["name"]: row for row in m.run_capacity_loss_pack()}


def test_pack_steady_state_matches_expected_outcome(pack_results):
    for case in m.CAPACITY_LOSS_PACK:
        assert pack_results[case["name"]]["steady_state_possible"] is case["expected_steady_state_possible"]


def test_no_loss_case_matches_baseline(pack_results):
    row = pack_results["no_capacity_loss"]
    assert row["lost_servers"] == 0
    assert row["failure_latency_multiplier"] == pytest.approx(1.0)


def test_latency_rises_with_loss_while_steady(pack_results):
    stable = [pack_results[n]["failure_latency_multiplier"]
              for n in ("no_capacity_loss", "modest_loss_stable", "loss_near_stability_boundary")]
    assert stable == sorted(stable)
    assert pack_results["loss_near_stability_boundary"]["failure_latency_multiplier"] > 1.2


def test_loss_past_capacity_inflates_latency_far_more(pack_results):
    impossible = pack_results["loss_removes_steady_state"]
    assert impossible["steady_state_possible"] is False
    assert impossible["failure_latency_multiplier"] > 10 * pack_results["loss_near_stability_boundary"]["failure_latency_multiplier"]


def test_pack_results_are_labelled_simulation(pack_results):
    assert {row["label"] for row in pack_results.values()} == {"simulation_only"}


def test_pack_is_deterministic():
    first = m.run_capacity_loss_pack()
    second = m.run_capacity_loss_pack()
    assert first == second


def test_pack_cases_are_valid_inputs_and_cover_the_regimes():
    payloads = m.capacity_loss_pack()
    assert [p["name"] for p in payloads] == [c["name"] for c in m.CAPACITY_LOSS_PACK]
    for p in payloads:
        assert 0 <= p["lost_servers"] < p["servers"]
        assert m.run(p)["server_loss_scenario"]["servers"] == p["servers"] - p["lost_servers"]
    utilizations = {p["name"]: p["arrival_rps"] * p["service_ms"] / (1000 * (p["servers"] - p["lost_servers"])) for p in payloads}
    assert utilizations["no_capacity_loss"] < 0.6
    assert 0.5 < utilizations["modest_loss_stable"] < 0.75
    assert 0.75 <= utilizations["loss_near_stability_boundary"] < 1.0
    assert utilizations["loss_removes_steady_state"] >= 1.0
