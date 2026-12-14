class DomainError(Exception):
    """Základní doménová výjimka nezávislá na webovém frameworku."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(DomainError):
    """Entita nebyla nalezena."""


class ValidationError(DomainError):
    """Vstupní data nebo stavový přechod porušuje byznys pravidlo."""


class ConflictError(DomainError):
    """Konflikt zdrojů (overbooking, duplicita, blokace servisem)."""


class AuthenticationError(DomainError):
    """Neplatné přihlašovací údaje nebo oprávnění."""
