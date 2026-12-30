"""Actual frozen inference, deterministic agent, no remote provider or Test access."""
import pytest
from dashboard.platform_api import Platform,examples
from src import registry
from src.agent.service import Agent
from src.manufacturing.predict import ModePredictor
from src.store import Store

pytestmark=pytest.mark.skipif(not registry.entry('ai4i_modes')[0].exists(),reason='Authentic owner-local model unavailable; validate in installed local environment')


def test_scope_reaches_uncertainty_and_ood_escalation(tmp_path):
    platform=Platform(Store(tmp_path/'qa.sqlite3'),modes=ModePredictor(*registry.entry('ai4i_modes')))
    record=examples()[0]['record']
    agent=Agent(platform)
    run=agent.ask({'question':'Diagnostic de la machine','record':record},'visiteur local')
    assert any(d['kind']=='EXPLANATION_SCOPE' and 'cause physique' in d['message'] for d in run['uncertainty']['items'])
    run=agent.ask({'question':'Diagnostic de la machine','record':record|{'torque_Nm':500.}},'visiteur local')
    assert run['uncertainty']['level']=='HIGH' and run['human_review']['required']
    assert not any(d['kind']=='EXPLANATION_SCOPE' for d in run['uncertainty']['items'])
