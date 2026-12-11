from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import Platform
from app.services.publishers import (
    MockPublisher,
    PublisherError,
    get_publisher,
)


def make_version(caption="PostGate automated test"):
    return SimpleNamespace(
        id=uuid4(),
        caption=caption,
        version_number=1,
    )


@pytest.mark.parametrize(
    "platform",
    [Platform.FACEBOOK, Platform.INSTAGRAM],
)
def test_mock_publisher_returns_valid_result(platform):
    result = get_publisher(platform).publish(make_version())

    assert result.platform == platform
    assert result.status == "published"
    assert result.external_post_id.startswith(f"mock_{platform.value}_")
    assert result.metadata["provider"] == "postgate_mock"
    assert result.metadata["mock"] is True


def test_external_post_ids_are_unique():
    publisher = get_publisher(Platform.FACEBOOK)

    first = publisher.publish(make_version())
    second = publisher.publish(make_version())

    assert first.external_post_id != second.external_post_id


@pytest.mark.parametrize(
    "platform",
    [Platform.FACEBOOK, Platform.INSTAGRAM],
)
def test_empty_caption_is_rejected(platform):
    publisher = get_publisher(platform)

    with pytest.raises(PublisherError):
        publisher.publish(make_version("   "))


def test_unsupported_platform_is_rejected():
    with pytest.raises(ValueError):
        MockPublisher("unsupported")


def test_factory_rejects_unsupported_platform():
    with pytest.raises(ValueError):
        get_publisher("unsupported")


def test_mock_publisher_can_simulate_failure(monkeypatch):
    import pytest
    from types import SimpleNamespace
    from app.models.entities import Platform
    from app.services.publishers import MockPublisher, PublisherError

    monkeypatch.setenv("POSTGATE_MOCK_PUBLISH_FAILURE", "true")
    publisher = MockPublisher(Platform.FACEBOOK)

    with pytest.raises(PublisherError, match="Simulated publishing failure"):
        publisher.publish(SimpleNamespace(caption="A valid test caption"))
