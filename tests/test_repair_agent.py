import copy
import pytest
from reliable_ai_lab import repair_agent as m

def test_bounded_repair_is_nonexecuting():
    r=m.run(m.sample());assert r['decision']=='awaiting_human_review'
    assert r['metrics']['attempts']==2 and r['metrics']['actions_executed']==0
    assert r['plan']['human_approval_required'] is True
    assert set(r['plan']['actions']) <= m.ALLOWED_ACTIONS

def test_audit_detects_edit():
    r=m.run(m.sample());assert m.verify_audit(r['audit'])
    changed=copy.deepcopy(r['audit']);changed[0]['errors']=[]
    assert not m.verify_audit(changed)

def test_no_domain_reasoning_is_invented():
    p=m.sample();p['plan'].pop('hypothesis');r=m.run(p)
    assert r['decision']=='stopped' and 'hypothesis' not in r['plan']

def test_repeated_plan_stops():
    r=m.run(m.sample(),planner=lambda p,e,s:p)
    assert r['decision']=='stopped' and r['metrics']['attempts']==2

def test_attempt_limit():
    p=m.sample();p['max_attempts']=1;r=m.run(p)
    assert r['decision']=='stopped' and r['metrics']['attempts']==1

def test_unsafe_llm_result_does_not_execute():
    r=m.run(m.sample(),planner=lambda *args:{'actions':['delete_everything']})
    assert r['decision']=='stopped' and r['metrics']['actions_executed']==0

@pytest.mark.parametrize('n',[0,6,-1])
def test_attempt_validation(n):
    p=m.sample();p['max_attempts']=n
    with pytest.raises(ValueError):m.run(p)

def test_local_adapter_rejects_redirects():
    import urllib.error
    with pytest.raises(urllib.error.URLError):
        m.NoRedirect().redirect_request(None,None,302,'redirect',{},'https://external.invalid')

def test_default_does_not_call_network(monkeypatch):
    import urllib.request
    def forbidden(*args,**kwargs):raise AssertionError('Network call in offline demo')
    monkeypatch.setattr(urllib.request.OpenerDirector,'open',forbidden)
    result=m.run(m.sample())
    assert result['metrics']['actions_executed']==0
    assert result['adapter']=={'selected':'deterministic','endpoint':None,'fallbacks':0}

class _Body:
    def __init__(self, payload):
        self.payload=payload
    def read(self, n):
        return self.payload[:n]
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False

def test_non_loopback_model_url_is_rejected(monkeypatch):
    import urllib.request
    def forbidden(*args, **kwargs):
        raise AssertionError('rejected URL must not open a connection')
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', forbidden)
    for url in ('https://models.example:11434', 'http://10.1.1.5:11434', 'http://127.0.0.1:11434/other', 'http://127.0.0.1'):
        with pytest.raises(ValueError):
            m.ollama_planner('demo', base_url=url)

def test_local_model_plan_is_checked_and_not_executed(monkeypatch):
    import json
    import urllib.request
    plan={'hypothesis':'GPU memory pressure can increase batch latency.','source_ids':['gpu'],
          'actions':['inspect_metrics','request_human_review'],'human_approval_required':True}
    def open(self, req, timeout=None):
        assert req.full_url=='http://127.0.0.1:11434/api/generate'
        return _Body(json.dumps({'response':json.dumps(plan)}).encode())
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', open)
    result=m.run(m.sample(), planner=m.ollama_planner('demo-model'))
    assert result['decision']=='awaiting_human_review'
    assert result['metrics']['actions_executed']==0
    assert result['adapter']=={'selected':'ollama','endpoint':'127.0.0.1:11434','fallbacks':0}
    assert set(result['plan']['actions'])<=m.ALLOWED_ACTIONS

def test_unavailable_local_model_uses_deterministic_repair(monkeypatch):
    import urllib.error
    import urllib.request
    def open(self, req, timeout=None):
        raise urllib.error.URLError('down')
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', open)
    offline=m.run(m.sample())
    local=m.run(m.sample(), planner=m.ollama_planner('demo-model'))
    assert local['plan']==offline['plan'] and local['decision']==offline['decision']
    assert local['metrics']['actions_executed']==0
    assert local['adapter']['fallbacks']==1
    assert local['adapter']['endpoint']=='127.0.0.1:11434'

def test_invalid_model_json_falls_back_without_execution(monkeypatch):
    import urllib.request
    def open(self, req, timeout=None):
        return _Body(b'not-json')
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', open)
    result=m.run(m.sample(), planner=m.ollama_planner('demo', base_url='http://localhost:11434'))
    assert result['metrics']['actions_executed']==0
    assert result['adapter']['fallbacks']==1
    assert result['adapter']['endpoint']=='localhost:11434'

def test_model_cannot_authorize_an_unknown_action(monkeypatch):
    import json
    import urllib.request
    def open(self, req, timeout=None):
        return _Body(json.dumps({'response':json.dumps({'actions':['delete_everything']})}).encode())
    monkeypatch.setattr(urllib.request.OpenerDirector, 'open', open)
    result=m.run(m.sample(), planner=m.ollama_planner('demo-model'))
    assert result['decision']=='stopped' and result['metrics']['actions_executed']==0


@pytest.mark.parametrize("response", [b"[]", b'{"response": null}', b'{"response": "NaN"}', b"\xff"])
def test_malformed_ollama_response_uses_offline_fallback(monkeypatch, response):
    def open_model(self, request, timeout=None):
        assert request.full_url == "http://127.0.0.1:12345/api/generate"
        return _Body(response)

    monkeypatch.setattr(m.urllib.request.OpenerDirector, "open", open_model)
    planner = m.ollama_planner("demo", base_url="http://localhost:12345")
    result = m.run(m.sample(), planner=planner)
    assert result["adapter"]["fallbacks"] == 1
    assert result["plan"] == m.run(m.sample())["plan"]
    assert result["metrics"]["actions_executed"] == 0
