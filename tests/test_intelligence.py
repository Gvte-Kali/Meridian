from datetime import date, timedelta
import gzip

import pytest

from engine import intel_sources, intelligence

DAY = date(2026, 12, 10)
AT = DAY.isoformat()
NO_POSITION = {"held": False}
VOTES = {"strong_buy": 2, "buy": 3, "hold": 0, "sell": 0, "strong_sell": 0}


def listing(price=80, quality=85, fair=100, day=AT):
    return {"currency": "EUR", "asset_type": "action", "last_close": price,
            "as_of": day, "models": {
                "score": {"as_of": day, "result": {"quality": quality}},
                "valuation": {"as_of": day, "result": {"method": {
                    "dcf": {"fair_value_per_share": fair}}}},
            }}


def observation(kind, payload, day=AT, id=1):
    return {"kind": kind, "payload": intelligence.validate(kind, payload),
            "observed_on": day, "instrument_id": 1, "id": id, "source": "Synthetic"}


@pytest.mark.parametrize(("item", "expected"), [
    (listing(price=140), ("wait", "expensive", "moderate")),
    (listing(price=50, quality=20), ("wait", "risk_or_quality", "high")),
    (listing(price=50), ("buy", "entry", "low")),
    (listing(day="2020-01-01"), ("insufficient", "missing", "unknown")),
])
def test_signals_and_vigilance(item, expected):
    decision = intelligence.decision(item, [], NO_POSITION, DAY)
    assert (decision["signal"], decision["reason"], decision["vigilance"]) == expected
    assert len(decision["summary"]) == 4


def test_profile_exposure_changes_signal_without_changing_quality():
    profiles = [{"held": True, "weight": 0.1}, {"held": True, "weight": 0.95}]
    first, second = [intelligence.decision(listing(price=95), [], p, DAY) for p in profiles]
    assert first["signal"] == second["signal"] == "wait"
    assert first["quality"] == second["quality"] == 85
    assert (first["personal"], second["personal"]) == ("hold", "reduce")


def test_consensus_currency_disagreement_and_downward_revision():
    votes = VOTES | {"sell": 4}
    rows = [
        observation("consensus", {"currency": "USD", "votes": votes, "target_mean": 140}),
        observation("consensus", {"currency": "EUR", "target_mean": 100}, id=2),
        observation("consensus", {"currency": "EUR", "target_mean": 80}, (DAY-timedelta(days=7)).isoformat(), 3),
        observation("recommendation", {"institution": "Synthetic bank", "original": "Neutral",
                    "classification": "hold", "currency": "EUR", "target": 95, "previous_target": 110}, id=4),
    ]
    result = intelligence.decision(listing(), rows, NO_POSITION, DAY)
    assert result["analyst"]["upside"] == 0.25
    assert result["analyst"]["changes"]["7"] == 0.25
    assert result["analyst"]["contradiction"] is True
    assert result["analyst"]["negative_revisions"] == 1
    assert result["vigilance"] == "high"


def test_targets_missing_or_stale_and_event_without_cause():
    row = observation("consensus", {"currency": "USD", "votes": VOTES, "target_mean": 150}, "2024-01-01")
    item = listing() | {"analysis": {"latest_exceptional_move": {"flagged": True}}}
    result = intelligence.decision(item, [row], NO_POSITION, DAY)
    assert result["analyst"]["upside"] is None
    assert result["checks"]["analysts"] is False
    assert result["risks"][0]["code"] == "exceptional"
    assert result["risks"][0]["observation_id"] is None


def test_provider_parsers_and_bounds():
    row = {"period": AT, "strongBuy": 2, "buy": 3, "hold": 0, "sell": 0, "strongSell": 0}
    assert intel_sources.normalize_finnhub(row)["payload"]["votes"] == VOTES
    with pytest.raises(ValueError):
        intel_sources.normalize_finnhub(row | {"hold": -1})
    raw = gzip.compress(b"TIME_PERIOD,OBS_VALUE\n2026-12-10,2.25\n")
    assert intel_sources.normalize_ecb(raw)[1]["value"] == 2.25
    with pytest.raises(ValueError):
        intel_sources.normalize_ecb(gzip.compress(b"x" * (intel_sources.MAX_RESPONSE+1)))


def test_validation_and_untrusted_markdown():
    with pytest.raises(ValueError):
        intelligence.validate("consensus", {"target_mean": 25})
    safe = intelligence.validate("news", {"title": "Synthetic", "secret": "fake-secret"})
    text = intelligence.research_markdown({"note": "```", "data": safe})
    assert "fake-secret" not in text
    assert text.count("```") == 2
    assert "instruction" in text.lower()


def test_position_threshold_uses_existing_basis_once():
    item = listing() | {"id": 8}
    position = {"id": 8, "units": "2.5", "cost_decimal": "25.50", "market_value": 20.0}
    books = [{"kind": "CTO", "positions": [position], "value": 20.0}]
    result = intelligence.position_context(books, item, {"intel_exit_fee": "1.25"})
    assert result["break_even"] == 10.70
    assert result["cost"] == "25.50"
    assert result["weight"] == 1
    assert intelligence.position_context(books, item, {})["break_even"] is None
