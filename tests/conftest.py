import os

# Tests must never inherit a production or developer database URL.
os.environ["SECRET_KEY"] = (
    "test-only-random-secret-0123456789-abcdefgh"
)
os.environ["DATABASE_URL"] = "sqlite:///./nova-test-app.db"

# PostgreSQL integration tests require an explicit opt-in.
# Without it, a previously exported database URL is ignored.
if os.environ.get("NOVA_ENABLE_POSTGRES_TESTS") != "1":
    os.environ.pop("TEST_POSTGRES_URL", None)
