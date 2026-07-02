from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class ZoomMeetingResult:
    url: str
    meeting_id: str


class ZoomAdapter:
    def create_meeting(self, topic: str, agenda: str) -> ZoomMeetingResult:
        raise NotImplementedError


class MockZoomAdapter(ZoomAdapter):
    def create_meeting(self, topic: str, agenda: str) -> ZoomMeetingResult:
        token = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        meeting_id = f'mock-{token}'
        return ZoomMeetingResult(url=f'https://zoom.us/j/{meeting_id}', meeting_id=meeting_id)


class LiveZoomAdapter(MockZoomAdapter):
    # Placeholder for a later real Zoom API implementation.
    pass
