
from sqlalchemy import text

from backend.app.database.database import engine

def test_database_connection():
    print("Testing database connection...", engine)
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT 1")
        )

        assert result.scalar() == 1
