from __future__ import annotations


class ClarifolioError(Exception):
    pass


class SchemaValidationError(ClarifolioError):
    pass


class ReleaseGateError(ClarifolioError):
    pass


class PrintBlockedError(ClarifolioError):
    pass
