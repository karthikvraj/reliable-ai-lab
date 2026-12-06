import pytest
from reliable_ai_lab import evidence_gate as m
from reliable_ai_lab.common import demo_sources

def test_expected_flags():
    r = m.run(m.sample())
    assert [x['status'] for x in r['claims']] == ['lexically_supported','numeric_review','invalid_citation','negation_review','insufficient_evidence']
    assert r['metrics']['needs_review'] == 4

@pytest.mark.parametrize('ids,status', [([], 'uncited'), (['unknown'],'invalid_citation'), (['queue'],'lexically_supported')])
def test_citation_resolution(ids,status):
    assert m.check_claim('The inference queue limit is 128 requests.',demo_sources(),ids)['status'] == status

def test_numeric_evidence_is_literal():
    r=m.check_claim('The cache time to live is 600 seconds.',demo_sources(),['cache'])
    assert r['unmatched_numbers'] == ['600']
    assert '60 seconds' in r['evidence']['quote']

@pytest.mark.parametrize(('claim', 'evidence'), [
    ('The cache time to live is 1 minute.', 'The cache time to live is 60 seconds.'),
    ('The cache time to live is 1 hour.', 'The cache time to live is 60 minutes.'),
])
def test_equivalent_time_units_do_not_raise_numeric_review(claim, evidence):
    result = m.check_claim(claim, [{'id': 'cache', 'text': evidence}], ['cache'])
    assert result['status'] == 'lexically_supported'
    assert result['unmatched_numbers'] == []
    assert result['claim'] == claim
    assert result['evidence']['quote'] == evidence


def test_changed_time_quantity_still_needs_review():
    result = m.check_claim(
        'The cache time to live is 2 minutes.',
        [{'id': 'cache', 'text': 'The cache time to live is 60 seconds.'}],
        ['cache'],
    )
    assert result['status'] == 'numeric_review'
    assert result['unmatched_numbers'] == ['2']


def test_matching_entity_assignments_stay_supported():
    evidence = "Service Alpha uses 60 seconds and Service Beta uses 600 seconds."
    result = m.check_claim(evidence, [{"id": "svc", "text": evidence}], ["svc"])
    assert result["status"] == "lexically_supported"
    assert result["association_swaps"] == []


def test_swapped_entity_values_need_review():
    evidence = "Service Alpha uses 60 seconds and Service Beta uses 600 seconds."
    result = m.check_claim(
        "Service Alpha uses 600 seconds and Service Beta uses 60 seconds.",
        [{"id": "svc", "text": evidence}],
        ["svc"],
    )
    assert result["status"] == "association_review"
    assert result["unmatched_numbers"] == []
    assert result["association_swaps"] == [
        {"entity": "Service Alpha", "claim_value": "600 seconds", "evidence_value": "60 seconds"},
        {"entity": "Service Beta", "claim_value": "60 seconds", "evidence_value": "600 seconds"},
    ]


def test_equivalent_time_is_not_an_entity_swap():
    evidence = "Service Alpha uses 60 seconds and Service Beta uses 600 seconds."
    result = m.check_claim(
        "Service Alpha uses 1 minute and Service Beta uses 600 seconds.",
        [{"id": "svc", "text": evidence}],
        ["svc"],
    )
    assert result["status"] == "lexically_supported"
    assert result["association_swaps"] == []


def test_paraphrase_and_split_sentences_are_not_called_swaps():
    evidence = "Service Alpha uses 60 seconds and Service Beta uses 600 seconds."
    paraphrase = m.check_claim(
        "Alpha is at 600 seconds while Beta remains at 60 seconds.",
        [{"id": "svc", "text": evidence}],
        ["svc"],
    )
    assert paraphrase["association_swaps"] == []
    assert paraphrase["status"] != "association_review"
    split = m.check_claim(
        "Service Alpha uses 600 seconds and Service Beta uses 60 seconds.",
        [{"id": "svc", "text": "Service Alpha uses 60 seconds. Service Beta uses 600 seconds."}],
        ["svc"],
    )
    assert split["status"] == "numeric_review"
    assert split["association_swaps"] == []


def test_unrecognized_time_units_are_not_converted():
    result = m.check_claim(
        'The cache time to live is 1 day.',
        [{'id': 'cache', 'text': 'The cache time to live is 1 hour.'}],
        ['cache'],
    )
    assert result['status'] == 'numeric_review'
    assert result['unmatched_numbers'] == ['1']


def test_unrelated_never_passes_even_at_zero_threshold():
    assert m.check_claim('zebras galaxies',demo_sources(),['queue'],0)['status'] == 'insufficient_evidence'

@pytest.mark.parametrize('threshold',[-1,2,float('nan')])
def test_threshold_validation(threshold):
    with pytest.raises(ValueError): m.check_claim('test',demo_sources(),['queue'],threshold)


def test_percentages_and_bare_numbers_remain_distinct():
    evidence = "Service Alpha uses 10% and Service Beta uses 10."
    claim = "Service Alpha uses 10 and Service Beta uses 10%."
    result = m.check_claim(claim, [{"id": "src", "text": evidence}], ["src"])
    assert result["status"] == "association_review"
    assert [(row["claim_value"], row["evidence_value"]) for row in result["association_swaps"]] == [
        ("10", "10%"), ("10%", "10")
    ]
