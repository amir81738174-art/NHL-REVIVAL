import asyncio


async def wait_for(tg, chat_id: int, needle: str, timeout: float = 5.0):
    for _ in range(int(timeout / 0.05)):
        found = [m for m in tg.chat(chat_id) if needle in m.text]
        if found:
            return found[-1]
        await asyncio.sleep(0.05)
    raise AssertionError("Expected message not received")
