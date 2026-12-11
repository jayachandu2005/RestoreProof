from pathlib import Path
import os

from flask import Flask

from app.database import close_db, init_db


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("RESTOREPROOF_SECRET_KEY", "development-only"),
        DATABASE="instance/restoreproof.db",
        PROJECT_ROOT=str(Path(app.root_path).parent),
    )
    if test_config:
        app.config.update(test_config)

    init_db(app)
    app.teardown_appcontext(close_db)

    from app.routes.dashboard import dashboard_bp
    from app.routes.applications import applications_bp
    from app.routes.backups import backups_bp
    from app.routes.recoveries import recoveries_bp
    from app.routes.monitoring import monitoring_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(applications_bp)
    app.register_blueprint(backups_bp)
    app.register_blueprint(recoveries_bp)
    app.register_blueprint(monitoring_bp)
    return app

