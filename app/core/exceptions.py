"""Excepciones de negocio de Atajar.

Todas heredan de HTTPException para que FastAPI las transforme automáticamente
en respuestas JSON con el código HTTP estandarizado del contrato de la API.
"""

from typing import Optional

from fastapi import HTTPException


class AtajarError(HTTPException):
    """Error base de negocio."""

    status_code = 400

    def __init__(self, detail: str, headers: Optional[dict] = None):
        super().__init__(status_code=self.status_code, detail=detail, headers=headers)


class BadRequestError(AtajarError):
    status_code = 400


class UnauthorizedError(AtajarError):
    status_code = 401

    def __init__(self, detail: str, headers: Optional[dict] = None):
        super().__init__(detail, headers or {"WWW-Authenticate": "Bearer"})


class ForbiddenError(AtajarError):
    status_code = 403


class NotFoundError(AtajarError):
    status_code = 404


class ConflictError(AtajarError):
    status_code = 409


class BadGatewayError(AtajarError):
    status_code = 502
