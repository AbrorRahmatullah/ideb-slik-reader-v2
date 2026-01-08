"""
SLIK Reader Application - Refactored Main Entry Point

This is a minimal, clean entry point for the Flask application.
All business logic has been extracted into:
- routes/: Flask blueprints for different features
- services/: Business logic and data processing
- utils/: Utility functions and helpers
- config/: Application configuration
"""

import logging
from flask import Flask
from flask_bcrypt import Bcrypt

from config.app_config import get_config
from config.database import get_db_connection
from services.task_manager import TaskManager
from routes.auth import auth_bp, bcrypt

# ============================================================================
# LOGGING SETUP
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# APPLICATION FACTORY
# ============================================================================

def create_app(config_env: str = None):
    """
    Application factory for creating Flask app.

    Args:
        config_env: Configuration environment ('development', 'production', 'testing')

    Returns:
        Configured Flask application
    """

    # Create Flask app
    app = Flask(__name__)

    # Load configuration
    config = get_config(config_env)
    app.config.from_object(config)

    # Initialize extensions
    bcrypt.init_app(app)

    # Initialize task manager (global)
    app.task_manager = TaskManager(queue_size=config.TASK_QUEUE_SIZE)

    # ========================================================================
    # REGISTER BLUEPRINTS
    # ========================================================================

    # Auth routes
    app.register_blueprint(auth_bp)

    # TODO: Register other blueprints when created
    # from routes.upload import upload_bp
    # from routes.download import download_bp
    # from routes.export import export_bp
    # from routes.user_management import user_bp
    #
    # app.register_blueprint(upload_bp)
    # app.register_blueprint(download_bp)
    # app.register_blueprint(export_bp)
    # app.register_blueprint(user_bp)

    # ========================================================================
    # ERROR HANDLERS
    # ========================================================================

    @app.errorhandler(404)
    def not_found_error(error):
        """Handle 404 errors"""
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Resource not found',
            'status': 404
        }), 404

    @app.errorhandler(500)
    def internal_error(error):
        """Handle 500 errors"""
        from flask import jsonify
        logger.error(f"Internal server error: {str(error)}")
        return jsonify({
            'success': False,
            'message': 'Internal server error',
            'status': 500
        }), 500

    # ========================================================================
    # STARTUP/SHUTDOWN EVENTS
    # ========================================================================

    @app.before_request
    def before_request():
        """Setup before each request"""
        # Add request-specific context if needed
        pass

    @app.teardown_request
    def teardown_request(error):
        """Cleanup after each request"""
        if error:
            logger.error(f"Request error: {str(error)}")

    @app.teardown_appcontext
    def teardown_db(error):
        """Close database connections"""
        if error:
            logger.error(f"App context error: {str(error)}")

    # ========================================================================
    # LOGGING INFO
    # ========================================================================

    logger.info(f"App created with config: {config.__class__.__name__}")
    logger.info(f"Task queue size: {config.TASK_QUEUE_SIZE}")
    logger.info(f"Worker threads: {config.NUM_WORKER_THREADS}")
    logger.info(f"Upload directory: {config.UPLOAD_BASE_DIR}")

    return app


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == '__main__':
    import os

    # Get configuration environment
    env = os.environ.get('FLASK_ENV', 'development')

    # Create application
    app = create_app(env)

    # Start server
    app.run(
        host="0.0.0.0",
        port=5000,
        threaded=True,
        debug=(env == 'development')
    )
