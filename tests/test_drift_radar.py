import numpy as np
import numpy as np
import pytest
from reliable_ai_lab import drift_radar as m

def test_holm_known_values():
    assert m.holm_adjust([.01,.04,.03])==pytest.approx([.03,.06,.06])

def test_seeded_shift_detected():
    r=m.run(m.sample());assert r['metrics']['drifted_features']>=2
    assert 0<=r['metrics']['domain_classifier_holdout_auc']<=1

def test_identical_samples_no_shift():
    p=m.sample();p['current']=p['reference'];r=m.run(p)
    assert r['metrics']['drifted_features']==0
    assert all(f['holm_p_value']==1 for f in r['features'])

@pytest.mark.parametrize('p', [[],[-.1],[1.2],[float('nan')]])
def test_holm_invalid_values(p):
    with pytest.raises(ValueError):m.holm_adjust(p)

def test_psi_is_zero_on_identical_samples_and_large_after_a_shift():
    values=np.linspace(-2, 2, 80)
    assert m.population_stability_index(values, values)==0
    rng=np.random.default_rng(0)
    assert m.population_stability_index(rng.normal(size=500), rng.normal(loc=1.5, size=500))>0.25

def test_no_drift_copy_has_no_psi_flags():
    p=m.sample();p['current']=p['reference'];r=m.run(p)
    assert r['metrics']['psi_flagged_features']==0
    assert r['comparison']['agreement']['neither']==4
    assert all(f['psi']==0 and f['psi_flag'] is False for f in r['features'])

def test_known_shift_is_flagged_by_both_detectors():
    r=m.run(m.sample())
    assert r['metrics']['drifted_features']==r['comparison']['ks_wasserstein_flags']==2
    assert r['metrics']['psi_flagged_features']==2
    assert r['comparison']['agreement']=={'both':2,'only_ks_wasserstein':0,'only_psi':0,'neither':2}
    flagged=[f for f in r['features'] if f['drift_flag']]
    assert [f['feature'] for f in flagged]==['prompt_length_normalized','latency_normalized']
    assert all(f['psi_flag'] and f['psi']>=0.25 for f in flagged)

def test_psi_misses_a_move_inside_the_reference_range():
    reference=[[0.0]]*100+[[10.0]]*100
    current=[[2.0]]*100+[[8.0]]*100
    r=m.run({'seed':1,'feature_names':['span'],'reference':reference,'current':current})
    assert r['features'][0]['drift_flag'] is True
    assert r['features'][0]['psi']==0
    assert r['features'][0]['psi_flag'] is False
    assert r['comparison']['agreement']['only_ks_wasserstein']==1

def test_constant_reference_makes_a_tiny_change_look_extreme():
    reference=[[5.0, 0.0]]*80
    current=[[5.001, 0.0]]*80
    r=m.run({'seed':2,'feature_names':['stuck','flat'],'reference':reference,'current':current})
    stuck=r['features'][0]
    assert stuck['psi']>10 and stuck['psi_flag'] is True

def test_psi_options_are_explicit():
    p=m.sample();p['psi_threshold']=5;p['psi_bins']=4
    r=m.run(p)
    assert r['metrics']['psi_bins']==4
    assert r['metrics']['psi_flagged_features']==0
    p['psi_bins']=1
    with pytest.raises(ValueError):m.run(p)

def test_psi_is_zero_on_identical_samples_and_large_after_a_shift():
    values=np.linspace(-2, 2, 80)
    assert m.population_stability_index(values, values)==0
    rng=np.random.default_rng(0)
    assert m.population_stability_index(rng.normal(size=500), rng.normal(loc=1.5, size=500))>0.25

def test_no_drift_copy_has_no_psi_flags():
    p=m.sample();p['current']=p['reference'];r=m.run(p)
    assert r['metrics']['psi_flagged_features']==0
    assert r['comparison']['agreement']['neither']==4
    assert all(f['psi']==0 and f['psi_flag'] is False for f in r['features'])

def test_known_shift_is_flagged_by_both_detectors():
    r=m.run(m.sample())
    assert r['metrics']['drifted_features']==r['comparison']['ks_wasserstein_flags']==2
    assert r['metrics']['psi_flagged_features']==2
    assert r['comparison']['agreement']=={'both':2,'only_ks_wasserstein':0,'only_psi':0,'neither':2}
    flagged=[f for f in r['features'] if f['drift_flag']]
    assert [f['feature'] for f in flagged]==['prompt_length_normalized','latency_normalized']
    assert all(f['psi_flag'] and f['psi']>=0.25 for f in flagged)

def test_psi_misses_a_move_inside_the_reference_range():
    reference=[[0.0]]*100+[[10.0]]*100
    current=[[2.0]]*100+[[8.0]]*100
    r=m.run({'seed':1,'feature_names':['span'],'reference':reference,'current':current})
    assert r['features'][0]['drift_flag'] is True
    assert r['features'][0]['psi']==0
    assert r['features'][0]['psi_flag'] is False
    assert r['comparison']['agreement']['only_ks_wasserstein']==1

def test_constant_reference_makes_a_tiny_change_look_extreme():
    reference=[[5.0, 0.0]]*80
    current=[[5.001, 0.0]]*80
    r=m.run({'seed':2,'feature_names':['stuck','flat'],'reference':reference,'current':current})
    stuck=r['features'][0]
    assert stuck['psi']>10 and stuck['psi_flag'] is True

def test_psi_options_are_explicit():
    p=m.sample();p['psi_threshold']=5;p['psi_bins']=4
    r=m.run(p)
    assert r['metrics']['psi_bins']==4
    assert r['metrics']['psi_flagged_features']==0
    p['psi_bins']=1
    with pytest.raises(ValueError):m.run(p)
