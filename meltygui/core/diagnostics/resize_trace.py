"""Bounded, always-on resize diagnostics; records metadata, never view values.

Each process writes <cache_root>/resize-<pid>.log (JSON lines, two 4 MiB
backups; normally ~/.cache/meltygui, respecting XDG_CACHE_HOME).
No draw-state references are retained and logging failures cannot break a drag.
"""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import time
import traceback


def record(stage, window, event=None, error=False, **details):
    try:
        from meltygui.core.melty import Melty
        logger = logging.getLogger(f"meltygui.resize.{os.getpid()}")
        if not logger.handlers:
            from meltygui.core.runtime.paths import cache_root
            path = cache_root()
            path.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(path / f"resize-{os.getpid()}.log",
                                          maxBytes=4 * 1024 * 1024, backupCount=2)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            logger.propagate = False
        if Melty.native_surface is not None:
            app_id = Melty.native_surface.config['app_id']
        else:
            from meltygui.core.windowing.surface import Surface
            app_id = Surface.app_id
        # `window` is the native Surface the entry belongs to, or None.
        entry = dict(time=time.time(), app=app_id, frame=Melty.frame_count, stage=stage,
                     identity=id(window), name=str(getattr(window, 'title', ''))[:200])
        if event is not None:
            entry['event'] = {key: getattr(event, key, None)
                              for key in ('x', 'y', 'dx', 'dy', 'total_dx', 'total_dy')}
        if error:
            entry['traceback'] = traceback.format_exc()
        import meltygui.core.windowing.os_frame as os_frame
        entry['geometry_mode'] = os_frame._STATE['mode']
        entry['geometry_generation'] = os_frame._STATE['generation']
        entry['os_expected'] = list(os_frame._STATE['expected'])
        entry['os_unapplied'] = list(os_frame._STATE['unapplied'])
        entry.update(details)
        logger.info(json.dumps(entry, default=lambda value: f'<{type(value).__name__}>'))
    except Exception:
        # Diagnostics must never turn an otherwise valid frame into a failure.
        pass
