"""The real Codex backend, opt in: `draw_chat(..., backend=Codex())`. It runs `codex exec --json`
with the thread and the attached lines as the prompt, and streams the agent's message. Never the
default and never run by the tests: it sends the prompt to OpenAI under the signed-in account."""
import json
import shutil
import subprocess


class Codex:
    name = 'codex'

    def __init__(self, program=None, model=None, extra=()):
        self.program = program or shutil.which('codex')
        self.model, self.extra = model, tuple(extra)

    def command(self, prompt):
        if self.program is None:
            raise FileNotFoundError('codex is not installed (pass program= with its full path)')
        command = [self.program, 'exec', '--json', '--skip-git-repo-check', *self.extra]
        if self.model:
            command += ['--model', self.model]
        return command + [prompt]

    def reply(self, history, attached, stream):
        # posix_spawn, as CONTRIBUTING asks: a full path, close_fds=False, no cwd or session.
        process = subprocess.Popen(self.command(prompt(history, attached)), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=False,
                                   text=True, encoding='utf-8', errors='replace')
        stream.on_stop(process.terminate)
        streamed = False
        try:
            for line in process.stdout:
                text, delta = said(line)
                if delta:
                    streamed = True
                    yield text
                elif text and not streamed:
                    yield text
        finally:
            if process.poll() is None:
                process.terminate()
            code = process.wait()
        if code and not stream.stopped.is_set():
            raise RuntimeError(f'codex exited with {code}: {process.stderr.read()[-400:].strip()}')


def said(line):
    """(text, is a delta) of one `--json` event: deltas while it types, the whole message at the end.
    Both event shapes Codex has used are read; anything else is ('', False)."""
    try:
        event = json.loads(line)
    except ValueError:
        return '', False
    message = event.get('msg') if isinstance(event.get('msg'), dict) else event
    kind = message.get('type', '')
    if kind in ('agent_message_delta', 'agent_message_content_delta'):
        return message.get('delta', ''), True
    if kind == 'agent_message':
        return message.get('message', ''), False
    item = message.get('item')
    if kind == 'item.completed' and isinstance(item, dict) and item.get('type') in ('agent_message', 'assistant_message'):
        return item.get('text', ''), False
    return '', False


def prompt(history, attached):
    parts = []
    if attached is not None:
        parts.append(f'The person is looking at {attached.path} lines {attached.first}-{attached.last}:\n'
                     f'```\n{attached.text}\n```')
    for message in history:
        parts.append(f'{message["role"]}: {message["text"]}')
    parts.append('Cite code as path:line. Put replacement code for the selection in one fenced block.')
    return '\n\n'.join(parts)
