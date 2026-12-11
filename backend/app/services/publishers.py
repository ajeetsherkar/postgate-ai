import os
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from app.models.entities import Platform, PostVersion


class PublisherError(Exception):
    pass


@dataclass(frozen=True)
class PublishResult:
    external_post_id: str
    platform: Platform
    status: str
    metadata: dict


class Publisher(Protocol):
    platform: Platform

    def publish(self, version: PostVersion) -> PublishResult:
        ...


class MockPublisher:
    def __init__(self, platform: Platform):
        if platform not in (Platform.FACEBOOK, Platform.INSTAGRAM):
            raise ValueError("Unsupported publishing platform")

        self.platform = platform

    def publish(self, version: PostVersion) -> PublishResult:
        simulate_failure = os.getenv('POSTGATE_MOCK_PUBLISH_FAILURE', 'false').lower() == 'true'
        if simulate_failure:
            raise PublisherError('Simulated publishing failure')
        if not version.caption or not version.caption.strip():
            raise PublisherError("Cannot publish an empty caption")

        external_post_id = f"mock_{self.platform.value}_{uuid4().hex[:16]}"

        return PublishResult(
            external_post_id=external_post_id,
            platform=self.platform,
            status="published",
            metadata={
                "provider": "postgate_mock",
                "platform": self.platform.value,
                "post_version_id": str(version.id),
                "version_number": version.version_number,
                "mock": True,
            },
        )


def get_publisher(platform: Platform) -> Publisher:
    if platform == Platform.FACEBOOK:
        return MockPublisher(Platform.FACEBOOK)

    if platform == Platform.INSTAGRAM:
        return MockPublisher(Platform.INSTAGRAM)

    raise ValueError(f"Unsupported publishing platform: {platform}")
