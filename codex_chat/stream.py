"""One reply arriving on a worker thread. The worker appends what came and wakes its reader once
per batch; the render thread takes the batch before it draws (`take`)."""
import threading


class Stream:
    def __init__(self, backend, history, attached, wake=None):
        self.backend, self.history, self.attached = backend, history, attached
        self.wake = wake or (lambda: None)
        self.lock = threading.Lock()
        self.pending = []
        self.done = False
        self.error = None
        self.exit = None                # a process's exit code (runner.py)
        self.target = None              # the lines a reply's code block is for, when not the attached ones
        self.stopped = threading.Event()
        self.hooks = []                 # called by `stop`, on the thread that stops (a backend's process kill)
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self.run, name='codex_chat reply', daemon=True)
        self.thread.start()
        return self

    def run(self):
        """The worker's loop; tests call it directly."""
        try:
            for piece in self.backend.reply(self.history, self.attached, self):
                if self.stopped.is_set():
                    break
                with self.lock:
                    first = not self.pending
                    self.pending.append(piece)
                if first:
                    self.wake()
        except Exception as error:
            self.error = f'{type(error).__name__}: {error}'
        finally:
            self.done = True
            self.wake()

    def take(self):
        """What came since the last take ('' when nothing). Render thread."""
        with self.lock:
            text = ''.join(self.pending)
            self.pending.clear()
        return text

    def on_stop(self, hook):
        self.hooks.append(hook)
        if self.stopped.is_set():
            hook()

    def stop(self):
        """End the reply: the worker leaves at its next piece and the backend's hooks run."""
        if self.stopped.is_set():
            return
        self.stopped.set()
        for hook in self.hooks:
            hook()
