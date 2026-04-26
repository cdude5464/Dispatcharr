"""Small helpers for Redis-backed TS proxy channel state decisions."""

from .constants import ChannelState


def decode_redis_text(value):
    """Normalize Redis bytes responses to text for comparisons and logging."""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def should_mark_channel_error(current_owner, worker_id, current_state):
    """Return whether a failed worker should write channel ERROR state.

    We should mark the channel errored when:
    - the current worker still owns the channel, or
    - ownership has expired and the channel never became active.
    """

    current_owner = decode_redis_text(current_owner)
    current_state = decode_redis_text(current_state)

    is_owner = bool(current_owner and worker_id and current_owner == worker_id)
    no_owner = current_owner is None
    should_update = is_owner or (
        no_owner and current_state in ChannelState.PRE_ACTIVE
    )

    return should_update, is_owner, current_owner, current_state
