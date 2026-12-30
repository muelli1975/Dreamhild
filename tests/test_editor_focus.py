from types import SimpleNamespace
from offline import OfflineTestCase
from unittest.mock import Mock

from app import App
from theme import bind_editor_focus


class EditorFocus(OfflineTestCase):
    def test_clicking_an_editor_does_not_clear_stale_windows_focus(self):
        window, positive, negative = Mock(), Mock(), Mock()
        positive.cget.return_value = negative.cget.return_value = 'normal'
        window.focus_get.return_value = positive
        bind_editor_focus(window, (positive, negative))
        click = window.bind.call_args.args[1]
        click(SimpleNamespace(widget=negative))
        negative.focus_set.assert_called_once_with()
        window.focus_set.assert_not_called()
        click(SimpleNamespace(widget=positive))
        positive.focus_set.assert_called_once_with()
        window.focus_set.assert_not_called()

    def test_outside_click_releases_text_focus_without_focusing_disabled_input(self):
        window, editor, disabled = Mock(), Mock(), Mock()
        disabled.cget.return_value = 'disabled'
        window.focus_get.return_value = editor
        bind_editor_focus(window, (editor, disabled))
        click = window.bind.call_args.args[1]
        click(SimpleNamespace(widget=disabled))
        disabled.focus_set.assert_not_called()
        window.focus_set.assert_not_called()
        click(SimpleNamespace(widget=Mock()))
        window.focus_set.assert_called_once_with()

    def test_switch_prompt_hides_other_editor_and_transfers_its_focus(self):
        app = Mock()
        app.prompt_tab.get.return_value = 'Negativ'
        app.win.focus_get.return_value = app.prompt
        App.switch_prompt(app)
        app.prompt.grid_remove.assert_called_once_with()
        app.negative.grid.assert_called_once_with()
        app.negative.focus_set.assert_called_once_with()
        app.prompt_tab.get.return_value = 'Positiv'
        app.win.focus_get.return_value = app.win
        App.switch_prompt(app)
        app.negative.grid_remove.assert_called_once_with()
        app.prompt.grid.assert_called_once_with()
        app.prompt.focus_set.assert_not_called()
