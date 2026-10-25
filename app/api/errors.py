"""The API's error: an HTTP status and a German message for the website (plus extra fields)."""


class ApiError(Exception):
    def __init__(self, status: int, message: str, **extra):
        self.status = status
        self.message = message
        self.extra = extra
