"""Functional contracts using frozen models and explicit hypothetical scenarios, never Test."""
import pytest
from dashboard.platform_api import Platform, examples
from src import registry, reports
from src.manufacturing.predict import ModePredictor
from src.store import Store

pytestmark=pytest.mark.skipif(not registry.entry('ai4i_modes')[0].exists(),reason='Authentic owner-local model unavailable; validate in installed local environment')


@pytest.fixture(scope="module")
def predictor():
    return ModePredictor(*registry.entry('ai4i_modes'))


def test_report_suppresses_abstained_scores_without_changing_prediction(predictor,tmp_path):
    platform=Platform(Store(tmp_path/'qa.sqlite3'),modes=predictor)
    record=examples()[0]['record']|{'torque_Nm':500.}
    saved=platform.predict(record,'visiteur local',None)
    assert saved['prediction']==predictor.predict(record)
    report=reports.manufacturing(saved)
    section=next(s for s in report['sections'] if s['title']=='Prédiction du modèle')
    assert saved['prediction']['status']=='OUT_OF_DISTRIBUTION'
    assert all(row[2]=='—' for row in section['rows'])
    assert any('hors du domaine' in note for s in report['sections'] for note in s.get('notes',[]))


def test_invalid_and_missing_simulations_do_not_impute(predictor):
    base=examples()[0]['record']
    for change in [{'tool_wear_min':None},{'rotational_speed_rpm':0},{'torque_Nm':-1},{'air_temperature_K':20}]:
        with pytest.raises(ValueError):
            predictor.simulate(base,base|change)
    scenario=predictor.simulate(base,base|{'process_temperature_K':base['air_temperature_K']-1})
    assert scenario['after']['status']=='OUT_OF_DISTRIBUTION'
    assert all(not m.get('contributions') for m in scenario['after']['modes'])


def test_local_shapley_additivity_is_not_probability_calibration(predictor):
    for sample in examples():
        prediction=predictor.predict(sample['record'])
        for mode in prediction['modes']:
            if mode.get('contributions'):
                assert mode['median_score']+sum(c['contribution'] for c in mode['contributions'])==pytest.approx(mode['score'],abs=1e-10)
        assert 'pas' in prediction['score_semantics'] and 'probabilité' in prediction['score_semantics']
