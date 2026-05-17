from flask import Blueprint, render_template, request, jsonify
# Chú ý đường dẫn import phải khớp với cấu trúc thư mục của bạn
from MineSweeper.solvers import Board, MinesweeperSolver

# Khởi tạo Blueprint cho MineSweeper
minesweeper_bp = Blueprint('MineSweeper', __name__,
                           template_folder='templates',
                           static_folder='static',
                           static_url_path='/static')

# Lưu trữ trạng thái game (Trong thực tế nên dùng Session hoặc DB,
# nhưng để đơn giản theo code cũ của bạn mình giữ nguyên dict)
game = {"board": None, "solver": None}


@minesweeper_bp.route('/')
def index():
    # Flask sẽ tìm trong MineSweeper/templates/minesweeper_index.html
    return render_template('minesweeper_index.html')



@minesweeper_bp.route('/init', methods=['POST'])
def init():
    data = request.json
    game["board"] = Board(data['rows'], data['cols'], data['mines'])
    game["solver"] = MinesweeperSolver(game["board"])
    return jsonify({"status": "ready"})


@minesweeper_bp.route('/probe', methods=['POST'])
def probe():
    data = request.json
    game["board"].probe(data['r'], data['c'])
    response = {
        "board": game["board"].visible,
        "game_over": game["board"].game_over,
        "won": game["board"].won
    }
    if game["board"].game_over and not game["board"].won:
        response["mines"] = list(game["board"]._mines)
    return jsonify(response)


@minesweeper_bp.route('/flag', methods=['POST'])
def flag():
    data = request.json
    game["board"].flag(data['r'], data['c'])
    return jsonify({"status": "flagged"})


@minesweeper_bp.route('/hint', methods=['GET'])
def hint():
    if not game["board"]._initialized:
        return jsonify({"r": 0, "c": 0, "type": "safe"})
    safe_csp, mine_csp, probs = game["solver"]._csp_solve()
    if safe_csp: return jsonify({"r": safe_csp[0][0], "c": safe_csp[0][1], "type": "safe"})
    if mine_csp: return jsonify({"r": mine_csp[0][0], "c": mine_csp[0][1], "type": "mine"})
    guess = game["solver"]._best_guess(probs)
    return jsonify({"r": guess[0], "c": guess[1], "type": "guess"})