import databases
import sqlalchemy

from app.config import config

metadata = sqlalchemy.MetaData()

# Normalize the configured URL. Providers like Neon/Heroku hand out
# "postgres://" URLs, but SQLAlchemy 2.0 and the databases lib expect
# "postgresql://".
DATABASE_URL = config.DATABASE_URL or "sqlite:///./store.db"
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

is_sqlite = DATABASE_URL.startswith("sqlite")

# Sync engine — only used to create tables. psycopg2 understands "sslmode".
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = sqlalchemy.create_engine(DATABASE_URL, connect_args=connect_args)

# Async database (asyncpg). asyncpg accepts "ssl=require", not libpq's
# "sslmode=require", so translate it for managed Postgres like Neon.
async_database_url = DATABASE_URL
if not is_sqlite and "sslmode=" in async_database_url:
    async_database_url = async_database_url.replace("sslmode=", "ssl=")

database = databases.Database(
    async_database_url, force_rollback=config.DB_FORCE_ROLLBACK
)

post_table = sqlalchemy.Table(
    "post",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True),
    sqlalchemy.Column("body", sqlalchemy.String),
    sqlalchemy.Column("user_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("user.id"), nullable=False),
    sqlalchemy.Column("image_url", sqlalchemy.String, nullable=True),
)
user_table = sqlalchemy.Table(
    "user",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True),
   
    sqlalchemy.Column("email", sqlalchemy.String, unique=True),
    sqlalchemy.Column("password", sqlalchemy.String),
    sqlalchemy.Column("confirmed", sqlalchemy.Boolean, default=False),
)

comment_table = sqlalchemy.Table(
    "comment",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True),
    sqlalchemy.Column(
        "post_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("post.id"), nullable=False
    ),
    sqlalchemy.Column("body", sqlalchemy.String),
    sqlalchemy.Column("user_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("user.id"), nullable=False),
)
like_table = sqlalchemy.Table(
    "like",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True),
    sqlalchemy.Column(
        "post_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("post.id"), nullable=False
    ), 
    sqlalchemy.Column("user_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("user.id"), nullable=False),
)

# Create tables locally for SQLite. For other databases (e.g. Postgres in
# production) tables are created at startup in the app lifespan.
if is_sqlite:
    metadata.create_all(engine)
