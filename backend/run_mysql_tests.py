"""Run the suite using the dedicated test database provisioned by setup_mysql.py."""
import os

import pytest
from sqlalchemy.engine import make_url

from app.core.config import settings


if __name__ == "__main__":
    url = make_url(settings.DATABASE_URL)
    if url.get_backend_name() != "mysql":
        raise SystemExit("Configure a MySQL DATABASE_URL in backend/.env.")
    os.environ["CAMPUSERP_TEST_DATABASE_URL"] = url.set(database="campus_erp_test").render_as_string(hide_password=False)
    raise SystemExit(pytest.main(["-q"]))
