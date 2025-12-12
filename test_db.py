from sqlalchemy import create_engine, text
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

with engine.connect() as conn:
    print(conn.execute(text("SELECT 1")).scalar())

