"""Read-only preflight contract; fixture inventory, no remote calls."""
import pytest
from scripts import check_groq_access as access


def test_preflight_only_lists_models(monkeypatch):
    monkeypatch.setenv('GROQ_FREE_ACCOUNT_VERIFIED','1')
    monkeypatch.setenv('GROQ_PROJECT_VERIFIED','1')
    monkeypatch.setenv('GROQ_API_KEY','fixture-key-not-real')
    monkeypatch.setattr(access.GroqClient,'models',lambda self:{'openai/gpt-oss-20b'})
    monkeypatch.setattr(access.GroqClient,'complete',lambda *a,**k:pytest.fail('No generation allowed in preflight'))
    report=access.check('openai/gpt-oss-20b')
    assert report['generation_executed'] is False
    assert report['generation_permission']=='NOT_YET_TESTED'
    assert 'fixture-key' not in str(report)


def test_unlisted_model_stops_before_generation(monkeypatch):
    monkeypatch.setenv('GROQ_FREE_ACCOUNT_VERIFIED','1')
    monkeypatch.setenv('GROQ_PROJECT_VERIFIED','1')
    monkeypatch.setenv('GROQ_API_KEY','fixture-key-not-real')
    monkeypatch.setattr(access.GroqClient,'models',lambda self:set())
    with pytest.raises(ValueError,match='inventaire'):
        access.check('openai/gpt-oss-20b')


def test_missing_free_confirmation_never_uses_key(monkeypatch):
    monkeypatch.delenv('GROQ_FREE_ACCOUNT_VERIFIED',raising=False)
    monkeypatch.setattr(access.GroqClient,'models',lambda *a:pytest.fail('No network before confirmation'))
    with pytest.raises(ValueError,match='gratuit'):
        access.check('openai/gpt-oss-20b')


def test_missing_project_check_never_uses_key(monkeypatch):
    monkeypatch.setenv('GROQ_FREE_ACCOUNT_VERIFIED','1')
    monkeypatch.delenv('GROQ_PROJECT_VERIFIED',raising=False)
    monkeypatch.setattr(access.GroqClient,'models',lambda *a:pytest.fail('No network before project check'))
    with pytest.raises(ValueError,match='projet'):
        access.check('openai/gpt-oss-20b')
