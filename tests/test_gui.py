"""Integration tests; require an available graphical desktop and the C++ library."""
import tempfile
from pathlib import Path
import tkinter as tk
import unittest
from main import TypingTrainer
from session import State


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = TypingTrainer(self.root, history_path=Path(self.temp.name) / 'history.json')
        self.root.update()

    def tearDown(self):
        self.app.close()
        self.temp.cleanup()

    def type_text(self, text):
        self.app.input.insert('end-1c', text)
        self.root.update()

    def test_typing_timer_finish_and_history(self):
        app = self.app
        self.type_text(app.target[:20])
        self.assertIs(app.session.state, State.RUNNING)
        self.assertEqual(app.previous_text, app.target[:20])
        self.assertEqual(str(app.language_box['state']), 'disabled')
        app.session.started_at -= 30
        app._tick()
        self.root.update()
        self.assertIs(app.session.state, State.FINISHED)
        self.assertEqual(app.last_result.correct, 20)
        self.assertEqual(app.last_result.cpm, 40)
        self.assertEqual(len(app.store.load()), 1)
        app.finish()
        self.assertEqual(len(app.store.load()), 1)
        self.assertEqual(str(app.input['state']), 'disabled')
        app.reset()
        self.assertEqual(app.previous_text, '')
        self.assertIs(app.session.state, State.READY)

    def test_backspace_language_and_expired_input(self):
        app = self.app
        app.language.set('English')
        app._settings_changed()
        self.type_text(app.target[0] + '!')
        self.assertEqual(app.engine.analyze(app.target, app.previous_text, 1).mistakes, 1)
        app.input.delete('end-2c', 'end-1c')
        self.root.update()
        self.assertEqual(app.previous_text, app.target[0])
        app.session.started_at -= 30
        self.type_text('late')
        self.assertEqual(app.previous_text, app.target[0])
        self.assertEqual(app.last_result.typed, 1)
        self.assertEqual(app.last_result.language, 'EN')

    def test_paste_blocked_and_empty_session_not_saved(self):
        self.app.input.event_generate('<<Paste>>')
        self.root.update()
        self.assertEqual(self.app.previous_text, '')
        self.app.finish()
        self.assertEqual(self.app.store.load(), [])


if __name__ == '__main__':
    unittest.main()
