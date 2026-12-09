"""
AI Mental Health Chatbot - Flask Application Entry Point

Run locally:
  Windows: double-click run.bat OR .\run.ps1
  Manual: python app.py

Then open http://127.0.0.1:5001/workspace
"""

import logging
import os
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

# Ensure imports work even if terminal cwd is not the project folder
PROJECT_ROOT = Path(__file__).resolve().parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.chdir(PROJECT_ROOT)
load_dotenv(PROJECT_ROOT / ".env")

try:
    from flask import Flask, g
except ImportError:
    print("\n[ERROR] Flask is not installed.\n")
    print("Fix: open a terminal IN this folder and run:")
    print("  python -m venv venv")
    print("  .\\venv\\Scripts\\activate")
    print("  pip install flask")
    print("\nOr double-click run.bat (installs dependencies automatically).\n")
    sys.exit(1)


# Application imports
from database.db import clean_stored_disclaimers, init_database
from database.sample_data import seed_sample_data

from routes.chat_routes import chat_bp
from routes.dashboard_routes import dashboard_bp
from routes.auth_routes import auth_bp

from utils.auth import load_logged_in_user

# Emotion model preload
from models.emotion_model import load_emotion_model


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


def create_app():
    """Application factory for modular Flask setup."""

    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY",
        "dev-mental-health-key"
    )

    app.config["GEMINI_API_KEY"] = os.environ.get("GEMINI_API_KEY", "")
    app.config["GOOGLE_API_KEY"] = os.environ.get("GEMINI_API_KEY", "")

    app.config["JSON_SORT_KEYS"] = False
    app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 24 * 7

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    app.config["SESSION_COOKIE_SECURE"] = (
        os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    )

    # Register blueprints
    app.register_blueprint(chat_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(auth_bp)

    @app.before_request
    def _load_user():
        load_logged_in_user()

    # Initialize database and optional sample data
    with app.app_context():

        init_database()

        removed = clean_stored_disclaimers()

        if removed:
            logger.info(
                "Cleaned disclaimer from %d saved chat replies.",
                removed
            )

        if os.environ.get("SEED_SAMPLE_DATA", "false").lower() == "true":

            count = seed_sample_data()

            if count:
                logger.info(
                    "Inserted %d sample conversations for demo.",
                    count
                )

    @app.context_processor
    def inject_globals():

        alert_count = 0

        if getattr(g, "user", None):

            try:
                from database.db import get_emergency_alerts

                alert_count = len(
                    get_emergency_alerts(
                        g.user["id"],
                        limit=20
                    )
                )

            except Exception:
                pass

        return {
            "app_name": "MindCare AI",
            "alert_count": alert_count,
            "current_user": getattr(g, "user", None),
        }

    return app


# Create Flask application
app = create_app()


if __name__ == "__main__":

    # Use port 5001 by default
    port = int(os.environ.get("PORT", 5001))

    # Debug configuration
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"

    url = f"http://127.0.0.1:{port}/workspace"

    # ==========================================
    # PRELOAD EMOTION MODEL
    # ==========================================

    logger.info("Preloading emotion detection model...")

    try:
        load_emotion_model()
        logger.info("Emotion model is ready!")

    except Exception:
        logger.exception("Emotion model preload failed.")

    # ==========================================

    logger.info("Starting MindCare AI")

    logger.info(
        "  Workspace: http://127.0.0.1:%s/workspace",
        port
    )

    logger.info(
        "  Chat:      http://127.0.0.1:%s/chat",
        port
    )

    logger.info(
        "  Dashboard: http://127.0.0.1:%s/dashboard",
        port
    )

    logger.info(
        "Keep this window open while using the app. Press Ctrl+C to stop."
    )

    if os.environ.get("OPEN_BROWSER", "true").lower() == "true":

        try:
            webbrowser.open(url)

        except Exception:
            pass

    app.run(
        host="127.0.0.1",
        port=port,
        debug=debug,
        use_reloader=False,
    )