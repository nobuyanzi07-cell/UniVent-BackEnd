from .auth import auth_bp
from .clubs import clubs_bp
from .events import events_bp
from .featured import featured_bp
from .health import health_bp
from .saved import saved_bp
from .universities import universities_bp

ALL_BLUEPRINTS = [
    health_bp,
    featured_bp,
    auth_bp,
    clubs_bp,
    universities_bp,
    events_bp,
    saved_bp,
]