"""
Authentication routes for SLIK Reader application.

Handles:
- User login
- User logout
- Session management
"""

from flask import Blueprint, request, render_template, redirect, url_for, flash, session
from flask_bcrypt import Bcrypt
from config.database import get_db_connection
from utils.validators import PasswordValidator, EmailValidator
import logging

# Create blueprint
auth_bp = Blueprint('auth', __name__, url_prefix='')

# Initialize bcrypt
bcrypt = Bcrypt()

# Setup logging
logger = logging.getLogger(__name__)


@auth_bp.route('/', methods=['GET', 'POST'])
def login():
    """
    Login route for user authentication.

    GET: Displays login form
    POST: Processes login credentials
    """
    if request.method == 'GET':
        session.clear()  # Clear old session
        session['data_available'] = False
        return render_template('login.html')

    elif request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash("Username and password required.", 'error')
            return redirect(url_for('auth.login'))

        conn = None
        try:
            # Get database connection
            conn = get_db_connection()
            cursor = conn.cursor()

            # Query user
            cursor.execute(
                """
                SELECT password_hash, role_access, fullname, report_access
                FROM users
                WHERE username = ?
                """,
                (username,)
            )
            user = cursor.fetchone()

            # Verify credentials
            if user and bcrypt.check_password_hash(user[0], password):
                # Login successful
                password_hash, role_access, fullname, report_access = user

                # Store in session
                session.permanent = True
                session['username'] = username
                session['fullname'] = fullname
                session['role_access'] = role_access
                session['report_access'] = report_access
                session['upload_done'] = True

                logger.info(f"User '{username}' logged in (report_access={report_access})")

                # Redirect based on access level
                if report_access == 0:
                    return redirect(url_for('upload.upload_big_size_file'))
                elif report_access == 1:
                    return redirect(url_for('daftar_fasilitas_debitur_page'))
                else:
                    return redirect(url_for('upload.upload_big_size_file'))
            else:
                # Login failed
                flash("Invalid username or password.", 'error')
                logger.warning(f"Failed login attempt for user: {username}")
                return redirect(url_for('auth.login'))

        except Exception as e:
            logger.error(f"Error during login: {str(e)}")
            flash("An error occurred during login.", 'error')
            return redirect(url_for('auth.login'))

        finally:
            if conn:
                try:
                    conn.close()
                except:
                    pass


@auth_bp.route('/logout')
def logout():
    """
    Logout route - clears session and redirects to login.
    """
    username = session.get('username', 'Unknown')
    session.pop('username', None)
    session.pop('fullname', None)
    session.pop('role_access', None)
    session.pop('report_access', None)

    flash("You have been logged out.", 'info')
    logger.info(f"User '{username}' logged out")

    return redirect(url_for('auth.login'))
