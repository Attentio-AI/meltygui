"""The Codex chat of the coding workspace: `draw_chat(thread, context=, on_open=, on_apply=)`.
The default backend is the offline `Local` responder; `codex_chat.codex.Codex` is the real one, opt in."""
from codex_chat.chat_view import draw_chat
from codex_chat.context import Attached, replace_lines
from codex_chat.local import Local

__all__ = ['draw_chat', 'Attached', 'Local', 'replace_lines']
