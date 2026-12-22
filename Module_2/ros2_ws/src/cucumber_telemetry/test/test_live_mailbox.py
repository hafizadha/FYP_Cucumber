"""A stalled WebSocket should retain the latest frame and ordered updates."""
import asyncio
from unittest.mock import AsyncMock

from cucumber_telemetry.dashboard_bridge import LIVE_MAX_QUEUED_UPDATES, _LiveMailbox


def test_slow_client_skips_frames_and_keeps_ordered_updates():
    async def exercise():
        mailbox = _LiveMailbox()
        sending = asyncio.Event()
        release = asyncio.Event()
        delivered = asyncio.Queue()

        async def send_json(event):
            if event["type"] == "connect":
                sending.set()
                await release.wait()
            delivered.put_nowait(event)

        ws = AsyncMock()
        ws.send_json.side_effect = send_json
        sender = asyncio.create_task(mailbox.send(ws))
        try:
            connect = {"type": "connect"}
            grade = {"type": "grade", "record": {"id": "cuke_0001"}}
            sorting = {"type": "arm", "status": "SORTING"}
            mailbox.offer(connect)
            await asyncio.wait_for(sending.wait(), timeout=1.0)

            def publish_from_ros():
                mailbox.offer({"type": "frame", "seq": 1})
                mailbox.offer(grade)
                mailbox.offer({"type": "frame", "seq": 2})
                mailbox.offer(sorting)
                mailbox.offer({"type": "frame", "seq": 3})

            await asyncio.to_thread(publish_from_ros)
            release.set()
            received = [
                await asyncio.wait_for(delivered.get(), timeout=1.0)
                for _ in range(4)
            ]
            assert received == [connect, grade, sorting, {"type": "frame", "seq": 3}]
            assert delivered.empty()
        finally:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    asyncio.run(exercise())


def test_client_disconnects_if_ordered_updates_overflow():
    async def exercise():
        mailbox = _LiveMailbox()
        for index in range(LIVE_MAX_QUEUED_UPDATES + 1):
            mailbox.offer({"type": "grade", "record": {"id": str(index)}})

        ws = AsyncMock()
        await asyncio.wait_for(mailbox.send(ws), timeout=1.0)
        ws.send_json.assert_not_awaited()
        ws.close.assert_awaited_once_with(code=1013)

    asyncio.run(exercise())
