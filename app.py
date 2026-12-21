import os
from functools import wraps
from datetime import timedelta, datetime
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func
from models import db, periods, divisions, programs, evaluations, users
from decimal import Decimal, InvalidOperation
from sqlalchemy.exc import IntegrityError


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

@app.route('/periods/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_period(id):
    p = db.get_or_404(periods, id)
    if request.method == 'POST':
        nama = request.form.get('nama_periode', '').strip()
        mulai = ke_int(request.form.get('tahun_mulai'))
        selesai = ke_int(request.form.get('tahun_selesai'))
        if not nama or mulai is None or selesai is None or selesai < mulai:
            flash('Isi nama dan tahun dengan benar.')
        else:
            p.nama_periode = nama
            p.tahun_mulai = mulai
            p.tahun_selesai = selesai
            p.is_active = bool(request.form.get('is_active'))
            if p.is_active:   # hanya boleh satu periode aktif
                periods.query.filter(periods.id != p.id).update({'is_active': False})
            db.session.commit()
            flash('Periode diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template('edit_period.html', p=p)


@app.route('/periods/<int:id>/delete', methods=['POST'])
@login_required
def delete_period(id):
    return hapus(db.get_or_404(periods, id), 'Periode',
                 'Periode masih dipakai program, tidak bisa dihapus.')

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

@app.route('/divisions/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_division(id):
    d = db.get_or_404(divisions, id)
    if request.method == 'POST':
        nama = request.form.get('nama_divisi', '').strip()
        kembar = divisions.query.filter(
            divisions.nama_divisi == nama, divisions.id != d.id).first()
        if not nama:
            flash('Nama divisi wajib diisi.')
        elif kembar:
            flash('Nama divisi sudah ada.')
        else:
            d.nama_divisi = nama
            d.deskripsi = request.form.get('deskripsi', '').strip()
            db.session.commit()
            flash('Divisi diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template('edit_division.html', d=d)


@app.route('/divisions/<int:id>/delete', methods=['POST'])
@login_required
def delete_division(id):
    return hapus(db.get_or_404(divisions, id), 'Divisi',
                 'Divisi masih dipakai program, tidak bisa dihapus.')

@app.route('/programs', methods=['POST'])
@login_required
def create_program():
    f = request.form
    nama = f.get('nama_program', '').strip()
    pid = ke_int(f.get('period_id'))
    did = ke_int(f.get('division_id'))
    target = ke_int(f.get('target_peserta') or 0)
    anggaran = ke_desimal(f.get('anggaran_rencana') or 0)

    if not nama:
        flash('Nama program wajib diisi.')
    elif not pid or not did or not db.session.get(periods, pid) \
            or not db.session.get(divisions, did):
        flash('Pilih periode dan divisi yang valid.')
    elif target is None or target < 0 or anggaran is None:
        flash('Target dan anggaran harus angka, tidak boleh negatif.')
    else:
        db.session.add(programs(
            period_id=pid,
            division_id=did,
            nama_program=nama,
            deskripsi=f.get('deskripsi', '').strip(),
            target_peserta=target,
            anggaran_rencana=anggaran,
            status=f.get('status') or 'planned',
        ))
        db.session.commit()
        flash('Program ditambahkan.')
    return redirect(url_for('dashboard'))

@app.route('/programs/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_program(id):
    p = db.get_or_404(programs, id)
    if request.method == 'POST':
        f = request.form
        capaian = ke_int(f.get('target_peserta'))
        anggaran = ke_desimal(f.get('anggaran_rencana'))
        if capaian is None or capaian < 0 or anggaran is None:
            flash('Target peserta dan anggaran harus angka, tidak boleh negatif.')
        else:
            p.period_id = ke_int(f.get('period_id'))
            p.division_id = ke_int(f.get('division_id'))
            p.nama_program = f.get('nama_program', '').strip()
            p.deskripsi = f.get('deskripsi', '').strip()
            p.target_peserta = capaian
            p.anggaran_rencana = anggaran
            p.tanggal_mulai = f.get('tanggal_mulai') or None
            p.tanggal_selesai = f.get('tanggal_selesai') or None
            p.status = f.get('status') or 'planned'
            db.session.commit()
            flash('Program diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template('edit_program.html', p=p)

@app.route('/programs/<int:id>/delete', methods=['POST'])
@login_required
def delete_program(id):
    return hapus(db.get_or_404(programs, id), 'Program',
                 'Program masih dipakai evaluasi, tidak bisa dihapus.')
    

@app.route('/evaluations', methods=['POST'])
@login_required
def create_evaluation():
    db.session.add(evaluations(
        program_id=ke_int(request.form.get('program_id')),
        realisasi_capaian=ke_int(request.form.get('realisasi_capaian') or 0),
        realisasi_anggaran=ke_desimal(request.form.get('realisasi_anggaran') or 0),
        kendala=request.form.get('kendala', '').strip(),
        hasil_kegiatan=request.form.get('hasil_kegiatan', '').strip(),
    ))
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/evaluations/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_evaluation(id):
    e = db.get_or_404(evaluations, id)
    if request.method == 'POST':
        f = request.form
        capaian = ke_int(f.get('realisasi_capaian'))
        anggaran = ke_desimal(f.get('realisasi_anggaran'))
        if capaian is None or capaian < 0 or anggaran is None:
            flash('Capaian dan anggaran harus angka, tidak boleh negatif.')
        else:
            e.realisasi_capaian = capaian
            e.realisasi_anggaran = anggaran
            e.kendala = f.get('kendala', '').strip()
            e.hasil_kegiatan = f.get('hasil_kegiatan', '').strip()
            db.session.commit()
            flash('Evaluasi diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template('edit_evaluation.html', e=e)


@app.route('/evaluations/<int:id>/delete', methods=['POST'])
@login_required
def delete_evaluation(id):
    return hapus(db.get_or_404(evaluations, id), 'Evaluasi', 'Evaluasi gagal dihapus.')

if __name__ == '__main__':
    app.run(debug=True)