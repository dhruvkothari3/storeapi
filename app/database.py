from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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

# Sync engine — only used to create tables. psycopg2 understands the full
# libpq query string (sslmode, channel_binding, ...).
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = sqlalchemy.create_engine(DATABASE_URL, connect_args=connect_args)

# Async database (asyncpg). asyncpg does not understand libpq query params
# such as "sslmode"/"channel_binding"; strip them and pass SSL separately.
database_options = {"force_rollback": config.DB_FORCE_ROLLBACK}
async_database_url = DATABASE_URL
if not is_sqlite:
    parts = urlsplit(DATABASE_URL)
    query = dict(parse_qsl(parts.query))
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    async_database_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )
    if sslmode and sslmode != "disable":
        database_options["ssl"] = sslmode  # e.g. "require"

database = databases.Database(async_database_url, **database_options)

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
