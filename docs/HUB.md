# Hub conversations

Create one `Hub` for the app. It uses the enrolled profile in
`~/.config/thermostat-remote` and opens one read-only stream. Keep
the same instance for every view that shares the conversation.

```python
from meltygui import Hub, os_window
from meltygui.rust import draw_chat

hub = Hub()


@os_window
def conversations():
    draw_chat(hub)
```

Select a chat or pass a single chat to `draw_chat(chat)`. Search matches
words in the title, project, computer and model. Find filters the thread
and changes. Select a file in Changes to jump to the corresponding editor.
In Files, pin a result and select another edit of that file to compare
the recorded excerpts. A multi-hunk edit can also show a single hunk.

In Thread, code and edits fill the conversation pane. Drag the divider
in a Split or Values view past the editor's minimum to resize the chat
list or Changes pane. Drag back before releasing to restore the widths.

## Read the model

Indexes are live. Look up a chat by position, its `source:id` key or a
unique title. Positions follow Hub's latest ordering. Keep a chat or
its key to follow the same conversation across a rename or reorder.
Projects with the same name on different computers remain separate.

```python
from meltygui.rust import draw_any, draw_diff, draw_editor

# Inside a view
draw_any(hub)
draw_any(hub.running.group_by('model'))

if hub.chats:
    chat = hub.chats[0]
    print(chat.computer.name, chat.project.root, chat.title)
    draw_any(chat.messages)
    draw_editor(chat.source, editable=False)
```

The first read of a transcript subscribes to its updates. The list and
transcripts start empty and wake their readers as they arrive. Inspect
`hub.status` and `chat.state` for connection, loading or truncation details.
In an ordinary script use `hub.wait()` and `chat.wait()` before indexing.
The examples below assume the selected project and chat exist.
Call `hub.close()` when the owner is done.

```python
machine = hub.computers['local']
project = machine.projects['meltygui']
running = project.chats.where(lambda chat: chat.running)
models = running.group_by('model')
results = hub.chats.find('layout')
```

`chat.messages` holds speech, `chat.work` holds activity, and `chat.turns`
groups them by turn. `chat.timeline` interleaves messages and edits.
`chat.source` is a Markdown transcript. Read these properties again to
follow an update. `chat.files[path]` holds the edits of one file in order.

## Try an edit

```python
if chat.edits:
    edit = chat.edits[0]
    draw_any(edit.after)
    draw_editor(edit.after)
    draw_diff(edit.before, edit.after)
```

After and Values share a local [Source](NATIVE_EDITOR.md). Diff follows
that buffer. Reset, or `edit.reset()`, restores the recorded result.
`edit.hunks` gives the original excerpts separately. A recorded change
can omit surrounding definitions or be truncated. Comparing two excerpts
can therefore show differences in the context they include.

Hub lists the newest 100 chats by default plus active chats and up to
three per project. Pass `Hub(limit=500)` for a longer list. The stream
has room for the list and the 23 most recently read conversations.
Reopening an evicted chat requests it again. Local experiments last for
the life of the loaded edit. Nothing sends messages, changes read marks
or writes project files.
