"""
Security Utilities and Decorators
Authentication, authorization, and security token management
"""

import os
import logging
import secrets
import string
import hashlib
import hmac
from functools import wraps
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple

from flask import session, abort, request, jsonify

logger = logging.getLogger(__name__)


class SecurityTokenManager:
    """Manages secure tokens for sensitive operations"""

    def __init__(self, secret_key: str, token_lifetime: int = 3600):
        """
        Initialize token manager

        Args:
            secret_key: Secret key for token signing
            token_lifetime: Token lifetime in seconds (default 1 hour)
        """
        self.secret_key = secret_key
        self.token_lifetime = token_lifetime
        self.tokens = {}  # In-memory token store (use Redis in production)

    def generate_token(self, data: Dict) -> str:
        """
        Generate a secure token

        Args:
            data: Data to encode in token

        Returns:
            Secure token string
        """
        token = secrets.token_urlsafe(32)
        timestamp = datetime.now()
        expiry = timestamp + timedelta(seconds=self.token_lifetime)

        # Store token with metadata
        self.tokens[token] = {
            'data': data,
            'created_at': timestamp,
            'expiry': expiry,
            'used': False
        }

        logger.debug(f"Generated token for operation: {data.get('operation', 'unknown')}")
        return token

    def validate_token(self, token: str, consume: bool = True) -> Optional[Dict]:
        """
        Validate and retrieve token data

        Args:
            token: Token to validate
            consume: Whether to mark token as used (one-time use)

        Returns:
            Token data if valid, None otherwise
        """
        if token not in self.tokens:
            logger.warning(f"Invalid token attempt")
            return None

        token_data = self.tokens[token]

        # Check expiry
        if datetime.now() > token_data['expiry']:
            del self.tokens[token]
            logger.warning(f"Token expired")
            return None

        # Check if already used (if one-time use required)
        if token_data['used'] and consume:
            logger.warning(f"Token reuse attempt")
            return None

        if consume:
            token_data['used'] = True

        return token_data['data']

    def revoke_token(self, token: str):
        """Revoke a token"""
        if token in self.tokens:
            del self.tokens[token]
            logger.debug(f"Token revoked")

    def cleanup_expired_tokens(self):
        """Remove expired tokens"""
        expired = [
            token for token, data in self.tokens.items()
            if datetime.now() > data['expiry']
        ]
        for token in expired:
            del self.tokens[token]
        if expired:
            logger.debug(f"Cleaned up {len(expired)} expired tokens")


class PasswordValidator:
    """Password validation and strength checking"""

    def __init__(self, min_length: int = 8,
                 require_uppercase: bool = True,
                 require_lowercase: bool = True,
                 require_digits: bool = True,
                 require_special: bool = True,
                 special_chars: str = "!@#$%^&*()_+-=[]{}|;:,.<>?"):
        """
        Initialize password validator

        Args:
            min_length: Minimum password length
            require_uppercase: Require uppercase letters
            require_lowercase: Require lowercase letters
            require_digits: Require digits
            require_special: Require special characters
            special_chars: Allowed special characters
        """
        self.min_length = min_length
        self.require_uppercase = require_uppercase
        self.require_lowercase = require_lowercase
        self.require_digits = require_digits
        self.require_special = require_special
        self.special_chars = special_chars

    def validate(self, password: str) -> Tuple[bool, str]:
        """
        Validate password strength

        Args:
            password: Password to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not password:
            return False, "Password cannot be empty"

        if len(password) < self.min_length:
            return False, f"Password must be at least {self.min_length} characters long"

        if self.require_uppercase and not any(c.isupper() for c in password):
            return False, "Password must contain at least one uppercase letter"

        if self.require_lowercase and not any(c.islower() for c in password):
            return False, "Password must contain at least one lowercase letter"

        if self.require_digits and not any(c.isdigit() for c in password):
            return False, "Password must contain at least one digit"

        if self.require_special:
            if not any(c in self.special_chars for c in password):
                return False, f"Password must contain at least one special character: {self.special_chars}"

        return True, ""

    def get_strength_score(self, password: str) -> int:
        """
        Calculate password strength score (0-100)

        Args:
            password: Password to evaluate

        Returns:
            Strength score
        """
        score = 0

        # Length scoring
        if len(password) >= 8:
            score += 20
        if len(password) >= 12:
            score += 10
        if len(password) >= 16:
            score += 10

        # Character variety scoring
        if any(c.isupper() for c in password):
            score += 15
        if any(c.islower() for c in password):
            score += 15
        if any(c.isdigit() for c in password):
            score += 15
        if any(c in self.special_chars for c in password):
            score += 15

        return min(score, 100)


def login_required(f):
    """Decorator to require login for view function"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            if request.is_json or request.accept_mimetypes.get('application/json'):
                return jsonify({'error': 'Authentication required'}), 401
            abort(401)
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            abort(401)
        # Check admin role (assumes role stored in session)
        if session.get('role') != 'admin':
            if request.is_json or request.accept_mimetypes.get('application/json'):
                return jsonify({'error': 'Admin privileges required'}), 403
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def token_required(f):
    """Decorator to require valid security token"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.args.get('token') or request.form.get('token')

        if not token:
            abort(400)

        # Token validation would happen here
        # This is a placeholder - implement with actual TokenManager

        return f(*args, **kwargs)
    return decorated_function


def rate_limit_check(limit_key: str, max_requests: int, window_seconds: int):
    """
    Decorator for rate limiting

    Args:
        limit_key: Key for rate limit (e.g., 'user_1_upload')
        max_requests: Maximum requests allowed
        window_seconds: Time window in seconds
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Rate limiting logic would go here
            # This is a placeholder - implement with Redis or similar
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def sanitize_input(input_str: str, max_length: int = 255) -> str:
    """
    Sanitize user input

    Args:
        input_str: Input string to sanitize
        max_length: Maximum allowed length

    Returns:
        Sanitized string
    """
    if not isinstance(input_str, str):
        return ""

    # Strip whitespace
    sanitized = input_str.strip()

    # Limit length
    sanitized = sanitized[:max_length]

    # Remove null bytes
    sanitized = sanitized.replace('\x00', '')

    return sanitized


def generate_secure_random_string(length: int = 32) -> str:
    """Generate a cryptographically secure random string"""
    return secrets.token_urlsafe(length)


def hash_data(data: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """
    Hash data using HMAC-SHA256

    Args:
        data: Data to hash
        salt: Optional salt (generated if not provided)

    Returns:
        Tuple of (hash, salt)
    """
    if salt is None:
        salt = secrets.token_hex(16)

    hash_obj = hashlib.pbkdf2_hmac(
        'sha256',
        data.encode('utf-8'),
        salt.encode('utf-8'),
        100000  # iterations
    )

    return hash_obj.hex(), salt


def verify_hash(data: str, stored_hash: str, salt: str) -> bool:
    """Verify data against stored hash"""
    hash_obj, _ = hash_data(data, salt)
    return hmac.compare_digest(hash_obj, stored_hash)


def add_security_headers(response):
    """Add security headers to response"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'"
    return response
