import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import main


class Flow(unittest.IsolatedAsyncioTestCase):
    async def test_modes(self):
        for mode in ("one", "many"):
            m = MagicMock(spec=main.Message)
            m.chat = MagicMock(id=123)
            m.message_id = 42
            m.answer = AsyncMock()
            m.answer.return_value = m
            m.edit_text = AsyncMock()
            m.text = "/start"
            await main.receive(m)
            s = main.sessions[123]
            q = MagicMock(message=m, from_user=MagicMock(id=123), answer=AsyncMock())
            for action in ("skip", mode):
                q.data = s.key + ":" + action
                await main.click(q)
            m.text = None
            m.document = MagicMock(file_id="f", file_name="a.mov", file_size=123)
            with patch("main.deliver", new_callable=AsyncMock) as send:
                await main.receive(m)
                if mode == "many":
                    await main.receive(m)
                    send.assert_not_awaited()
                    m.text = "/end"
                    await main.receive(m)
                    self.assertEqual(len(s.files), 2)
                send.assert_awaited_once_with(m, s)

            m.answer.assert_awaited_once()
            m.edit_text.assert_awaited()

    async def test_navigation(self):
        for uid in (123, main.ADMIN):
            m = MagicMock(spec=main.Message)
            m.chat = MagicMock(id=uid)
            m.message_id = 42
            m.edit_text = AsyncMock()
            m.answer = AsyncMock()
            s = main.sessions[uid] = main.Session(m)
            q = MagicMock(message=m, from_user=MagicMock(id=uid), answer=AsyncMock())
            for action, expected in [('skip','choose'), ('many','many'), ('back','choose'),
                                     ('home','names'), ('admin','admin' if uid == main.ADMIN else 'names'),
                                     ('close','admin' if uid == main.ADMIN else 'names')]:
                q.data = s.key + ':' + action
                await main.click(q)
                self.assertEqual(s.stage, expected)
            self.assertEqual(main.paused, uid == main.ADMIN)
            m.answer.assert_not_called()
            m.edit_text.assert_awaited()
        main.paused = False
