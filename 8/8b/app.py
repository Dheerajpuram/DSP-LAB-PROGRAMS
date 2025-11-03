from flask import Flask, request, jsonify, render_template
import jwt, datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

JWT_SECRET = "change_this_super_secret_in_prod"
JWT_ALGO = "HS256"
JWT_EXP_MINUTES = 60

app = Flask(__name__)

# Demo users with account balances
USERS = {
    "admin": {"password_hash": generate_password_hash("adminpass"), "role": "admin", "balance": 0},
    "demo": {"password_hash": generate_password_hash("demopass"), "role": "user", "balance": 5000}
}

# --- JWT helpers ---
def create_token(username, role):
    payload = {
        "sub": username,
        "role": role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=JWT_EXP_MINUTES)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)

def decode_token(token):
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])

def auth_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify({"error":"Missing Bearer token"}), 401
        token = auth.split()[1]
        try:
            payload = decode_token(token)
            request.user = payload
        except Exception as e:
            return jsonify({"error":"Invalid or expired token", "detail":str(e)}), 401
        return f(*args, **kwargs)
    return wrapper

def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if request.user.get("role") != role:
                return jsonify({"error":"Forbidden"}), 403
            return f(*args, **kwargs)
        return wrapper
    return decorator

# --- Routes ---
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["POST"])
def register():
    data = request.json
    username, password = data.get("username"), data.get("password")
    if username in USERS: 
        return jsonify({"error":"user exists"}), 400
    USERS[username] = {"password_hash": generate_password_hash(password), "role":"user", "balance": 0}
    return jsonify({"ok":True})

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username, password = data.get("username"), data.get("password")
    user = USERS.get(username)
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error":"invalid credentials"}), 401
    return jsonify({"access_token": create_token(username, user["role"])})

@app.route("/profile")
@auth_required
def profile():
    username = request.user["sub"]
    user = USERS.get(username)
    return jsonify({
        "username": username,
        "role": user["role"],
        "balance": user["balance"]
    })

@app.route("/admin")
@auth_required
@role_required("admin")
def admin_area():
    all_users = {u: {"balance": USERS[u]["balance"], "role": USERS[u]["role"]} for u in USERS}
    return jsonify(all_users)

@app.route("/admin/edit_balance", methods=["POST"])
@auth_required
@role_required("admin")
def edit_balance():
    data = request.json
    username = data.get("username")
    new_balance = data.get("balance")
    if username not in USERS:
        return jsonify({"error":"user not found"}), 404
    USERS[username]["balance"] = new_balance
    return jsonify({"ok": True, "username": username, "new_balance": new_balance})

@app.route("/case-study")
def case_study():
    study = {
        "topic": "Use of digital signatures in e-commerce and banking",
        "analysis": (
            "Digital signatures provide authenticity, integrity, and non-repudiation "
            "in online transactions. They verify the sender's identity, ensure "
            "that the transaction data is not tampered with, and prevent denial of actions, "
            "making online banking and e-commerce transactions secure."
        )
    }
    return jsonify(study)

if __name__ == "__main__":
    app.run(port=5500, debug=True)