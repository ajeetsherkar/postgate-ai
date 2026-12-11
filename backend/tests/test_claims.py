from app.services import claims


FACTS = [
    "Serves freshly brewed coffee.",
    "Offers pastries alongside coffee.",
]


def initial_state(caption):
    return {
        "caption": caption,
        "hashtags": ["Coffee"],
        "call_to_action": None,
        "verified_facts": FACTS,
        "warnings": [],
        "validation_passed": False,
        "rewrite_attempted": False,
    }


def test_verified_business_claim_is_supported(monkeypatch):
    monkeypatch.setattr(
        claims,
        "_llm_check_claims",
        lambda caption, facts: [],
    )

    warnings = claims._check_node(
        initial_state("We serve freshly brewed coffee and offer pastries.")
    )

    assert warnings["warnings"] == []
    assert warnings["validation_passed"] is True


def test_unsupported_percentage_is_flagged(monkeypatch):
    monkeypatch.setattr(
        claims,
        "_llm_check_claims",
        lambda caption, facts: [],
    )

    result = claims._check_node(
        initial_state("Our coffee improves productivity by 90 percent.")
    )

    assert len(result["warnings"]) >= 1
    assert result["warnings"][0]["severity"] == "high"


def test_unsupported_certification_is_flagged(monkeypatch):
    monkeypatch.setattr(
        claims,
        "_llm_check_claims",
        lambda caption, facts: [],
    )

    result = claims._check_node(
        initial_state("Our coffee is officially certified as the best.")
    )

    assert len(result["warnings"]) >= 1


def test_high_risk_claim_not_supported_by_keyword_overlap():
    assert claims._fact_supports_claim(
        "Our coffee is guaranteed to improve productivity by 90 percent.",
        ["Serves freshly brewed coffee."],
    ) is False


def test_promotional_language_is_not_automatically_flagged(monkeypatch):
    monkeypatch.setattr(
        claims,
        "_llm_check_claims",
        lambda caption, facts: [],
    )

    result = claims._check_node(
        initial_state("Good morning, neighbors! Come by and say hello.")
    )

    assert result["warnings"] == []


def test_llm_fact_checker_is_called(monkeypatch):
    captured = {}

    def fake_llm_check(caption, facts):
        captured["caption"] = caption
        captured["facts"] = facts
        return [{
            "claim": "Our coffee improves productivity by 90 percent.",
            "reason": "No verified fact supports this statistic.",
            "severity": "high",
            "supported_by_verified_fact": False,
        }]

    monkeypatch.setattr(claims, "_llm_check_claims", fake_llm_check)

    result = claims._check_node(
        initial_state("Our coffee improves productivity by 90 percent.")
    )

    assert captured["facts"] == FACTS
    assert len(result["warnings"]) >= 1
    assert result["validation_passed"] is False


def test_unsupported_claim_is_rewritten_once_and_checked_again(monkeypatch):
    calls = {"rewrite": 0, "check": 0}

    def fake_llm_check(caption, facts):
        calls["check"] += 1

        if "90 percent" in caption:
            return [{
                "claim": "Our coffee improves productivity by 90 percent.",
                "reason": "Unsupported statistic.",
                "severity": "high",
                "supported_by_verified_fact": False,
            }]

        return []

    def fake_rewrite(state):
        calls["rewrite"] += 1
        return {
            "caption": "Enjoy freshly brewed coffee with our pastries.",
            "hashtags": ["Coffee", "Pastries"],
            "call_to_action": "Visit us today!",
            "rewrite_attempted": True,
        }

    monkeypatch.setattr(claims, "_llm_check_claims", fake_llm_check)
    monkeypatch.setattr(claims, "_rewrite_node", fake_rewrite)

    result = claims.build_claim_graph().invoke(
        initial_state("Our coffee improves productivity by 90 percent."),
        config={"recursion_limit": 5},
    )

    assert calls["rewrite"] == 1
    assert calls["check"] == 2
    assert result["rewrite_attempted"] is True
    assert result["validation_passed"] is True
    assert result["warnings"] == []


def test_unsupported_claim_remains_flagged_after_one_rewrite(monkeypatch):
    calls = {"rewrite": 0, "check": 0}

    def fake_llm_check(caption, facts):
        calls["check"] += 1
        return [{
            "claim": caption,
            "reason": "Still unsupported by verified facts.",
            "severity": "high",
            "supported_by_verified_fact": False,
        }]

    def fake_rewrite(state):
        calls["rewrite"] += 1
        return {
            "caption": "Our coffee guarantees better productivity.",
            "hashtags": ["Coffee"],
            "call_to_action": None,
            "rewrite_attempted": True,
        }

    monkeypatch.setattr(claims, "_llm_check_claims", fake_llm_check)
    monkeypatch.setattr(claims, "_rewrite_node", fake_rewrite)

    result = claims.build_claim_graph().invoke(
        initial_state("Our coffee improves productivity by 90 percent."),
        config={"recursion_limit": 5},
    )

    assert calls["rewrite"] == 1
    assert calls["check"] == 2
    assert result["rewrite_attempted"] is True
    assert result["validation_passed"] is False
    assert len(result["warnings"]) >= 1
