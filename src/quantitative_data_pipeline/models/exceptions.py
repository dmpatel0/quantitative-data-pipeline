class EndOfStream(Exception):
    """Raised by a data source when it has no more events to emit.

    `reason` says why the stream ended, e.g. "file_exhausted" or
    "duration_limit_exceeded".
    """

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
