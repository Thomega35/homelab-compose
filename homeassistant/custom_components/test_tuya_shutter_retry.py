import asyncio
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.exceptions import HomeAssistantError

path = Path(__file__).parent / "tuya_shutter_retry" / "__init__.py"
spec = importlib.util.spec_from_file_location("tuya_shutter_retry", path)
retry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retry)


class FakeHass:
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.bus = SimpleNamespace(async_listen=self.listen)
        self.services = SimpleNamespace(
            async_call=self.call, async_register=self.register
        )
        self.states = SimpleNamespace(get=lambda entity: SimpleNamespace(state="unknown"))
        self.responses = []
        self.calls = []
        self.tasks = []
        self.notifications = []

    def listen(self, event_type, callback):
        self.listener = callback

    def register(self, domain, name, handler, schema):
        self.command = handler

    def async_create_background_task(self, coro, name, eager_start):
        task = asyncio.create_task(coro)
        self.tasks.append(task)
        return task

    async def call(self, domain, service, data, blocking):
        if domain == "persistent_notification":
            self.notifications.append(data)
            return
        self.calls.append((service, data["entity_id"]))
        if self.responses:
            result = self.responses.pop(0)
            if isinstance(result, Exception):
                raise result


def rejection():
    return HomeAssistantError(translation_domain="tuya", translation_key="command_rejected")


class RetryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = FakeHass()
        await retry.async_setup(self.hass, {})

    async def command(self, entity="cover.test", direction="open"):
        await self.hass.command(SimpleNamespace(data={"entity_id": entity, "direction": direction}))

    async def test_retries_rejections_until_accepted(self):
        self.hass.responses = [rejection(), rejection(), None]
        with patch.object(retry, "RETRY_INTERVAL", 0.001):
            await self.command()
            await self.hass.tasks[-1]
        self.assertEqual(len(self.hass.calls), 3)
        self.assertEqual(self.hass.notifications, [])

    async def test_stops_and_alerts_after_deadline(self):
        self.hass.responses = [rejection()] * 100
        with patch.object(retry, "RETRY_INTERVAL", 0.001), patch.object(retry, "RETRY_DURATION", 0.004):
            await self.command()
            await self.hass.tasks[-1]
        self.assertGreater(len(self.hass.calls), 1)
        self.assertEqual(len(self.hass.notifications), 1)

    async def test_other_errors_are_not_retried(self):
        self.hass.responses = [HomeAssistantError("other failure")]
        await self.command()
        await self.hass.tasks[-1]
        self.assertEqual(len(self.hass.calls), 1)
        self.assertIn("other failure", self.hass.notifications[0]["message"])

    async def test_unavailable_is_not_reported_as_success(self):
        self.hass.states.get = lambda entity: SimpleNamespace(state="unavailable")
        await self.command()
        await self.hass.tasks[-1]
        self.assertEqual(self.hass.calls, [])
        self.assertEqual(len(self.hass.notifications), 1)

    async def test_opposite_manual_command_cancels_pending_retry(self):
        self.hass.responses = [rejection()]
        await self.command()
        await asyncio.sleep(0)
        event = SimpleNamespace(data={"domain": "cover", "service": "close_cover", "service_data": {"entity_id": "cover.test"}})
        selected = SimpleNamespace(referenced={"cover.test"}, indirectly_referenced=set())
        with patch.object(retry.target, "async_extract_referenced_entity_ids", return_value=selected):
            self.hass.listener(event)
        with self.assertRaises(asyncio.CancelledError):
            await self.hass.tasks[-1]
        self.assertEqual(len(self.hass.calls), 1)

    async def test_new_request_replaces_pending_retry(self):
        self.hass.responses = [rejection(), None]
        await self.command()
        await asyncio.sleep(0)
        first = self.hass.tasks[-1]
        await self.command(direction="close")
        await self.hass.tasks[-1]
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.assertEqual(self.hass.calls, [("open_cover", "cover.test"), ("close_cover", "cover.test")])

    async def test_failed_shutter_does_not_block_another(self):
        self.hass.responses = [rejection(), None]
        await self.command()
        await asyncio.sleep(0)
        first = self.hass.tasks[-1]
        await self.command(entity="cover.other")
        await self.hass.tasks[-1]
        self.assertEqual(self.hass.calls, [("open_cover", "cover.test"), ("open_cover", "cover.other")])
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first

    async def test_stop_all_cancels_pending_retry(self):
        self.hass.responses = [rejection()]
        await self.command()
        await asyncio.sleep(0)
        event = SimpleNamespace(data={"domain": "cover", "service": "stop_cover", "service_data": {"entity_id": "all"}})
        self.hass.listener(event)
        with self.assertRaises(asyncio.CancelledError):
            await self.hass.tasks[-1]
        self.assertEqual(len(self.hass.calls), 1)


if __name__ == "__main__":
    unittest.main()
