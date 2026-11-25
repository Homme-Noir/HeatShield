"""Support requests slice.

Named `support_requests`, not `requests`, so it can never hide the `requests` library.
"""

from .models import SupportRequest as SupportRequest
from .routes import create_blueprint as create_blueprint
from .service import request_counts as request_counts
