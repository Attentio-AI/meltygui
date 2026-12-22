"""One read-only Hub stream. Reopen with retained tags when the set of readers changes."""
import http.client
import json
from typing import NamedTuple
from pathlib import Path
import socket
import ssl
import threading
from urllib.parse import urlencode, urlsplit
import weakref

from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_readers import Readers


def _connect(config):
    url = urlsplit((config / 'url').read_text().strip())
    if url.scheme == 'http':
        return http.client.HTTPConnection(url.hostname, url.port, timeout=24)
    if url.scheme != 'https':
        raise ValueError('Unsupported Hub address')
    context = ssl.create_default_context(cafile=config / 'ca.crt')
    context.load_cert_chain(config / 'device.pem', config / 'device-key.pem')
    return http.client.HTTPSConnection(url.hostname, url.port, context=context, timeout=24)


class _Snapshot(NamedTuple):
    version: int
    status: str
    data: dict


class Feed:
    def __init__(self, limit, config=None):
        self.config = config or Path.home() / '.config' / 'thermostat-remote'
        self.listing = f'/api/chat?limit={limit}&active=1&per=3'
        self.watchers = {self.listing: 1}
        self.tags = {}
        self.readers = Readers()
        self.latest = _Snapshot(0, 'Connecting…', {})
        self._frames = weakref.WeakKeyDictionary()
        self.lock = threading.RLock()
        self.changed = threading.Event()
        self.closed = False
        self.sock = None

    def start(self, transcript):
        self.transcript = transcript
        threading.Thread(target=self._follow, name='Hub index', daemon=True).start()

    def read(self):
        """Pin the same keys, values and status from the first view read through the frame."""
        window = _window.get()
        if window is None:
            return self.latest
        self.readers.note()
        cache = window.cache
        frame = self._frames.get(cache)
        if frame is None or frame[0] != cache.since:
            self._frames[cache] = frame = cache.since, self.latest, set()
        _, snapshot, deferred = frame
        # A view first read after another view got the wake must see the update next frame too.
        if snapshot is not self.latest and cache.stack and cache.current not in deferred:
            deferred.add(cache.current)
            cache.wake_next(cache.current)
        return snapshot

    def watch(self, owner, path):
        with self.lock:
            self.watchers[path] = self.watchers.get(path, 0) + 1
            release = weakref.finalize(owner, self._release, path)
            if self.watchers[path] == 1:
                self._restart()
            return release

    def _release(self, path):
        with self.lock:
            self.watchers[path] -= 1
            if not self.watchers[path]:
                del self.watchers[path]
                self._publish(self.latest.status, path)
                self.tags.pop(path, None)
                self._restart()

    def close(self):
        with self.lock:
            self.closed = True
            self._restart()

    def _restart(self):
        self.changed.set()
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _publish(self, status='', path=None, data=None):
        with self.lock:
            previous = self.latest
            if status == previous.status and (path is None or previous.data.get(path) == data):
                return
            topics = previous.data.copy()
            if path is not None:
                if data is None:
                    topics.pop(path, None)
                else:
                    topics[path] = data
            self.latest = _Snapshot(previous.version + 1, status, topics)
        if self.readers.found and not self.closed:
            self.readers.wake()

    def _follow(self):
        delay = 1
        while not self.closed:
            with self.lock:
                if self.closed:
                    return
                self.changed.clear()
                topics = {p: self.tags.get(p, '') for p in list(self.watchers)[:24]}
                for path in self.watchers.keys() - topics.keys():
                    self._publish(self.latest.status, path, {'error': 'Close another chat to load this one'})
            try:
                self._stream(topics)
            except (OSError, ValueError, http.client.HTTPException) as error:
                if self.changed.is_set():
                    continue
                if isinstance(error, FileNotFoundError):
                    self._publish('Missing thermostat-remote configuration')
                    return
                self._publish(f'Offline ({type(error).__name__})  Retrying…')
                self.changed.wait(delay)
                delay = min(delay * 2, 32)

    def _stream(self, topics):
        connection = _connect(self.config)
        try:
            connection.connect()
            with self.lock:
                if self.changed.is_set():
                    return
                self.sock = connection.sock
            connection.request('GET', '/api/live?' + urlencode({'topics': json.dumps(topics)}))
            with connection.getresponse() as reply:
                if reply.status != 200:
                    self._publish(f'Hub returned HTTP {reply.status}')
                    self.changed.wait()
                    return
                while not self.changed.is_set():
                    line = reply.readline()
                    if not line:
                        raise ConnectionError()
                    path, _, body = line.partition(b'\t')
                    path, data = path.decode(), json.loads(body)
                    if not path:
                        if 'beat' in data:
                            self.sock.settimeout(2 * data['beat'] + 2)
                        continue
                    if 'tag' in data and path != self.listing and not data.get('unchanged') and 'error' not in data:
                        data = {'tag': data['tag'], **self.transcript(data)}
                    with self.lock:
                        if self.changed.is_set() or path not in topics:
                            return
                        if data.get('unchanged'):
                            self._publish()
                        elif 'error' in data:
                            self.tags.pop(path, None)
                            self._publish('', path, {'error': f"Hub request failed ({data.get('status', 'unknown')})"})
                        elif 'tag' in data:
                            self.tags[path] = data['tag']
                            self._publish('', path, data)
        finally:
            self.sock = None
            connection.close()
