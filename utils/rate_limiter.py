"""
Rate Limiting Utilities
Prevents abuse of API endpoints and upload functionality
"""

import logging
import time
from collections import defaultdict
from threading import Lock
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)


class RateLimiter:
    """Simple in-memory rate limiter (use Redis for distributed systems)"""

    def __init__(self, cleanup_interval: int = 300):
        """
        Initialize rate limiter

        Args:
            cleanup_interval: Seconds between cleanup of expired records
        """
        self.limits = defaultdict(list)  # {key: [(timestamp, count), ...]}
        self.lock = Lock()
        self.cleanup_interval = cleanup_interval
        self.last_cleanup = time.time()

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> Tuple[bool, Dict]:
        """
        Check if request is allowed under rate limit

        Args:
            key: Rate limit key (e.g., 'user_1_upload')
            max_requests: Maximum requests allowed
            window_seconds: Time window in seconds

        Returns:
            Tuple of (is_allowed, info_dict)
            info_dict contains: remaining, reset_at, retry_after
        """
        now = time.time()
        window_start = now - window_seconds

        with self.lock:
            # Cleanup old records periodically
            if now - self.last_cleanup > self.cleanup_interval:
                self._cleanup_old_records(now)
                self.last_cleanup = now

            # Get requests in current window
            requests_in_window = [
                timestamp for timestamp in self.limits[key]
                if timestamp > window_start
            ]

            info = {
                'remaining': max(0, max_requests - len(requests_in_window)),
                'reset_at': datetime.fromtimestamp(window_start + window_seconds),
                'retry_after': max(0, (window_start + window_seconds - now))
            }

            if len(requests_in_window) >= max_requests:
                logger.warning(f"⚠️ Rate limit exceeded for key: {key}")
                return False, info

            # Record this request
            self.limits[key].append(now)
            return True, info

    def _cleanup_old_records(self, current_time: float):
        """Remove records older than 24 hours"""
        cutoff_time = current_time - (24 * 3600)
        for key in list(self.limits.keys()):
            self.limits[key] = [
                timestamp for timestamp in self.limits[key]
                if timestamp > cutoff_time
            ]
            if not self.limits[key]:
                del self.limits[key]

    def reset(self, key: str):
        """Reset rate limit for a key"""
        with self.lock:
            if key in self.limits:
                del self.limits[key]

    def get_stats(self, key: str) -> Dict:
        """Get rate limit statistics for a key"""
        with self.lock:
            return {
                'key': key,
                'requests_recorded': len(self.limits.get(key, []))
            }


class UploadRateLimiter:
    """Specialized rate limiter for upload operations"""

    def __init__(self):
        self.rate_limiter = RateLimiter()
        # Default limits
        self.per_user_per_hour = 10  # 10 uploads per hour per user
        self.per_user_per_day = 50   # 50 uploads per day per user
        self.per_user_concurrent = 3  # 3 concurrent uploads per user

    def check_upload_allowed(self, user_id: str) -> Tuple[bool, Dict]:
        """
        Check if user is allowed to upload

        Returns:
            Tuple of (allowed, info_dict)
        """
        info = {
            'allowed': True,
            'reasons': [],
            'limits': {}
        }

        # Check hourly limit
        hourly_key = f"upload_hourly_{user_id}"
        allowed_hourly, hourly_info = self.rate_limiter.is_allowed(
            hourly_key, self.per_user_per_hour, 3600
        )
        info['limits']['hourly'] = hourly_info

        if not allowed_hourly:
            info['allowed'] = False
            info['reasons'].append(
                f"Hourly upload limit ({self.per_user_per_hour}) exceeded"
            )

        # Check daily limit
        daily_key = f"upload_daily_{user_id}"
        allowed_daily, daily_info = self.rate_limiter.is_allowed(
            daily_key, self.per_user_per_day, 86400
        )
        info['limits']['daily'] = daily_info

        if not allowed_daily:
            info['allowed'] = False
            info['reasons'].append(
                f"Daily upload limit ({self.per_user_per_day}) exceeded"
            )

        return info['allowed'], info

    def record_upload_start(self, user_id: str):
        """Record start of upload for concurrent limit tracking"""
        key = f"upload_concurrent_{user_id}"
        self.rate_limiter.limits[key].append(time.time())

    def record_upload_complete(self, user_id: str):
        """Record completion of upload"""
        key = f"upload_concurrent_{user_id}"
        if self.rate_limiter.limits[key]:
            self.rate_limiter.limits[key].pop(0)


class APIRateLimiter:
    """Specialized rate limiter for API endpoints"""

    def __init__(self):
        self.rate_limiter = RateLimiter()
        # Default limits
        self.per_user_per_hour = 100  # 100 API calls per hour per user
        self.per_ip_per_hour = 1000   # 1000 API calls per hour per IP
        self.per_endpoint_per_hour = 10000  # 10000 calls per hour per endpoint

    def check_api_allowed(self, user_id: Optional[str],
                        ip_address: str,
                        endpoint: str) -> Tuple[bool, Dict]:
        """
        Check if API call is allowed

        Returns:
            Tuple of (allowed, info_dict)
        """
        info = {
            'allowed': True,
            'reasons': [],
            'limits': {}
        }

        # Check user limit (if authenticated)
        if user_id:
            user_key = f"api_user_{user_id}"
            allowed_user, user_info = self.rate_limiter.is_allowed(
                user_key, self.per_user_per_hour, 3600
            )
            info['limits']['user'] = user_info

            if not allowed_user:
                info['allowed'] = False
                info['reasons'].append("User API rate limit exceeded")

        # Check IP limit
        ip_key = f"api_ip_{ip_address}"
        allowed_ip, ip_info = self.rate_limiter.is_allowed(
            ip_key, self.per_ip_per_hour, 3600
        )
        info['limits']['ip'] = ip_info

        if not allowed_ip:
            info['allowed'] = False
            info['reasons'].append("IP rate limit exceeded")

        # Check endpoint limit
        endpoint_key = f"api_endpoint_{endpoint}"
        allowed_endpoint, endpoint_info = self.rate_limiter.is_allowed(
            endpoint_key, self.per_endpoint_per_hour, 3600
        )
        info['limits']['endpoint'] = endpoint_info

        if not allowed_endpoint:
            info['allowed'] = False
            info['reasons'].append("Endpoint rate limit exceeded")

        return info['allowed'], info


# Global instances
_upload_limiter = None
_api_limiter = None


def get_upload_rate_limiter() -> UploadRateLimiter:
    """Get or create upload rate limiter"""
    global _upload_limiter
    if _upload_limiter is None:
        _upload_limiter = UploadRateLimiter()
    return _upload_limiter


def get_api_rate_limiter() -> APIRateLimiter:
    """Get or create API rate limiter"""
    global _api_limiter
    if _api_limiter is None:
        _api_limiter = APIRateLimiter()
    return _api_limiter
