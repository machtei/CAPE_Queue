from flask import Flask, request, jsonify, render_template, session, redirect, url_for
import sqlite3
import uuid
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-before-deploying')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

DATABASE = 'queue.db'


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                token TEXT UNIQUE NOT NULL,
                hand_raised INTEGER DEFAULT 0,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                hand_raised_at TIMESTAMP
            )
        ''')
        conn.commit()


# ─── Public Routes ────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('signup.html')


@app.route('/join', methods=['POST'])
def join():
    name = request.json.get('name', '').strip()
    if not name:
        return jsonify({'error': 'Name is required'}), 400

    token = str(uuid.uuid4())
    try:
        with get_db() as conn:
            conn.execute(
                'INSERT INTO participants (name, token) VALUES (?, ?)',
                (name, token)
            )
            conn.commit()
        return jsonify({'token': token, 'name': name})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/toggle', methods=['POST'])
def toggle():
    token = request.json.get('token')
    if not token:
        return jsonify({'error': 'Token required'}), 400

    with get_db() as conn:
        participant = conn.execute(
            'SELECT * FROM participants WHERE token = ?', (token,)
        ).fetchone()

        if not participant:
            return jsonify({'error': 'Not found'}), 404

        new_status = 0 if participant['hand_raised'] else 1
        if new_status == 1:
            conn.execute(
                'UPDATE participants SET hand_raised = 1, hand_raised_at = CURRENT_TIMESTAMP WHERE token = ?',
                (token,)
            )
        else:
            conn.execute(
                'UPDATE participants SET hand_raised = 0, hand_raised_at = NULL WHERE token = ?',
                (token,)
            )
        conn.commit()
        return jsonify({'hand_raised': bool(new_status)})


@app.route('/leave', methods=['POST'])
def leave():
    token = request.json.get('token')
    if not token:
        return jsonify({'error': 'Token required'}), 400

    with get_db() as conn:
        conn.execute('DELETE FROM participants WHERE token = ?', (token,))
        conn.commit()
    return jsonify({'success': True})


# ─── Admin Routes ─────────────────────────────────────────────────────────────

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        password = request.form.get('password')
        if password == ADMIN_PASSWORD:
            session['admin'] = True
            return redirect(url_for('admin'))
        return render_template('admin_login.html', error='Wrong password')

    if not session.get('admin'):
        return render_template('admin_login.html')

    return render_template('admin.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('admin'))


@app.route('/api/queue')
def queue():
    if not session.get('admin'):
        return jsonify({'error': 'Unauthorized'}), 401

    with get_db() as conn:
        participants = conn.execute(
            'SELECT id, name, hand_raised_at FROM participants WHERE hand_raised = 1 ORDER BY hand_raised_at ASC'
        ).fetchall()

    return jsonify([dict(p) for p in participants])


@app.route('/admin/lower', methods=['POST'])
def admin_lower():
    if not session.get('admin'):
        return jsonify({'error': 'Unauthorized'}), 401

    participant_id = request.json.get('id')
    with get_db() as conn:
        conn.execute(
            'UPDATE participants SET hand_raised = 0, hand_raised_at = NULL WHERE id = ?',
            (participant_id,)
        )
        conn.commit()
    return jsonify({'success': True})


@app.route('/status', methods=['POST'])
def status():
    token = request.json.get('token')
    if not token:
        return jsonify({'error': 'Token required'}), 400

    with get_db() as conn:
        participant = conn.execute(
            'SELECT hand_raised FROM participants WHERE token = ?', (token,)
        ).fetchone()

    if not participant:
        return jsonify({'error': 'Not found'}), 404

    return jsonify({'hand_raised': bool(participant['hand_raised'])})


# ─── Entry Point ──────────────────────────────────────────────────────────────
init_db()

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
