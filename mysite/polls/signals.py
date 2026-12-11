import logging

from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver

security_logger = logging.getLogger("security")


# FLAW 5: Security Logging and Monitoring Failures
@receiver(user_login_failed)
def log_failed_login(sender, credentials, request, **kwargs):
    username = credentials.get("username", "")
    ip_address = (
        request.META.get("REMOTE_ADDR", "unknown") if request else "unknown"
    )
    # security_logger.warning(
    #    "Failed login attempt: username=%s ip=%s",
    #    username,
    #    ip_address,
    # )
