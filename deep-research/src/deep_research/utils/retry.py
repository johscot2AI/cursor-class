"""
Retry utilities for Deep Research.

This module provides retry mechanisms with exponential backoff for handling
transient failures in API calls and other operations.
"""

import asyncio
import logging
import time
from functools import wraps
from typing import Any, Callable, Optional, Union, List, Type
import random  # nosec B404 - Only used for non-security-critical jitter
import secrets

from ..utils.logging_config import get_logger

logger = get_logger(__name__)


class AsyncRetryError(Exception):
    """Exception raised when all retry attempts are exhausted."""

    def __init__(self, message: str, last_exception: Exception, attempt_count: int):
        super().__init__(message)
        self.last_exception = last_exception
        self.attempt_count = attempt_count


def retry_with_backoff(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    exceptions: Union[Type[Exception], List[Type[Exception]]] = Exception,
    on_retry: Optional[Callable[[Exception, int], None]] = None,
):
    """
    Decorator for retrying async functions with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        base_delay: Base delay in seconds between retries
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: Whether to add random jitter to delays
        exceptions: Exception types to retry on
        on_retry: Callback function called on each retry attempt

    Returns:
        Decorated function with retry logic
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            if not isinstance(exceptions, (list, tuple)):
                retry_exceptions = (exceptions,)
            else:
                retry_exceptions = tuple(exceptions)

            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)

                except retry_exceptions as e:
                    last_exception = e

                    if attempt == max_attempts - 1:
                        # Last attempt failed, raise AsyncRetryError
                        error_msg = f"Function {func.__name__} failed after {max_attempts} attempts"
                        logger.error(
                            error_msg,
                            function=func.__name__,
                            attempts=max_attempts,
                            last_error=str(e),
                            error_type=type(e).__name__,
                        )
                        raise AsyncRetryError(error_msg, e, max_attempts)

                    # Calculate delay for next attempt
                    delay = min(base_delay * (exponential_base**attempt), max_delay)

                    # Add jitter if enabled
                    if jitter:
                        delay = delay * (0.5 + secrets.SystemRandom().random() * 0.5)

                    # Log retry attempt
                    logger.warning(
                        f"Retry attempt {attempt + 1}/{max_attempts} for {func.__name__}",
                        function=func.__name__,
                        attempt=attempt + 1,
                        max_attempts=max_attempts,
                        delay=delay,
                        error=str(e),
                        error_type=type(e).__name__,
                    )

                    # Call retry callback if provided
                    if on_retry:
                        try:
                            on_retry(e, attempt + 1)
                        except Exception as callback_error:
                            logger.error(
                                "Error in retry callback",
                                callback_error=str(callback_error),
                                function=func.__name__,
                                attempt=attempt + 1,
                            )

                    # Wait before next attempt
                    await asyncio.sleep(delay)

                except Exception as e:
                    # Non-retryable exception, re-raise immediately
                    logger.error(
                        f"Non-retryable error in {func.__name__}",
                        function=func.__name__,
                        error=str(e),
                        error_type=type(e).__name__,
                    )
                    raise

            # This should never be reached, but just in case
            if last_exception:
                raise AsyncRetryError(
                    f"Unexpected error in retry logic for {func.__name__}",
                    last_exception,
                    max_attempts,
                )

        return wrapper

    return decorator


def sync_retry_with_backoff(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    exceptions: Union[Type[Exception], List[Type[Exception]]] = Exception,
    on_retry: Optional[Callable[[Exception, int], None]] = None,
):
    """
    Decorator for retrying synchronous functions with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        base_delay: Base delay in seconds between retries
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: Whether to add random jitter to delays
        exceptions: Exception types to retry on
        on_retry: Callback function called on each retry attempt

    Returns:
        Decorated function with retry logic
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            if not isinstance(exceptions, (list, tuple)):
                retry_exceptions = (exceptions,)
            else:
                retry_exceptions = tuple(exceptions)

            last_exception = None

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)

                except retry_exceptions as e:
                    last_exception = e

                    if attempt == max_attempts - 1:
                        # Last attempt failed, raise AsyncRetryError
                        error_msg = f"Function {func.__name__} failed after {max_attempts} attempts"
                        logger.error(
                            error_msg,
                            function=func.__name__,
                            attempts=max_attempts,
                            last_error=str(e),
                            error_type=type(e).__name__,
                        )
                        raise AsyncRetryError(error_msg, e, max_attempts)

                    # Calculate delay for next attempt
                    delay = min(base_delay * (exponential_base**attempt), max_delay)

                    # Add jitter if enabled
                    if jitter:
                        delay = delay * (0.5 + secrets.SystemRandom().random() * 0.5)

                    # Log retry attempt
                    logger.warning(
                        f"Retry attempt {attempt + 1}/{max_attempts} for {func.__name__}",
                        function=func.__name__,
                        attempt=attempt + 1,
                        max_attempts=max_attempts,
                        delay=delay,
                        error=str(e),
                        error_type=type(e).__name__,
                    )

                    # Call retry callback if provided
                    if on_retry:
                        try:
                            on_retry(e, attempt + 1)
                        except Exception as callback_error:
                            logger.error(
                                "Error in retry callback",
                                callback_error=str(callback_error),
                                function=func.__name__,
                                attempt=attempt + 1,
                            )

                    # Wait before next attempt
                    time.sleep(delay)

                except Exception as e:
                    # Non-retryable exception, re-raise immediately
                    logger.error(
                        f"Non-retryable error in {func.__name__}",
                        function=func.__name__,
                        error=str(e),
                        error_type=type(e).__name__,
                    )
                    raise

            # This should never be reached, but just in case
            if last_exception:
                raise AsyncRetryError(
                    f"Unexpected error in retry logic for {func.__name__}",
                    last_exception,
                    max_attempts,
                )

        return wrapper

    return decorator


class RetryConfig:
    """Configuration class for retry behavior."""

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
        exceptions: Union[Type[Exception], List[Type[Exception]]] = Exception,
    ):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        self.exceptions = exceptions

    def create_async_decorator(
        self, on_retry: Optional[Callable[[Exception, int], None]] = None
    ):
        """Create an async retry decorator with this configuration."""
        return retry_with_backoff(
            max_attempts=self.max_attempts,
            base_delay=self.base_delay,
            max_delay=self.max_delay,
            exponential_base=self.exponential_base,
            jitter=self.jitter,
            exceptions=self.exceptions,
            on_retry=on_retry,
        )

    def create_sync_decorator(
        self, on_retry: Optional[Callable[[Exception, int], None]] = None
    ):
        """Create a sync retry decorator with this configuration."""
        return sync_retry_with_backoff(
            max_attempts=self.max_attempts,
            base_delay=self.base_delay,
            max_delay=self.max_delay,
            exponential_base=self.exponential_base,
            jitter=self.jitter,
            exceptions=self.exceptions,
            on_retry=on_retry,
        )


# Predefined retry configurations for common use cases
API_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=1.0,
    max_delay=30.0,
    exponential_base=2.0,
    jitter=True,
    exceptions=[ConnectionError, TimeoutError, OSError],
)

FAST_RETRY_CONFIG = RetryConfig(
    max_attempts=5,
    base_delay=0.1,
    max_delay=2.0,
    exponential_base=1.5,
    jitter=True,
)

SLOW_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=5.0,
    max_delay=120.0,
    exponential_base=2.0,
    jitter=True,
)


# Convenience decorators using predefined configurations
api_retry = API_RETRY_CONFIG.create_async_decorator()
fast_retry = FAST_RETRY_CONFIG.create_async_decorator()
slow_retry = SLOW_RETRY_CONFIG.create_async_decorator()

sync_api_retry = API_RETRY_CONFIG.create_sync_decorator()
sync_fast_retry = FAST_RETRY_CONFIG.create_sync_decorator()
sync_slow_retry = SLOW_RETRY_CONFIG.create_sync_decorator()
