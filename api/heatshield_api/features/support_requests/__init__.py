"""Support requests slice.

Named `support_requests`, not `requests`, so it can never hide the `requests` library.
"""

from .emergency import EmergencyProtocol as EmergencyProtocol
from .emergency import load_emergency_protocol as load_emergency_protocol
from .models import SupportRequest as SupportRequest
from .routes import create_blueprint as create_blueprint
from .service import request_counts as request_counts
