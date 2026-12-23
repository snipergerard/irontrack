class AppError(Exception):
    """Base application domain exception."""

    def __init__(self, message: str, error_code: str = "app_error") -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code


class ConflictError(AppError):
    """Raised when an operation violates a uniqueness or state constraint."""

    def __init__(self, message: str, error_code: str = "conflict") -> None:
        super().__init__(message, error_code=error_code)


class UserAlreadyExistsError(ConflictError):
    """Raised when registering an email that is already taken."""

    def __init__(self, message: str = "A user with this email already exists.") -> None:
        super().__init__(message, error_code="user_already_exists")


class AuthenticationError(AppError):
    """Base exception for authentication failures."""

    def __init__(
        self,
        message: str = "Authentication failed.",
        error_code: str = "auth_error",
    ) -> None:
        super().__init__(message, error_code=error_code)


class InvalidCredentialsError(AuthenticationError):
    """Raised when login credentials are invalid."""

    def __init__(self, message: str = "Invalid email or password.") -> None:
        super().__init__(message, error_code="invalid_credentials")


class InvalidTokenError(AuthenticationError):
    """Raised when a JWT or refresh token is invalid, expired, or revoked."""

    def __init__(self, message: str = "Invalid or expired token.") -> None:
        super().__init__(message, error_code="invalid_token")


class TokenReuseDetectedError(AuthenticationError):
    """Raised when a previously rotated or revoked refresh token is replayed."""

    def __init__(
        self,
        message: str = "Refresh token reuse detected. All active sessions have been revoked.",
    ) -> None:
        super().__init__(message, error_code="token_reuse_detected")


class InactiveUserError(AuthenticationError):
    """Raised when an inactive user attempts to authenticate or access resources."""

    def __init__(self, message: str = "User account is inactive.") -> None:
        super().__init__(message, error_code="inactive_user")


class NotFoundError(AppError):
    """Raised when a requested resource does not exist or is not visible to the user."""

    def __init__(self, message: str = "Resource not found.", error_code: str = "not_found") -> None:
        super().__init__(message, error_code=error_code)


class ForbiddenError(AppError):
    """Raised when a user is not permitted to perform an action on a resource."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        error_code: str = "forbidden",
    ) -> None:
        super().__init__(message, error_code=error_code)


class ValidationDomainError(AppError):
    """Raised when a business rule validation fails."""

    def __init__(self, message: str, error_code: str = "validation_error") -> None:
        super().__init__(message, error_code=error_code)
