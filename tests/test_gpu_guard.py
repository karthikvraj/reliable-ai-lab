import numpy as np
import pytest
from reliable_ai_lab import gpu_guard as m

def test_reference_split_and_synthetic_labels():
    r=m.run(m.sample());a=r['metrics']
    assert a['training_rows']+a['calibration_rows']==500
    assert 0<=a['precision']<=1 and 0<=a['recall']<=1
    assert len(r['all_flags'])==100
    assert all(0<x['rank_p_value']<=1 for x in r['ranked_rows'])

def test_unattainable_significance_flags_nothing():
    p=m.sample();p['alpha']=0.001;r=m.run(p)
    assert r['metrics']['flagged_rows']==0

def test_labels_are_not_used_for_detection():
    p=m.sample();r=m.run(p);p['labels']=[0]*100;s=m.run(p)
    assert r['all_flags']==s['all_flags']

def test_bad_labels():
    p=m.sample();p['labels']=[1]
    with pytest.raises(ValueError):m.run(p)

def test_nonfinite_is_rejected():
    p=m.sample();p['current'][0][0]=float('nan')
    with pytest.raises(ValueError):m.run(p)

def test_unknown_detector_is_rejected():
    p=m.sample();p['detector']='zscore'
    with pytest.raises(ValueError):m.run(p)

def test_mad_flags_univariate_spike_and_ignores_labels():
    rng=np.random.default_rng(1)
    reference=rng.normal(size=(160, 2))
    healthy=rng.normal(size=(12, 2))
    current=np.vstack([healthy, [[0.0, 40.0]]])
    payload={'seed':1,'alpha':0.05,'detector':'mad','feature_names':['a','b'],
             'reference':reference.tolist(),'current':current.tolist(),'labels':[0]*12+[1]}
    flagged=m.run(payload)
    unlabeled=m.run({k:v for k,v in payload.items() if k!='labels'})
    assert flagged['all_flags']==unlabeled['all_flags']
    assert flagged['all_flags'][-1] is True
    assert sum(flagged['all_flags'][:-1])<=1
    assert flagged['metrics']['training_rows']+flagged['metrics']['calibration_rows']==160
    assert flagged['metrics']['recall']==1

def test_mad_constant_column_dominates_scale():
    rng=np.random.default_rng(0)
    varying=rng.normal(size=80)
    reference=np.column_stack([np.full(80, 5.0), varying])
    current=[[5.001, 0.0],[5.0, float(np.mean(varying))]]
    r=m.run({'seed':2,'alpha':0.05,'detector':'mad','feature_names':['stuck','varying'],
             'reference':reference.tolist(),'current':current})
    assert r['all_flags']==[True, False]
    assert r['ranked_rows'][0]['largest_deviations'][0]['feature']=='stuck'

def test_mad_misses_mild_joint_shift_inside_each_margin():
    rng=np.random.default_rng(3)
    reference=rng.normal(size=(200, 6))
    healthy=rng.normal(size=(8, 6))
    shifted=np.full((4, 6), 0.8)
    current=np.vstack([healthy, shifted])
    r=m.run({'seed':3,'alpha':0.05,'detector':'mad','feature_names':[f'f{i}' for i in range(6)],
             'reference':reference.tolist(),'current':current.tolist(),'labels':[0]*8+[1]*4})
    assert r['all_flags'][-4:]==[False, False, False, False]
    assert r['metrics']['recall']==0

def test_same_split_comparison_on_synthetic_sample():
    r=m.run(m.sample())
    forest, mad=r['comparison']['isolation_forest'], r['comparison']['mad']
    agreement=r['comparison']['agreement']
    assert r['detector']=='isolation_forest'
    assert r['metrics']['flagged_rows']==forest['flagged_rows']
    assert sum(agreement.values())==r['metrics']['current_rows']
    assert forest['flagged_rows']!=mad['flagged_rows']
    mad_run=m.run({**m.sample(),'detector':'mad'})
    assert mad_run['metrics']['flagged_rows']==mad['flagged_rows']
    assert mad_run['metrics']['training_rows']==r['metrics']['training_rows']
    assert mad_run['metrics']['calibration_rows']==r['metrics']['calibration_rows']
