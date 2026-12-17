from concurrent.futures import ThreadPoolExecutor


class Background:
    """The application's bounded I/O worker pool. Change max_workers for its size."""
    _pool = ThreadPoolExecutor(max_workers=16)
    did_shutdown = False

    @classmethod
    def submit_io(cls, function, *args):
        """Submit uncached I/O to the bounded, application-owned worker pool.

        The caller owns the future, cancellation and applying its result.
        """
        return cls._pool.submit(function, *args)

    @classmethod
    def shutdown(cls):
        cls._pool.shutdown(wait=True)
        cls.did_shutdown = True
