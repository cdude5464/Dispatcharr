from django.test import SimpleTestCase

from apps.proxy.ts_proxy.constants import ChannelState
from apps.proxy.ts_proxy.state_utils import (
    decode_redis_text,
    should_mark_channel_error,
)


class DecodeRedisTextTests(SimpleTestCase):
    def test_decodes_bytes(self):
        self.assertEqual(decode_redis_text(b"worker-1"), "worker-1")

    def test_returns_non_bytes_unchanged(self):
        self.assertIsNone(decode_redis_text(None))
        self.assertEqual(decode_redis_text("active"), "active")


class ShouldMarkChannelErrorTests(SimpleTestCase):
    def test_marks_error_when_owner_matches_even_if_redis_returns_bytes(self):
        should_update, is_owner, current_owner, current_state = (
            should_mark_channel_error(
                current_owner=b"worker-1",
                worker_id="worker-1",
                current_state=b"active",
            )
        )

        self.assertTrue(should_update)
        self.assertTrue(is_owner)
        self.assertEqual(current_owner, "worker-1")
        self.assertEqual(current_state, "active")

    def test_marks_error_when_owner_expired_and_state_is_pre_active(self):
        should_update, is_owner, current_owner, current_state = (
            should_mark_channel_error(
                current_owner=None,
                worker_id="worker-1",
                current_state=b"waiting_for_clients",
            )
        )

        self.assertTrue(should_update)
        self.assertFalse(is_owner)
        self.assertIsNone(current_owner)
        self.assertEqual(current_state, ChannelState.WAITING_FOR_CLIENTS)

    def test_skips_error_when_other_worker_owns_channel(self):
        should_update, is_owner, current_owner, current_state = (
            should_mark_channel_error(
                current_owner=b"worker-2",
                worker_id="worker-1",
                current_state=b"active",
            )
        )

        self.assertFalse(should_update)
        self.assertFalse(is_owner)
        self.assertEqual(current_owner, "worker-2")
        self.assertEqual(current_state, ChannelState.ACTIVE)

    def test_skips_error_when_owner_expired_but_channel_is_already_active(self):
        should_update, is_owner, current_owner, current_state = (
            should_mark_channel_error(
                current_owner=None,
                worker_id="worker-1",
                current_state=b"active",
            )
        )

        self.assertFalse(should_update)
        self.assertFalse(is_owner)
        self.assertEqual(current_state, ChannelState.ACTIVE)
