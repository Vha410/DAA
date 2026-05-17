# app.py — Chuyển đổi thành Blueprint
import sys
import time
from flask import Blueprint, jsonify, render_template, request
# Đảm bảo đường dẫn import solvers chính xác theo cấu trúc thư mục của bạn
from .solvers import generate_puzzle, get_hint, solve_heuristic

sys.setrecursionlimit(200000)

# Khởi tạo Blueprint thay vì Flask app
nonogram_bp = Blueprint('Nonograms', __name__,
                        template_folder='templates',
                        static_folder='static')

# Thay đổi @app.route thành @nonogram_bp.route
@nonogram_bp.route("/")
def index():
    return render_template("nonograms_index.html")

@nonogram_bp.route("/api/generate/<int:size>")
def generate(size):
    puzzle = generate_puzzle(size)
    return jsonify(puzzle)

@nonogram_bp.route("/api/solve", methods=["POST"])
def solve():
    data = request.json
    size, rc, cc = data["size"], data["rc"], data["cc"]
    start = time.perf_counter()
    result = solve_heuristic(size, rc, cc)
    elapsed = time.perf_counter() - start
    return jsonify({
        "solution": result,
        "time": round(elapsed * 1000, 2),
    })

@nonogram_bp.route("/api/hint", methods=["POST"])
def hint():
    data = request.json
    size, rc, cc, current = data["size"], data["rc"], data["cc"], data["current"]
    result = get_hint(size, rc, cc, current)
    return jsonify({"hint": result})