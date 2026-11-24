"""Support requests slice. To be built in the sprints: US04a (create, update), US05a (filters).

Named `support_requests`, not `requests`, so it can never hide the `requests` library.
"""

from .models import SupportRequest as SupportRequest
from .routes import create_blueprint as create_blueprint
