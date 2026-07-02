from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable, Sequence

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError


@dataclass
class SlackChannelResult:
    channel_name: str
    channel_id: str


class SlackAdapter:
    def create_incident_channel(self, incident_id: str, service: str) -> SlackChannelResult:
        raise NotImplementedError

    def post_message(self, channel_id: str, text: str) -> None:
        raise NotImplementedError

    def invite_responders(self, channel_id: str, responders: list[str]) -> None:
        raise NotImplementedError


class MockSlackAdapter(SlackAdapter):
    def create_incident_channel(self, incident_id: str, service: str) -> SlackChannelResult:
        suffix = incident_id.split("-")[0][:8]
        name = f"incident-{service}-{suffix}".replace("_", "-").lower()
        return SlackChannelResult(channel_name=f"#{name}", channel_id=f"chan-{incident_id[:8]}")

    def post_message(self, channel_id: str, text: str) -> None:
        return None

    def invite_responders(self, channel_id: str, responders: list[str]) -> None:
        return None


class LiveSlackAdapter(SlackAdapter):
    """
    Live Slack adapter using slack_sdk.WebClient.

    Expected env/config values:
      - SLACK_BOT_TOKEN (required)
      - SLACK_DEFAULT_PRIVATE_CHANNEL (optional, default False)

    Required Slack app scopes will depend on your Slack workspace setup,
    but typically include permissions for creating channels, posting
    messages, and inviting users.
    """

    def __init__(
            self,
            bot_token: str,
            *,
            default_private_channel: bool = False,
            channel_prefix: str = "incident",
            fallback_to_mock_on_error: bool = False,
    ) -> None:
        if not bot_token:
            raise ValueError("bot_token is required for LiveSlackAdapter")

        self.client = WebClient(token=bot_token)
        self.default_private_channel = default_private_channel
        self.channel_prefix = channel_prefix.strip("-_ ")
        self.fallback_to_mock_on_error = fallback_to_mock_on_error

    def _sanitize_channel_part(self, value: str) -> str:
        value = value.strip().lower()
        value = value.replace("_", "-")
        value = re.sub(r"[^a-z0-9-]+", "-", value)
        value = re.sub(r"-{2,}", "-", value).strip("-")
        return value or "unknown"

    def _build_channel_name(self, incident_id: str, service: str) -> str:
        incident_part = self._sanitize_channel_part(incident_id)[:16]
        service_part = self._sanitize_channel_part(service)[:20]
        base = f"{self.channel_prefix}-{service_part}-{incident_part}"
        return base[:80]

    def _coerce_mention_to_user_id(self, responder: str) -> str | None:
        """
        Accepts either:
          - raw Slack user ID: U123ABC456
          - mention format: <@U123ABC456>
          - plain @handle (not resolvable here, so ignored)
        """
        if not responder:
            return None

        candidate = responder.strip()

        m = re.fullmatch(r"<@([A-Z0-9]+)>", candidate)
        if m:
            return m.group(1)

        if re.fullmatch(r"[A-Z0-9]+", candidate):
            return candidate

        return None

    def create_incident_channel(self, incident_id: str, service: str) -> SlackChannelResult:
        channel_name = self._build_channel_name(incident_id, service)

        try:
            # Slack conversation create endpoint via Web API.
            # Public channels are usually the easiest demo path.
            resp = self.client.conversations_create(
                name=channel_name,
                is_private=self.default_private_channel,
            )
            channel = resp["channel"]
            created_name = channel.get("name", channel_name)
            channel_id = channel["id"]
            return SlackChannelResult(channel_name=f"#{created_name}", channel_id=channel_id)
        except SlackApiError as exc:
            if self.fallback_to_mock_on_error:
                suffix = incident_id.split("-")[0][:8]
                name = f"incident-{service}-{suffix}".replace("_", "-").lower()
                return SlackChannelResult(channel_name=f"#{name}", channel_id=f"chan-{incident_id[:8]}")
            raise RuntimeError(f"Failed to create Slack channel: {exc.response['error']}") from exc

    def post_message(self, channel_id: str, text: str) -> None:
        try:
            self.client.chat_postMessage(
                channel=channel_id,
                text=text,
            )
        except SlackApiError as exc:
            if self.fallback_to_mock_on_error:
                return None
            raise RuntimeError(f"Failed to post Slack message: {exc.response['error']}") from exc

    def invite_responders(self, channel_id: str, responders: list[str]) -> None:
        user_ids: list[str] = []
        for responder in responders:
            user_id = self._coerce_mention_to_user_id(responder)
            if user_id:
                user_ids.append(user_id)

        if not user_ids:
            return None

        try:
            # Slack API expects comma-separated user IDs.
            self.client.conversations_invite(
                channel=channel_id,
                users=",".join(user_ids),
            )
        except SlackApiError as exc:
            if self.fallback_to_mock_on_error:
                return None
            raise RuntimeError(f"Failed to invite responders: {exc.response['error']}") from exc