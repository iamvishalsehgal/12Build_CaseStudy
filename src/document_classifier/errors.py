class ProcessingError(Exception):
    """A controlled document retrieval or extraction failure."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code
