import os
from functools import wraps
from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func
from models import db, periods, divisions, programs, evaluations, users

load_dotenv()

app = Flask(__name__)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY') or 'dev-secret-prisma'
db.init_app(app)

with app.app_context():
    db.create_all()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('index'))
        return fn(*args, **kwargs)
    return wrapper

def hitung_status_proker(prog):
    evals = prog.evaluation or []
    if not evals:
        return 'Perlu Evaluasi'
    latest = evals[-1]
    target = prog.target_peserta or 0
    capaian = latest.realisasi_capaian or 0
    if target > 0 and capaian >= target:
        return 'Tercapai'
    if capaian > 0:
        return 'Berjalan / Sebagian'
    return 'Belum Tercapai'

def _handle_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = users.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session.permanent = True
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = 'super_admin'
            return redirect(url_for('dashboard'))
        flash('Login gagal.')

    return render_template('index.html')

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'GET' and 'user_id' in session:
        return redirect(url_for('dashboard'))
    return _handle_login()

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET' and 'user_id' in session:
        return redirect(url_for('dashboard'))
    return _handle_login()

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    period_list = periods.query.order_by(periods.id.desc()).all()
    division_list = divisions.query.order_by(divisions.nama_divisi.asc()).all()
    program_list = programs.query.order_by(programs.id.desc()).all()
    eval_list = evaluations.query.order_by(evaluations.id.desc()).all()

    total_anggaran = db.session.query(func.coalesce(func.sum(programs.anggaran_rencana), 0)).scalar()
    total_realisasi = db.session.query(func.coalesce(func.sum(evaluations.realisasi_anggaran), 0)).scalar()
    serapan_pct = round((float(total_realisasi) / float(total_anggaran)) * 100, 1) if total_anggaran else 0

    ringkasan = [
        {
            'prog': p,
            'status_intel': hitung_status_proker(p),
            'jumlah_eval': len(p.evaluation or []),
        }
        for p in program_list
    ]

    return render_template(
        'dashboard.html',
        username=session.get('username'),
        periods=period_list,
        divisions=division_list,
        programs=program_list,
        evaluations=eval_list,
        ringkasan=ringkasan,
        total_anggaran=total_anggaran,
        total_realisasi=total_realisasi,
        serapan_pct=serapan_pct,
    )

@app.route('/periods', methods=['POST'])
@login_required
def create_period():
    nama = request.form.get('nama_periode', '').strip()
    if nama:
        db.session.add(periods(
            nama_periode=nama,
            tahun_mulai=request.form.get('tahun_mulai') or None,
            tahun_selesai=request.form.get('tahun_selesai') or None,
            is_active=bool(request.form.get('is_active')),
        ))
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/divisions', methods=['POST'])
@login_required
def create_division():
    nama = request.form.get('nama_divisi', '').strip()
    if nama and not divisions.query.filter_by(nama_divisi=nama).first():
        db.session.add(divisions(
            nama_divisi=nama,
            deskripsi=request.form.get('deskripsi', '').strip(),
        ))
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/programs', methods=['POST'])
@login_required
def create_program():
    db.session.add(programs(
        period_id=int(request.form['period_id']),
        division_id=int(request.form['division_id']),
        nama_program=request.form['nama_program'].strip(),
        deskripsi=request.form.get('deskripsi', '').strip(),
        target_peserta=int(request.form.get('target_peserta') or 0),
        anggaran_rencana=request.form.get('anggaran_rencana') or 0,
        status=request.form.get('status') or 'planned',
    ))
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/evaluations', methods=['POST'])
@login_required
def create_evaluation():
    db.session.add(evaluations(
        program_id=int(request.form['program_id']),
        realisasi_capaian=int(request.form.get('realisasi_capaian') or 0),
        realisasi_anggaran=request.form.get('realisasi_anggaran') or 0,
        kendala=request.form.get('kendala', '').strip(),
        hasil_kegiatan=request.form.get('hasil_kegiatan', '').strip(),
    ))
    db.session.commit()
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)