from app.services.claims import check_claims, validate_and_rewrite


def test_verified_business_claim_is_supported():
    warnings = check_claims(
        "We serve freshly brewed coffee and offer pastries.",
        [
            "Serves freshly brewed coffee.",
            "Offers pastries alongside coffee.",
        ],
    )

    assert warnings == []


def test_unsupported_percentage_is_flagged():
    warnings = check_claims(
        "Our coffee improves productivity by 90 percent.",
        ["Serves freshly brewed coffee."],
    )

    assert len(warnings) == 1
    assert warnings[0]["severity"] == "high"
    assert warnings[0]["supported_by_verified_fact"] is False


def test_unsupported_certification_is_flagged():
    warnings = check_claims(
        "Our coffee is officially certified as the best.",
        ["Serves freshly brewed coffee."],
    )

    assert len(warnings) == 1


def test_promotional_language_is_not_automatically_flagged():
    warnings = check_claims(
        "Good morning, neighbors! Come by and say hello.",
        ["Serves freshly brewed coffee."],
    )

    assert warnings == []


def test_supported_claims_do_not_trigger_rewrite():
    result = validate_and_rewrite(
        caption="We serve freshly brewed coffee and offer pastries.",
        hashtags=["Coffee", "Pastries"],
        call_to_action=None,
        verified_facts=[
            "Serves freshly brewed coffee.",
            "Offers pastries alongside coffee.",
        ],
    )

    assert result["validation_passed"] is True
    assert result["warnings"] == []
    assert result["rewrite_attempted"] is False
