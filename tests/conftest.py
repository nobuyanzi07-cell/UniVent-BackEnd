import pytest

from app import create_app
from app.constants import UNIVERSITIES
from app.extensions import db
from app.models import University


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        # Clubs and events need a University row, so every test starts with them
        for name in UNIVERSITIES:
            db.session.add(University(name=name, short_name=name[:20]))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
    

# ---- auth fixtures ----
from flask_jwt_extended import create_access_token  # noqa: E402

from app.extensions import db as _db  # noqa: E402
from app.models import User  # noqa: E402


@pytest.fixture(autouse=True)
def default_user(app):
    user = User(name="Default Tester", email="default@example.com")
    user.set_password("password123")
    _db.session.add(user)
    _db.session.commit()
    return user


@pytest.fixture()
def anon_client(app):
    """A client with no login."""
    return app.test_client()


@pytest.fixture()
def client(app, default_user):
    """Logged in as the default user, so the older tests keep working."""
    test_client = app.test_client()
    token = create_access_token(identity=str(default_user.id))
    test_client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return test_client
