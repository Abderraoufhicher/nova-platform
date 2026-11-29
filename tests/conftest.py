import os

# Settings are loaded when app modules are imported; tests use an isolated key and DB.
os.environ.setdefault("SECRET_KEY", "test-only-random-secret-0123456789-abcdefgh")
os.environ.setdefault("DATABASE_URL", "sqlite:///./nova-test-app.db")
