"""A confirmed reset removes the stored session even when the assistant is open."""
from pathlib import Path
from tempfile import TemporaryDirectory
from offline import OfflineTestCase
from unittest.mock import Mock, patch

import app
from prompt_assistant import PromptAssistant


class ResetTest(OfflineTestCase):
    def test_reset_and_cancel_with_or_without_assistant(self):
        for approved in (False, True):
            for opened in (False, True):
                with self.subTest(approved=approved, opened=opened), TemporaryDirectory() as temp:
                    root = Path(temp)
                    prefs, chat, user_prompt = (root / f for f in ('settings.json', 'chat/session.json', 'example.txt'))
                    chat.parent.mkdir()
                    for path in (prefs, chat, user_prompt):
                        path.write_text('previous', encoding='utf-8')
                    gui = object.__new__(app.App)
                    gui.language = 'de'
                    gui.restart_requested = gui.closing = gui.busy = False
                    gui.win = Mock()
                    gui.engine = Mock()
                    gui.assistant_runtime = Mock()
                    gui.preloader = Mock(active=False)
                    gui.assistant = None
                    if opened:
                        assistant = Mock(working=False, save_timer='save-after', timer='poll-after')
                        assistant.shutdown.side_effect = lambda **kw: PromptAssistant.shutdown(assistant, **kw)
                        assistant.save_session.side_effect = lambda: chat.write_text('resaved', encoding='utf-8')
                        gui.assistant = assistant
                    with patch.object(app, 'ROOT', root), patch.object(app.messagebox, 'askyesno', return_value=approved):
                        gui.reset_settings()
                    self.assertEqual(gui.restart_requested, approved)
                    self.assertEqual(prefs.exists(), not approved)
                    self.assertEqual(chat.exists(), not approved)
                    self.assertEqual(user_prompt.read_text(encoding='utf-8'), 'previous')
                    if opened and approved:
                        assistant.after_cancel.assert_any_call('save-after')
                        assistant.save_session.assert_not_called()

    def test_resume_after_portable_folder_move(self):
        with TemporaryDirectory() as temp:
            initial = Path(temp) / 'Erster Ordner'
            moved = initial.with_name('Mit Umlauten äöü')
            session = Path('chat/session.json')
            gui = Mock(session_path=initial / session, save_timer=None,
                       turns=[dict(speaker='user', body='Berge')],
                       messages=[dict(role='user', content='Berge')],
                       drafts=[], active=[], selected=set())
            gui.entry.get.return_value = 'Nächste Anfrage'
            PromptAssistant.save_session(gui)
            self.assertTrue((initial / session).is_file())
            initial.rename(moved)
            restored = Mock(session_path=moved / session)
            PromptAssistant.restore_session(restored)
            self.assertEqual(restored.messages, gui.messages)
            self.assertEqual(restored.turns, gui.turns)
            restored.entry.insert.assert_called_once_with('1.0', 'Nächste Anfrage')
