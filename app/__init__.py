from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text


db = SQLAlchemy()


def _ensure_post_image_columns() -> None:
    inspector = inspect(db.engine)
    if "post" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("post")}
    statements = []

    if "image_base64" not in existing_columns:
        statements.append("ALTER TABLE post ADD COLUMN image_base64 TEXT")

    if "image_mime" not in existing_columns:
        statements.append("ALTER TABLE post ADD COLUMN image_mime VARCHAR(100)")

    for statement in statements:
        db.session.execute(text(statement))

    if statements:
        db.session.commit()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-secret-change-me"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///samuh.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    from .routes import main_bp

    app.register_blueprint(main_bp)

    with app.app_context():
        db.create_all()
        _ensure_post_image_columns()

    return app
