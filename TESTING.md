# Validation commands (run from repository root)
python -m pip install -r requirements.txt -r requirements-dev.txt
pytest -q

# To run PostgreSQL-specific concurrency coverage, point this at a dedicated,
# disposable test database (never the Render production database):
TEST_POSTGRES_URL=postgresql+psycopg://user:password@localhost:5432/nova_test pytest -q tests/test_order_service.py -k postgres

# Configure RATE_LIMIT_REDIS_URL on Render to share login throttling across workers.
# Without Redis the service keeps the backwards-compatible in-process limiter, which
# is suitable only for development or a single worker. Configured Redis failures fail closed.
