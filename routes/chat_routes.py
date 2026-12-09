
"""Chat and prediction API routes."""

import time
import logging

from flask import Blueprint, g, jsonify, render_template, request

from alerts.email_alert import send_emergency_alert
from database.db import insert_conversation
from models.emotion_model import predict_emotion
from utils.response_generator import generate_response, strip_disclaimer
from utils.risk_analyzer import (
    calculate_risk_score,
    get_risk_level,
    is_high_risk
)
from utils.auth import login_required


# Logger configuration
logger = logging.getLogger(__name__)

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/")
def index():
    """Landing page."""
    return render_template("landing.html")


@chat_bp.route("/workspace")
@chat_bp.route("/chat")
@login_required
def workspace_page():
    """Integrated chat + dashboard."""

    from utils.workspace_context import get_workspace_context

    return render_template(
        "workspace.html",
        **get_workspace_context()
    )


@chat_bp.route("/predict", methods=["POST"])
@login_required
def predict():
    """Process user message and track execution time."""

    total_start = time.perf_counter()

    # Get user message
    data = request.get_json(silent=True) or {}

    user_message = (
        data.get("message") or ""
    ).strip()

    if not user_message:
        return jsonify({
            "success": False,
            "error": "Message is required"
        }), 400

    # --------------------------------
    # 1. Emotion Detection
    # --------------------------------

    start = time.perf_counter()

    emotion_result = predict_emotion(user_message)

    emotion_time = time.perf_counter() - start

    detected_emotion = emotion_result["emotion"]
    emotion_score = emotion_result["score"]

    logger.info(
        "Emotion detection: %.2f seconds",
        emotion_time
    )

    # --------------------------------
    # 2. Risk Analysis
    # --------------------------------

    start = time.perf_counter()

    risk_score = calculate_risk_score(
        user_message,
        detected_emotion,
        emotion_score
    )

    emergency = is_high_risk(risk_score)

    risk_level = get_risk_level(risk_score)

    risk_time = time.perf_counter() - start

    logger.info(
        "Risk analysis: %.2f seconds",
        risk_time
    )

    # --------------------------------
    # 3. Generate Bot Response
    # --------------------------------

    start = time.perf_counter()

    bot_response = strip_disclaimer(
        generate_response(
            detected_emotion,
            risk_score=risk_score,
            is_emergency=emergency,
            user_message=user_message,
        )
    )

    response_time = time.perf_counter() - start

    logger.info(
        "Response generation: %.2f seconds",
        response_time
    )

    # --------------------------------
    # 4. Save Conversation
    # --------------------------------

    start = time.perf_counter()

    conversation_id = insert_conversation(
        user_id=g.user["id"],
        user_message=user_message,
        detected_emotion=detected_emotion,
        emotion_score=emotion_score,
        suicide_risk_score=risk_score,
        bot_response=bot_response,
        emergency_flag=emergency,
    )

    database_time = time.perf_counter() - start

    logger.info(
        "Database saving: %.2f seconds",
        database_time
    )

    # --------------------------------
    # 5. Emergency Alert
    # --------------------------------

    alert_result = None
    alert_time = 0

    if emergency:

        start = time.perf_counter()

        alert_result = send_emergency_alert(
            user_message,
            risk_score,
            conversation_id
        )

        alert_time = time.perf_counter() - start

        logger.info(
            "Emergency alert: %.2f seconds",
            alert_time
        )

    # --------------------------------
    # 6. Total Execution Time
    # --------------------------------

    total_time = time.perf_counter() - total_start

    logger.info(
        "========== REQUEST PERFORMANCE =========="
    )

    logger.info(
        "Emotion detection: %.2f seconds",
        emotion_time
    )

    logger.info(
        "Risk analysis: %.2f seconds",
        risk_time
    )

    logger.info(
        "Response generation: %.2f seconds",
        response_time
    )

    logger.info(
        "Database saving: %.2f seconds",
        database_time
    )

    logger.info(
        "Emergency alert: %.2f seconds",
        alert_time
    )

    logger.info(
        "TOTAL REQUEST TIME: %.2f seconds",
        total_time
    )

    logger.info(
        "==========================================="
    )

    # --------------------------------
    # 7. Return API Response
    # --------------------------------

    return jsonify({
        "success": True,
        "conversation_id": conversation_id,
        "detected_emotion": detected_emotion,
        "emotion_score": emotion_score,
        "suicide_risk_score": risk_score,
        "risk_level": risk_level,
        "emergency": emergency,
        "bot_response": bot_response,
        "alert_sent": (
            alert_result.get("sent")
            if alert_result
            else False
        ),
        "performance": {
            "emotion_detection": round(emotion_time, 2),
            "risk_analysis": round(risk_time, 2),
            "response_generation": round(response_time, 2),
            "database_saving": round(database_time, 2),
            "emergency_alert": round(alert_time, 2),
            "total_time": round(total_time, 2)
        }
    })
