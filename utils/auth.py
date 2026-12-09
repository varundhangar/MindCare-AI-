"""Authentication helpers for MindCare AI."""
from functools import wraps

from flask import g, jsonify, redirect, request, session, url_for

from database.db import get_user_by_id


def load_logged_in_user():
    """Load the logged-in user into Flask's request context."""
    user_id = session.get("user_id")
    if not user_id:
        g.user = None
        return

    g.user = get_user_by_id(user_id)
    if g.user is None:
        session.clear()


def login_required(view):
    """Require an authenticated user for a route."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            if request.is_json or request.path in {"/predict", "/analytics"}:
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view
