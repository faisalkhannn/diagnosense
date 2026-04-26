import os
import json
import re
import pickle
import numpy as np
import pandas as pd
from datetime import datetime, date

from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, flash, session
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

# ─────────────────────────────────────────────
# APP CONFIG
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///healthpredict.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

BASE_DIR = os.path.dirname(__file__)
ARTIFACT_DIR = os.path.join(BASE_DIR, "artifacts")
DATA_DIR = os.path.join(BASE_DIR, "data")

# ─────────────────────────────────────────────
# DATABASE MODELS
# ─────────────────────────────────────────────
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    predictions = db.relationship('PredictionHistory', backref='user', lazy=True)
    tracker_items = db.relationship('TrackerItem', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class PredictionHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    symptoms = db.Column(db.Text, nullable=False)          # JSON string
    predicted_disease = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    precautions = db.Column(db.Text)                        # JSON string
    workouts = db.Column(db.Text)                           # JSON string
    diets = db.Column(db.Text)                              # JSON string
    similar_diseases = db.Column(db.Text)                   # JSON string
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class TrackerItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    prediction_id = db.Column(db.Integer, db.ForeignKey('prediction_history.id'), nullable=True)
    recommendation_text = db.Column(db.String(500), nullable=False)
    category = db.Column(db.String(50))                     # precaution/workout/diet
    daily_target = db.Column(db.Integer, default=1)
    tracking_unit = db.Column(db.String(100), default="times completed")
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    check_ins = db.relationship('TrackerCheckIn', backref='tracker_item', lazy=True)


class TrackerCheckIn(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tracker_item_id = db.Column(db.Integer, db.ForeignKey('tracker_item.id'), nullable=False)
    check_date = db.Column(db.Date, nullable=False)
    value = db.Column(db.Integer, default=1)                # e.g., glasses of water, minutes
    completed = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ─────────────────────────────────────────────
# LOAD ML ARTIFACTS
# ─────────────────────────────────────────────
mnb = pickle.load(open(os.path.join(ARTIFACT_DIR, "model.pkl"), "rb"))
le = pickle.load(open(os.path.join(ARTIFACT_DIR, "label_encoder.pkl"), "rb"))
symptoms_list = pickle.load(open(os.path.join(ARTIFACT_DIR, "symptoms_list.pkl"), "rb"))
disease_dict = pickle.load(open(os.path.join(ARTIFACT_DIR, "disease_dict.pkl"), "rb"))
model_scores = pickle.load(open(os.path.join(ARTIFACT_DIR, "model_scores.pkl"), "rb"))

# ─────────────────────────────────────────────
# CLEAN & NORMALIZE SYMPTOMS
# ─────────────────────────────────────────────


def normalize_symptom(s):
    """Normalize a symptom string for flexible matching."""
    s = str(s).strip().lower()
    s = s.replace("_", " ")           # underscores to spaces
    s = re.sub(r'\s+', ' ', s)        # multiple spaces to single
    s = re.sub(r'[^a-z0-9 ]', '', s)  # remove special chars
    return s.strip()

# Build a mapping: normalized_name → original_column_name
# This lets us match user input flexibly
symptom_normalize_map = {}   # normalized → original column name
symptoms_dict = {}           # original column name → index

for idx, symptom in enumerate(symptoms_list):
    symptoms_dict[symptom] = idx
    
    # Store multiple normalized versions for flexible matching
    normalized = normalize_symptom(symptom)
    symptom_normalize_map[normalized] = symptom
    
    # Also store the underscore version
    underscore_ver = symptom.strip().lower()
    symptom_normalize_map[underscore_ver] = symptom
    
    # Also store without underscores
    no_underscore = symptom.strip().lower().replace("_", " ").strip()
    symptom_normalize_map[no_underscore] = symptom

# Print for debugging
print(f"   Loaded {len(symptoms_list)} raw symptoms")
print(f"   Built {len(symptom_normalize_map)} normalized mappings")

# Reverse mapping: disease name → label
disease_to_label = {v: k for k, v in disease_dict.items()}

# ─────────────────────────────────────────────
# LOAD CSV DATA
# ─────────────────────────────────────────────
description_df = pd.read_csv(os.path.join(DATA_DIR, "description.csv"))
precautions_df = pd.read_csv(os.path.join(DATA_DIR, "precautions_df.csv"))
workout_df = pd.read_csv(os.path.join(DATA_DIR, "workout_df.csv"))
diet_df = pd.read_csv(os.path.join(DATA_DIR, "diets.csv"))
training_df = pd.read_csv(os.path.join(DATA_DIR, "Training.csv"))

# Load recommendation details
rec_details_path = os.path.join(BASE_DIR, "recommendation_details.json")
with open(rec_details_path, "r") as f:
    recommendation_details = json.load(f)


# ─────────────────────────────────────────────
# CORE FUNCTIONS (your original logic preserved)
# ─────────────────────────────────────────────
def recommend(dis):
    desc_cols = [c for c in description_df.columns if c.lower() == "description"]
    dis_cols_desc = [c for c in description_df.columns if c.lower() == "disease"]
    if desc_cols and dis_cols_desc:
        desc = description_df[description_df[dis_cols_desc[0]] == dis][desc_cols[0]].values
    else:
        desc = np.array(["No description available."])

    dis_cols_pre = [c for c in precautions_df.columns if c.lower() == "disease"]
    pre_cols = [c for c in precautions_df.columns if "precaution" in c.lower()]
    if dis_cols_pre and pre_cols:
        pre = precautions_df[precautions_df[dis_cols_pre[0]] == dis][pre_cols].values
    else:
        pre = np.array([])

    dis_cols_work = [c for c in workout_df.columns if c.lower() == "disease"]
    work_cols = [c for c in workout_df.columns if c.lower() == "workout"]
    if dis_cols_work and work_cols:
        work = workout_df[workout_df[dis_cols_work[0]] == dis][work_cols[0]].values
    else:
        work = np.array([])

    dis_cols_diet = [c for c in diet_df.columns if c.lower() == "disease"]
    diet_cols = [c for c in diet_df.columns if c.lower() == "diet"]
    if dis_cols_diet and diet_cols:
        diets = diet_df[diet_df[dis_cols_diet[0]] == dis][diet_cols[0]].values
    else:
        diets = np.array([])

    return desc, pre, work, diets


def find_matching_symptom(user_input):
    """
    Try to match user input to a known symptom using multiple strategies.
    Returns the original column name if found, None otherwise.
    """
    # Strategy 1: Exact match in normalize map
    normalized = normalize_symptom(user_input)
    if normalized in symptom_normalize_map:
        return symptom_normalize_map[normalized]
    
    # Strategy 2: Try with underscores
    underscore_ver = normalized.replace(" ", "_")
    if underscore_ver in symptom_normalize_map:
        return symptom_normalize_map[underscore_ver]
    
    # Strategy 3: Check if it's a direct column name
    if user_input in symptoms_dict:
        return user_input
    
    # Strategy 4: Fuzzy/substring matching — find best match
    # Check if user input is contained in any symptom or vice versa
    best_match = None
    best_score = 0
    
    for norm_name, original_name in symptom_normalize_map.items():
        # Exact normalized match
        if normalized == norm_name:
            return original_name
        
        # Check if one contains the other (for partial matches)
        if len(normalized) >= 4:  # Only for inputs with 4+ chars
            if normalized in norm_name or norm_name in normalized:
                # Score by how close the lengths are
                score = min(len(normalized), len(norm_name)) / max(len(normalized), len(norm_name))
                if score > best_score:
                    best_score = score
                    best_match = original_name
    
    # Only return fuzzy match if it's a strong match (>70% similarity)
    if best_match and best_score > 0.7:
        return best_match
    
    return None


def predict_disease(patient_symptoms):
    """
    Predict disease from list of symptom strings.
    Handles both known and custom/unknown symptoms.
    Returns (predicted_disease, similar_diseases, matched_symptoms, custom_symptoms, error_message).
    """
    input_vector = np.zeros(len(symptoms_dict))
    matched_symptoms = []
    custom_symptoms = []

    for symptom in patient_symptoms:
        symptom = symptom.strip()
        if symptom == "":
            continue

        # Check if it's marked as custom (from frontend)
        is_custom = symptom.startswith("[CUSTOM]")
        if is_custom:
            symptom = symptom.replace("[CUSTOM]", "").strip()

        # Try to find matching symptom in our database
        matched = find_matching_symptom(symptom)

        if matched:
            index = symptoms_dict[matched]
            input_vector[index] = 1
            matched_symptoms.append(normalize_symptom(matched))
        else:
            # It's a custom symptom we don't have in our database
            custom_symptoms.append(symptom)

    # If NO known symptoms matched at all, we can't predict
    if input_vector.sum() == 0 and len(custom_symptoms) > 0:
        return None, None, matched_symptoms, custom_symptoms, \
            "None of the entered symptoms matched our database. Please select at least one symptom from the suggestions for an accurate prediction."

    if input_vector.sum() == 0:
        return None, None, matched_symptoms, custom_symptoms, "No valid symptoms provided."

    input_vector = input_vector.reshape(1, -1)
    predicted_label = mnb.predict(input_vector)[0]
    predicted_disease = disease_dict[predicted_label]

    # Get probability scores for similar diseases
    probas = mnb.predict_proba(input_vector)[0]
    top_indices = probas.argsort()[-4:][::-1]
    similar = []
    for idx in top_indices[1:]:
        if probas[idx] > 0.01:
            similar.append({
                "disease": disease_dict[idx],
                "confidence": round(probas[idx] * 100, 1)
            })

    return predicted_disease, similar, matched_symptoms, custom_symptoms, None
# ─────────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────────
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        # Validation
        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")

        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "error")
            return render_template("register.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return render_template("register.html")

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for('login'))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user, remember=True)
            next_page = request.args.get('next')
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(next_page or url_for('home'))
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for('home'))


# ─────────────────────────────────────────────
# PAGE ROUTES
# ─────────────────────────────────────────────
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/predict")
@login_required
def predict_page():
    return render_template("predict.html")


@app.route("/recommendation/<int:prediction_id>/<category>/<int:item_index>")
@login_required
def recommendation_detail(prediction_id, category, item_index):
    prediction = PredictionHistory.query.get_or_404(prediction_id)
    if prediction.user_id != current_user.id:
        flash("Access denied.", "error")
        return redirect(url_for('home'))
    return render_template("recommendation.html",
                           prediction_id=prediction_id,
                           category=category,
                           item_index=item_index)


@app.route("/tracker")
@login_required
def tracker_page():
    return render_template("tracker.html")


@app.route("/history")
@login_required
def history_page():
    return render_template("history.html")


@app.route("/about")
def about_page():
    return render_template("about.html")


# ─────────────────────────────────────────────
# API ROUTES
# ─────────────────────────────────────────────
@app.route("/api/symptoms", methods=["GET"])
def get_symptoms():
    """Return all valid symptom names, cleaned for display."""
    clean = []
    seen = set()
    for s in symptoms_list:
        display_name = normalize_symptom(s)
        if display_name and display_name not in seen:
            clean.append(display_name)
            seen.add(display_name)
    return jsonify({"symptoms": sorted(clean)})


@app.route("/api/predict", methods=["POST"])
@login_required
def api_predict():
    body = request.get_json(force=True)
    raw_symptoms = body.get("symptoms", [])
    patient_symptoms = [s.strip() for s in raw_symptoms if s.strip()]

    predicted_disease, similar_diseases, matched, custom, error = predict_disease(patient_symptoms)

    if error:
        return jsonify({"error": error}), 400

    desc, pre, work, diets = recommend(predicted_disease)

    # Prepare data
    desc_list = desc.tolist() if len(desc) > 0 else ["No description available."]
    pre_list = pre.tolist() if len(pre) > 0 else []
    work_list = work.tolist() if len(work) > 0 else []
    diet_list = diets.tolist() if len(diets) > 0 else []

    # Save ALL symptoms (known + custom) to history
    all_symptoms = raw_symptoms
    history_entry = PredictionHistory(
        user_id=current_user.id,
        symptoms=json.dumps(all_symptoms),
        predicted_disease=predicted_disease,
        description=desc_list[0] if desc_list else "",
        precautions=json.dumps(pre_list),
        workouts=json.dumps(work_list),
        diets=json.dumps(diet_list),
        similar_diseases=json.dumps(similar_diseases or [])
    )
    db.session.add(history_entry)
    db.session.commit()

    return jsonify({
        "prediction_id": history_entry.id,
        "disease": predicted_disease,
        "description": desc_list,
        "precautions": pre_list,
        "workout": work_list,
        "diet": diet_list,
        "similar_diseases": similar_diseases or [],
        "matched_symptoms": matched,
        "custom_symptoms": custom,
        "note": f"Prediction based on {len(matched)} recognized symptom(s)." + (
            f" {len(custom)} custom symptom(s) were noted but not used in the ML prediction." if custom else ""
        )
    })

@app.route("/api/prediction/<int:prediction_id>", methods=["GET"])
@login_required
def get_prediction(prediction_id):
    p = PredictionHistory.query.get_or_404(prediction_id)
    if p.user_id != current_user.id:
        return jsonify({"error": "Access denied"}), 403

    return jsonify({
        "id": p.id,
        "symptoms": json.loads(p.symptoms),
        "disease": p.predicted_disease,
        "description": p.description,
        "precautions": json.loads(p.precautions) if p.precautions else [],
        "workouts": json.loads(p.workouts) if p.workouts else [],
        "diets": json.loads(p.diets) if p.diets else [],
        "similar_diseases": json.loads(p.similar_diseases) if p.similar_diseases else [],
        "created_at": p.created_at.strftime("%B %d, %Y at %I:%M %p")
    })


@app.route("/api/recommendation-detail", methods=["POST"])
@login_required
def get_recommendation_detail():
    body = request.get_json(force=True)
    rec_text = body.get("recommendation", "").strip().lower()

    # Search in our recommendation details
    details = recommendation_details.get("recommendations", {})
    matched = None

    for key, val in details.items():
        if key in rec_text or rec_text in key:
            matched = val
            break

    # Fuzzy match: check if any keyword matches
    if not matched:
        keywords = {
            "water": "drink plenty of water",
            "hydrat": "drink plenty of water",
            "rest": "rest",
            "sleep": "rest",
            "exercise": "exercise",
            "walk": "exercise",
            "yoga": "exercise",
            "diet": "healthy diet",
            "food": "healthy diet",
            "eat": "healthy diet",
            "meditat": "meditation",
            "relax": "meditation",
            "doctor": "follow up",
            "consult": "follow up",
            "follow": "follow up",
        }
        for kw, detail_key in keywords.items():
            if kw in rec_text:
                matched = details.get(detail_key)
                break

    if not matched:
        # Return default plan
        default = recommendation_details.get("default_plan", {})
        matched = {
            "title": rec_text.title(),
            "description": f"This recommendation involves: {rec_text}. Follow it consistently for best health outcomes.",
            "plan": default.get("details", "Follow this recommendation daily."),
            "duration": default.get("duration", "2 weeks"),
            "frequency": default.get("frequency", "Daily"),
            "tracking_unit": "times completed",
            "daily_target": 1,
            "tips": default.get("tips", [])
        }

    return jsonify(matched)


# ── TRACKER API ──
@app.route("/api/tracker/add", methods=["POST"])
@login_required
def add_tracker_item():
    body = request.get_json(force=True)

    item = TrackerItem(
        user_id=current_user.id,
        prediction_id=body.get("prediction_id"),
        recommendation_text=body.get("recommendation_text", ""),
        category=body.get("category", "general"),
        daily_target=body.get("daily_target", 1),
        tracking_unit=body.get("tracking_unit", "times completed"),
        is_active=True
    )
    db.session.add(item)
    db.session.commit()

    return jsonify({"success": True, "tracker_id": item.id})


@app.route("/api/tracker/items", methods=["GET"])
@login_required
def get_tracker_items():
    items = TrackerItem.query.filter_by(
        user_id=current_user.id, is_active=True
    ).order_by(TrackerItem.created_at.desc()).all()

    result = []
    today = date.today()

    for item in items:
        # Get check-ins for the last 30 days
        check_ins = TrackerCheckIn.query.filter_by(
            tracker_item_id=item.id
        ).order_by(TrackerCheckIn.check_date.desc()).all()

        check_in_dates = {ci.check_date.isoformat(): ci.value for ci in check_ins}

        # Calculate streak
        streak = 0
        check_day = today
        while check_day.isoformat() in check_in_dates:
            streak += 1
            check_day = date.fromordinal(check_day.toordinal() - 1)

        # This week's completion
        from datetime import timedelta
        week_start = today - timedelta(days=today.weekday())
        week_checkins = sum(
            1 for ci in check_ins
            if ci.check_date >= week_start and ci.check_date <= today
        )
        week_total = (today - week_start).days + 1
        week_pct = round((week_checkins / week_total) * 100) if week_total > 0 else 0

        # Checked in today?
        checked_today = today.isoformat() in check_in_dates

        result.append({
            "id": item.id,
            "recommendation_text": item.recommendation_text,
            "category": item.category,
            "daily_target": item.daily_target,
            "tracking_unit": item.tracking_unit,
            "streak": streak,
            "week_completion": week_pct,
            "checked_today": checked_today,
            "today_value": check_in_dates.get(today.isoformat(), 0),
            "check_in_history": check_in_dates,
            "created_at": item.created_at.strftime("%B %d, %Y")
        })

    return jsonify({"items": result})


@app.route("/api/tracker/checkin", methods=["POST"])
@login_required
def tracker_checkin():
    body = request.get_json(force=True)
    tracker_id = body.get("tracker_id")
    value = body.get("value", 1)

    item = TrackerItem.query.get_or_404(tracker_id)
    if item.user_id != current_user.id:
        return jsonify({"error": "Access denied"}), 403

    today = date.today()

    # Check if already checked in today
    existing = TrackerCheckIn.query.filter_by(
        tracker_item_id=tracker_id,
        check_date=today
    ).first()

    if existing:
        existing.value = value
        existing.completed = True
    else:
        checkin = TrackerCheckIn(
            tracker_item_id=tracker_id,
            check_date=today,
            value=value,
            completed=True
        )
        db.session.add(checkin)

    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/tracker/undo-checkin", methods=["POST"])
@login_required
def tracker_undo_checkin():
    body = request.get_json(force=True)
    tracker_id = body.get("tracker_id")

    item = TrackerItem.query.get_or_404(tracker_id)
    if item.user_id != current_user.id:
        return jsonify({"error": "Access denied"}), 403

    today = date.today()
    existing = TrackerCheckIn.query.filter_by(
        tracker_item_id=tracker_id,
        check_date=today
    ).first()

    if existing:
        db.session.delete(existing)
        db.session.commit()

    return jsonify({"success": True})


@app.route("/api/tracker/remove", methods=["POST"])
@login_required
def remove_tracker_item():
    body = request.get_json(force=True)
    tracker_id = body.get("tracker_id")

    item = TrackerItem.query.get_or_404(tracker_id)
    if item.user_id != current_user.id:
        return jsonify({"error": "Access denied"}), 403

    item.is_active = False
    db.session.commit()
    return jsonify({"success": True})


# ── HISTORY API ──
@app.route("/api/history", methods=["GET"])
@login_required
def get_history():
    predictions = PredictionHistory.query.filter_by(
        user_id=current_user.id
    ).order_by(PredictionHistory.created_at.desc()).all()

    result = []
    for p in predictions:
        result.append({
            "id": p.id,
            "disease": p.predicted_disease,
            "symptoms": json.loads(p.symptoms),
            "created_at": p.created_at.strftime("%B %d, %Y at %I:%M %p"),
            "created_date": p.created_at.strftime("%Y-%m-%d")
        })

    return jsonify({"predictions": result})


@app.route("/api/history/delete/<int:prediction_id>", methods=["DELETE"])
@login_required
def delete_history(prediction_id):
    p = PredictionHistory.query.get_or_404(prediction_id)
    if p.user_id != current_user.id:
        return jsonify({"error": "Access denied"}), 403

    db.session.delete(p)
    db.session.commit()
    return jsonify({"success": True})


# ── MODEL SCORES API ──
@app.route("/api/model-scores", methods=["GET"])
def get_model_scores():
    return jsonify(model_scores)


# ─────────────────────────────────────────────
# INIT DB & RUN
# ─────────────────────────────────────────────
with app.app_context():
    db.create_all()

@app.route("/api/debug/symptoms", methods=["GET"])
def debug_symptoms():
    """Debug route — shows raw vs normalized symptom names."""
    data = []
    for s in symptoms_list:
        data.append({
            "raw": s,
            "normalized": normalize_symptom(s)
        })
    return jsonify({
        "total": len(data),
        "symptoms": data
    })

# ─────────────────────────────────────────────
# BODY MAP DATA
# ─────────────────────────────────────────────
body_map_path = os.path.join(BASE_DIR, "body_map_data.json")
with open(body_map_path, "r") as f:
    body_map_data = json.load(f)


@app.route("/api/bodymap", methods=["GET"])
def get_bodymap():
    """Return body map data with symptom lists per body part."""
    return jsonify(body_map_data)


@app.route("/api/bodymap/<part>", methods=["GET"])
def get_bodypart_symptoms(part):
    """Return symptoms for a specific body part."""
    if part in body_map_data:
        return jsonify(body_map_data[part])
    return jsonify({"error": "Body part not found"}), 404

if __name__ == "__main__":
    print("🚀 DiagnoSense Starting...")
    print(f"   {len(symptoms_list)} symptoms | {len(disease_dict)} diseases")
    print(f"   Open http://localhost:5000")
    app.run(debug=True, port=5000)