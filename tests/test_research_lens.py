import pytest
import hashlib
from reliable_ai_lab import research_lens as m

def test_every_quote_has_provenance():
    p=m.sample();r=m.run(p);sources={d['id']:d['text'] for d in p['documents']}
    assert r['excerpts']
    for e in r['excerpts']:
        assert e['quote'] in sources[e['source_id']]
        assert e['source_sha256']==hashlib.sha256(sources[e['source_id']].encode()).hexdigest()

def test_unknown_subject_abstains():
    p=m.sample();p['query']='saffron giraffe';r=m.run(p)
    assert r['decision']=='abstain' and r['extractive_note']==''

def test_duplicate_excerpts_not_repeated():
    p=m.sample();p['documents'].append({'id':'copy','text':p['documents'][3]['text']});r=m.run(p)
    assert len({x['quote'] for x in r['excerpts']})==len(r['excerpts'])

def test_source_change_changes_hash():
    p=m.sample();a=m.run(p);p['documents'][0]['text']+=' Updated.';b=m.run(p)
    assert a['source_manifest'][0]['sha256']!=b['source_manifest'][0]['sha256']


def test_text_only_inputs_have_empty_metadata():
    r=m.run(m.sample())
    assert r['excerpts'] and all(e['source_metadata']=={} for e in r['excerpts'])
    assert all(s['metadata']=={} for s in r['source_manifest'])

def test_metadata_is_carried_to_excerpts_without_changing_the_note():
    p=m.sample();plain=m.run(p)
    for d in p['documents']:
        d['metadata']={'title':'Doc '+d['id'],'section':'s1'}
    labelled=m.run(p)
    assert labelled['extractive_note']==plain['extractive_note']
    for e in labelled['excerpts']:
        assert e['source_metadata']=={'section':'s1','title':'Doc '+e['source_id']}

def test_metadata_does_not_change_text_hashes():
    p=m.sample();plain=m.run(p)
    p['documents'][0]['metadata']={'title':'Renamed','page':'9'}
    labelled=m.run(p)
    assert labelled['source_manifest'][0]['sha256']==plain['source_manifest'][0]['sha256']
    assert [e['source_sha256'] for e in labelled['excerpts']]==[e['source_sha256'] for e in plain['excerpts']]

@pytest.mark.parametrize('metadata',[
    'not an object',
    {'author':'someone'},
    {'title':''},
    {'title':5},
    {'title':'x'*201},
])
def test_invalid_metadata_rejected(metadata):
    p=m.sample();p['documents'][0]['metadata']=metadata
    with pytest.raises(ValueError):m.run(p)

def test_metadata_output_is_deterministic_and_disclosed():
    p=m.sample();p['documents'][1]['metadata']={'location':'p. 4','title':'Field notes'}
    first=m.run(p);second=m.run(p)
    assert first==second
    assert any('caller supplied' in item and 'not independently verified' in item for item in first['limitations'])
