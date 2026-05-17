from flask import Flask, render_template
import sys, os

# Thêm đường dẫn để import được các Blueprint
sys.path.insert(0, os.path.dirname(__file__))

app = Flask(__name__, template_folder='templates', static_folder='static')

# --- Đăng ký Blueprint MineSweeper ---
from MineSweeper.app import minesweeper_bp
app.register_blueprint(minesweeper_bp, url_prefix='/minesweeper')

# --- Đăng ký Blueprint Slitherlink ---
from Slitherlink.app import slitherlink_bp
app.register_blueprint(slitherlink_bp, url_prefix='/slitherlink')

from Nonograms.app import nonogram_bp
app.register_blueprint(nonogram_bp, url_prefix='/nonograms')

# --- Trang chủ Hub ---
@app.route('/')
def index():
    return render_template('hub_index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)