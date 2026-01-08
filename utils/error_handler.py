"""
Error Handling and User-Friendly Error Messages
Centralized error handling with appropriate logging and user feedback
"""

import logging
import traceback
from typing import Dict, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class ErrorType(Enum):
    """Error type classification"""
    VALIDATION_ERROR = "validation_error"
    DATABASE_ERROR = "database_error"
    FILE_ERROR = "file_error"
    AUTHENTICATION_ERROR = "authentication_error"
    AUTHORIZATION_ERROR = "authorization_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    SERVER_ERROR = "server_error"
    NOT_FOUND_ERROR = "not_found_error"
    CONFLICT_ERROR = "conflict_error"


class AppError(Exception):
    """Base application error"""

    def __init__(self, message: str, error_type: ErrorType = ErrorType.SERVER_ERROR,
                 status_code: int = 500, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        """
        Initialize application error

        Args:
            message: Internal error message (logged)
            error_type: Type of error
            status_code: HTTP status code
            details: Additional error details
            user_message: User-friendly error message (if None, generic message shown)
        """
        self.message = message
        self.error_type = error_type
        self.status_code = status_code
        self.details = details or {}
        self.user_message = user_message or self._get_default_user_message()

        super().__init__(self.message)

    def _get_default_user_message(self) -> str:
        """Get user-friendly message based on error type"""
        messages = {
            ErrorType.VALIDATION_ERROR: "The provided data is invalid. Please check your input and try again.",
            ErrorType.DATABASE_ERROR: "A database error occurred. Please try again later.",
            ErrorType.FILE_ERROR: "There was an error processing the file. Please ensure it is in the correct format.",
            ErrorType.AUTHENTICATION_ERROR: "Authentication failed. Please log in again.",
            ErrorType.AUTHORIZATION_ERROR: "You do not have permission to perform this action.",
            ErrorType.RATE_LIMIT_ERROR: "Too many requests. Please try again later.",
            ErrorType.SERVER_ERROR: "An unexpected error occurred. Please try again later.",
            ErrorType.NOT_FOUND_ERROR: "The requested resource was not found.",
            ErrorType.CONFLICT_ERROR: "A conflict occurred. The resource may have been modified by another user.",
        }
        return messages.get(self.error_type, "An error occurred. Please try again later.")

    def to_dict(self) -> Dict:
        """Convert error to dictionary for JSON response"""
        return {
            'error': self.error_type.value,
            'message': self.user_message,
            'status': self.status_code,
            'details': self.details if logger.level <= logging.DEBUG else {}
        }


class ValidationError(AppError):
    """Validation error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.VALIDATION_ERROR,
            status_code=400,
            details=details,
            user_message=user_message or "Validation failed. Please check your input."
        )


class DatabaseError(AppError):
    """Database operation error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.DATABASE_ERROR,
            status_code=500,
            details=details,
            user_message=user_message or "A database error occurred."
        )


class FileError(AppError):
    """File processing error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.FILE_ERROR,
            status_code=400,
            details=details,
            user_message=user_message or "File processing failed."
        )


class AuthenticationError(AppError):
    """Authentication error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.AUTHENTICATION_ERROR,
            status_code=401,
            details=details,
            user_message=user_message or "Authentication failed."
        )


class AuthorizationError(AppError):
    """Authorization error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.AUTHORIZATION_ERROR,
            status_code=403,
            details=details,
            user_message=user_message or "You do not have permission."
        )


class RateLimitError(AppError):
    """Rate limit exceeded error"""

    def __init__(self, message: str, retry_after: int = 60,
                 details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.RATE_LIMIT_ERROR,
            status_code=429,
            details={'retry_after': retry_after, **(details or {})},
            user_message=user_message or f"Too many requests. Please try again in {retry_after} seconds."
        )


class NotFoundError(AppError):
    """Resource not found error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.NOT_FOUND_ERROR,
            status_code=404,
            details=details,
            user_message=user_message or "The requested resource was not found."
        )


class ConflictError(AppError):
    """Resource conflict error"""

    def __init__(self, message: str, details: Optional[Dict] = None,
                 user_message: Optional[str] = None):
        super().__init__(
            message=message,
            error_type=ErrorType.CONFLICT_ERROR,
            status_code=409,
            details=details,
            user_message=user_message or "A conflict occurred."
        )


class ErrorHandler:
    """Centralized error handler"""

    @staticmethod
    def handle_exception(exception: Exception, context: Optional[Dict] = None) -> Tuple[Dict, int]:
        """
        Handle any exception and return appropriate response

        Args:
            exception: The exception to handle
            context: Additional context information

        Returns:
            Tuple of (response_dict, status_code)
        """
        context = context or {}

        # Log the full exception
        logger.error(f"Exception occurred: {type(exception).__name__}")
        logger.error(f"Message: {str(exception)}")
        logger.error(f"Context: {context}")
        logger.error(f"Traceback: {traceback.format_exc()}")

        # Handle known AppError types
        if isinstance(exception, AppError):
            return exception.to_dict(), exception.status_code

        # Handle database errors
        if 'database' in str(type(exception)).lower() or 'sql' in str(type(exception)).lower():
            error = DatabaseError(
                message=str(exception),
                details=context,
                user_message="A database error occurred. Please try again later."
            )
            return error.to_dict(), error.status_code

        # Handle file errors
        if 'file' in str(type(exception)).lower() or 'io' in str(type(exception)).lower():
            error = FileError(
                message=str(exception),
                details=context,
                user_message="A file error occurred. Please check your file and try again."
            )
            return error.to_dict(), error.status_code

        # Default to generic server error
        error = AppError(
            message=str(exception),
            error_type=ErrorType.SERVER_ERROR,
            status_code=500,
            details=context,
            user_message="An unexpected error occurred. Please try again later."
        )
        return error.to_dict(), error.status_code

    @staticmethod
    def log_operation(operation: str, success: bool, details: Optional[Dict] = None):
        """
        Log an operation result

        Args:
            operation: Operation name
            success: Whether operation succeeded
            details: Additional details
        """
        details = details or {}
        status = "✅ Success" if success else "❌ Failed"
        logger.info(f"{status}: {operation} - {details}")

    @staticmethod
    def log_validation_error(field: str, issue: str):
        """Log validation error"""
        logger.warning(f"Validation error - Field: {field}, Issue: {issue}")

    @staticmethod
    def log_security_event(event_type: str, severity: str, details: Optional[Dict] = None):
        """
        Log security event

        Args:
            event_type: Type of security event
            severity: Severity level (INFO, WARNING, CRITICAL)
            details: Event details
        """
        details = details or {}
        if severity == "CRITICAL":
            logger.critical(f"🔒 Security Event: {event_type} - {details}")
        elif severity == "WARNING":
            logger.warning(f"⚠️ Security Event: {event_type} - {details}")
        else:
            logger.info(f"ℹ️ Security Event: {event_type} - {details}")


def create_error_response(error_type: ErrorType, user_message: str,
                         status_code: int, details: Optional[Dict] = None) -> Tuple[Dict, int]:
    """
    Create standardized error response

    Args:
        error_type: Type of error
        user_message: Message to show user
        status_code: HTTP status code
        details: Additional details

    Returns:
        Tuple of (response_dict, status_code)
    """
    return {
        'error': error_type.value,
        'message': user_message,
        'status': status_code,
        'details': details or {}
    }, status_code


def format_validation_errors(errors: Dict[str, str]) -> str:
    """
    Format validation errors for display

    Args:
        errors: Dictionary of field -> error message

    Returns:
        Formatted error string
    """
    error_list = [f"• {field}: {message}" for field, message in errors.items()]
    return "Validation failed:\n" + "\n".join(error_list)
