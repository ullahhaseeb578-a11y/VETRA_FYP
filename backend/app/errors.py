"""Structured domain error for clean, non-leaking REST responses (FR-02, FR-05, FR-07, SEC-05)."""


class VetraAPIError(Exception):
    """Application exception carrying an HTTP status, stable error code, and workflow stage."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        error_code: str,
        stage: str,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.error_code = error_code
        self.stage = stage
