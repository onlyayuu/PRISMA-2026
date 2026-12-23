import os
from functools import wraps
from datetime import timedelta, datetime, date
from decimal import Decimal, InvalidOperation
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from models import db, periods, divisions, programs, evaluations, users
from data_evaluasi import ambil_data_evaluasi
from engine import analisis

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


def ke_int(val, default=None):
    if val is None:
        return default
    s = str(val).strip()
    if s == '':
        return default
    try:
        return int(s)
    except (ValueError, TypeError):
        return None


def ke_desimal(val, default=None, allow_negative=False):
    if val is None:
        return default
    s = str(val).strip().replace(',', '.')
    if s == '':
        return default
    try:
        angka = Decimal(s)
    except (InvalidOperation, ValueError, TypeError):
        return None
    if angka.is_nan() or angka.is_infinite():
        return None
    if not allow_negative and angka < 0:
        return None
    return angka


def ke_tanggal(val):
    if not val:
        return None
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return datetime.strptime(s, '%Y-%m-%d').date()
    except ValueError:
        return None


def hapus(obj, label, pesan_fk):
    try:
        db.session.delete(obj)
        db.session.commit()
        flash(f'{label} berhasil dihapus.')
    except IntegrityError:
        db.session.rollback()
        flash(pesan_fk)
    return redirect(url_for('dashboard'))


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('index'))
        return fn(*args, **kwargs)
    return wrapper


def hitung_status_proker(prog):
    evals = sorted(prog.evaluation or [], key=lambda e: e.id or 0)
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
            session['role'] = user.role or 'user'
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

    total_anggaran = db.session.query(
        func.coalesce(func.sum(programs.anggaran_rencana), 0)
    ).scalar()
    total_realisasi = db.session.query(
        func.coalesce(func.sum(evaluations.realisasi_anggaran), 0)
    ).scalar()
    serapan_pct = (
        round((float(total_realisasi) / float(total_anggaran)) * 100, 1)
        if total_anggaran else 0
    )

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
    mulai = ke_int(request.form.get('tahun_mulai'))
    selesai = ke_int(request.form.get('tahun_selesai'))
    is_active = bool(request.form.get('is_active'))

    if not nama:
        flash('Nama periode wajib diisi.')
        return redirect(url_for('dashboard'))

    if (mulai is not None and selesai is not None) and selesai < mulai:
        flash('Tahun selesai tidak boleh lebih kecil dari tahun mulai.')
        return redirect(url_for('dashboard'))

    baru = periods(
        nama_periode=nama,
        tahun_mulai=mulai,
        tahun_selesai=selesai,
        is_active=is_active,
    )
    db.session.add(baru)
    db.session.flush()

    if is_active:
        periods.query.filter(periods.id != baru.id).update({'is_active': False})

    db.session.commit()
    flash('Periode ditambahkan.')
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
            if p.is_active:
                periods.query.filter(periods.id != p.id).update({'is_active': False})
            db.session.commit()
            flash('Periode diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template('edit_period.html', p=p)


@app.route('/periods/<int:id>/delete', methods=['POST'])
@login_required
def delete_period(id):
    return hapus(
        db.get_or_404(periods, id),
        'Periode',
        'Periode masih dipakai program, tidak bisa dihapus.',
    )


@app.route('/divisions', methods=['POST'])
@login_required
def create_division():
    nama = request.form.get('nama_divisi', '').strip()
    if not nama:
        flash('Nama divisi wajib diisi.')
        return redirect(url_for('dashboard'))
    if divisions.query.filter_by(nama_divisi=nama).first():
        flash('Nama divisi sudah ada.')
        return redirect(url_for('dashboard'))

    db.session.add(divisions(
        nama_divisi=nama,
        deskripsi=request.form.get('deskripsi', '').strip(),
    ))
    db.session.commit()
    flash('Divisi ditambahkan.')
    return redirect(url_for('dashboard'))


@app.route('/divisions/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_division(id):
    d = db.get_or_404(divisions, id)
    if request.method == 'POST':
        nama = request.form.get('nama_divisi', '').strip()
        kembar = divisions.query.filter(
            divisions.nama_divisi == nama, divisions.id != d.id
        ).first()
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
    return hapus(
        db.get_or_404(divisions, id),
        'Divisi',
        'Divisi masih dipakai program, tidak bisa dihapus.',
    )

@app.route('/programs', methods=['POST'])
@login_required
def create_program():
    f = request.form
    nama = f.get('nama_program', '').strip()
    pid = ke_int(f.get('period_id'))
    did = ke_int(f.get('division_id'))
    target = ke_int(f.get('target_peserta'), default=0)
    anggaran = ke_desimal(f.get('anggaran_rencana'), default=Decimal('0'))
    tgl_mulai = ke_tanggal(f.get('tanggal_mulai'))
    tgl_selesai = ke_tanggal(f.get('tanggal_selesai'))
    status = f.get('status') or 'planned'

    if status not in ('planned', 'ongoing', 'completed'):
        status = 'planned'

    if not nama:
        flash('Nama program wajib diisi.')
    elif not pid or not did or not db.session.get(periods, pid) or not db.session.get(divisions, did):
        flash('Pilih periode dan divisi yang valid.')
    elif target is None or target < 0 or anggaran is None:
        flash('Target dan anggaran harus angka, tidak boleh negatif.')
    elif tgl_mulai and tgl_selesai and tgl_selesai < tgl_mulai:
        flash('Tanggal selesai tidak boleh lebih awal dari tanggal mulai.')
    else:
        db.session.add(programs(
            period_id=pid,
            division_id=did,
            nama_program=nama,
            deskripsi=f.get('deskripsi', '').strip(),
            target_peserta=target,
            anggaran_rencana=anggaran,
            tanggal_mulai=tgl_mulai,
            tanggal_selesai=tgl_selesai,
            status=status,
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
        nama = f.get('nama_program', '').strip()
        pid = ke_int(f.get('period_id'))
        did = ke_int(f.get('division_id'))
        target = ke_int(f.get('target_peserta'), default=0)
        anggaran = ke_desimal(f.get('anggaran_rencana'), default=Decimal('0'))
        tgl_mulai = ke_tanggal(f.get('tanggal_mulai'))
        tgl_selesai = ke_tanggal(f.get('tanggal_selesai'))
        status = f.get('status') or 'planned'

        if status not in ('planned', 'ongoing', 'completed'):
            status = 'planned'

        if not nama:
            flash('Nama program wajib diisi.')
        elif not pid or not did or not db.session.get(periods, pid) or not db.session.get(divisions, did):
            flash('Pilih periode dan divisi yang valid.')
        elif target is None or target < 0 or anggaran is None:
            flash('Target peserta dan anggaran harus angka, tidak boleh negatif.')
        elif tgl_mulai and tgl_selesai and tgl_selesai < tgl_mulai:
            flash('Tanggal selesai tidak boleh lebih awal dari tanggal mulai.')
        else:
            p.period_id = pid
            p.division_id = did
            p.nama_program = nama
            p.deskripsi = f.get('deskripsi', '').strip()
            p.target_peserta = target
            p.anggaran_rencana = anggaran
            p.tanggal_mulai = tgl_mulai
            p.tanggal_selesai = tgl_selesai
            p.status = status
            db.session.commit()
            flash('Program diperbarui.')
            return redirect(url_for('dashboard'))
    return render_template(
        'edit_program.html', p=p,
        period_list=periods.query.order_by(periods.id.desc()).all(),
        division_list=divisions.query.order_by(divisions.nama_divisi).all(),
    )


@app.route('/programs/<int:id>/delete', methods=['POST'])
@login_required
def delete_program(id):
    return hapus(
        db.get_or_404(programs, id),
        'Program',
        'Program masih dipakai evaluasi, tidak bisa dihapus.',
    )

@app.route('/evaluations', methods=['POST'])
@login_required
def create_evaluation():
    f = request.form
    prog_id = ke_int(f.get('program_id'))
    capaian = ke_int(f.get('realisasi_capaian'), default=0)
    anggaran = ke_desimal(f.get('realisasi_anggaran'), default=Decimal('0'))
    tgl_eval = ke_tanggal(f.get('tanggal_evaluasi')) or date.today()

    if not prog_id or not db.session.get(programs, prog_id):
        flash('Pilih program yang valid.')
        return redirect(url_for('dashboard'))

    kembali = redirect(url_for('detail_program', id=prog_id))
    if capaian is None or capaian < 0 or anggaran is None:
        flash('Capaian dan anggaran harus angka, tidak boleh negatif.')
        return kembali

    db.session.add(evaluations(
        program_id=prog_id,
        realisasi_capaian=capaian,
        realisasi_anggaran=anggaran,
        tanggal_evaluasi=tgl_eval,
        kendala=f.get('kendala', '').strip(),
        hasil_kegiatan=f.get('hasil_kegiatan', '').strip(),
    ))
    db.session.commit()
    flash('Evaluasi ditambahkan.')
    return kembali


@app.route('/evaluations/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_evaluation(id):
    e = db.get_or_404(evaluations, id)
    if request.method == 'POST':
        f = request.form
        capaian = ke_int(f.get('realisasi_capaian'), default=0)
        anggaran = ke_desimal(f.get('realisasi_anggaran'), default=Decimal('0'))
        tgl_eval = ke_tanggal(f.get('tanggal_evaluasi')) or e.tanggal_evaluasi

        if capaian is None or capaian < 0 or anggaran is None:
            flash('Capaian dan anggaran harus angka, tidak boleh negatif.')
        else:
            e.realisasi_capaian = capaian
            e.realisasi_anggaran = anggaran
            e.tanggal_evaluasi = tgl_eval
            e.kendala = f.get('kendala', '').strip()
            e.hasil_kegiatan = f.get('hasil_kegiatan', '').strip()
            db.session.commit()
            flash('Evaluasi diperbarui.')
            return redirect(url_for('detail_program', id=e.program_id))
    return render_template('edit_evaluation.html', e=e)


@app.route('/evaluations/<int:id>/delete', methods=['POST'])
@login_required
def delete_evaluation(id):
    e = db.get_or_404(evaluations, id)
    pid = e.program_id
    db.session.delete(e)
    db.session.commit()
    flash('Evaluasi dihapus.')
    return redirect(url_for('detail_program', id=pid))


@app.route('/evaluasi')
@login_required
def evaluasi():
    program_list = programs.query.order_by(programs.id.desc()).all()
    daftar = [
        {
            'id': p.id,
            'nama': p.nama_program,
        }
        for p in program_list
    ]

    pid = ke_int(request.args.get('id'))
    p = db.session.get(programs, pid) if pid else (program_list[0] if program_list else None)
    selected = None
    if p:
        selected = {
            'id': p.id,
            'nama': p.nama_program,
            'divisi': p.division.nama_divisi if p.division else '-',
            'jadwal': (
                f"{p.tanggal_mulai.strftime('%d %b %Y') if p.tanggal_mulai else '-'}"
                f" s/d "
                f"{p.tanggal_selesai.strftime('%d %b %Y') if p.tanggal_selesai else '-'}"
            ),
            'anggaran': p.anggaran_rencana or 0,
            'status': p.status or 'planned',
            'indikator': [('Peserta', p.target_peserta or 0)],
        }

    return render_template('evalusai.html', daftar=daftar, p=selected)


@app.route('/evaluasi/<int:pid>', methods=['POST'])
@login_required
def kirim_evaluasi(pid):
    p = db.get_or_404(programs, pid)
    realisasi = ke_int(request.form.get('real0'), default=0)
    real_anggaran = ke_desimal(request.form.get('real_anggaran'), default=Decimal('0'))

    if realisasi is None or realisasi < 0 or real_anggaran is None:
        flash('Realisasi dan anggaran harus berupa angka yang valid.')
        return redirect(url_for('evaluasi', id=pid))

    db.session.add(evaluations(
        program_id=p.id,
        realisasi_capaian=realisasi,
        realisasi_anggaran=real_anggaran,
        tanggal_evaluasi=date.today(),
        kendala=request.form.get('kendala', '').strip(),
        hasil_kegiatan=request.form.get('faktor', '').strip(),
    ))
    db.session.commit()
    flash('Evaluasi berhasil disimpan.')
    return redirect(url_for('detail_program', id=pid))

@app.route('/programs/<int:id>')
@login_required
def detail_program(id):
    p = db.get_or_404(programs, id)
    evals = sorted(p.evaluation or [], key=lambda e: e.id or 0)
    capaian = (evals[-1].realisasi_capaian or 0) if evals else 0
    total_real = sum((e.realisasi_anggaran or 0) for e in evals)
    target = p.target_peserta or 0
    rencana = p.anggaran_rencana or 0

    return render_template(
        'detail_program.html', p=p, evals=evals,
        capaian=capaian, total_real=total_real,
        capaian_pct=round(capaian / target * 100, 1) if target else 0,
        serapan_pct=round(float(total_real) / float(rencana) * 100, 1) if rencana else 0,
        status=hitung_status_proker(p),
    )

@app.route('/analisis')
@login_required
def halaman_analisis():
    pid = ke_int(request.args.get('period_id'))
    did = ke_int(request.args.get('division_id'))

    try:
        hasil = analisis(ambil_data_evaluasi(pid, did))
    except Exception:
        app.logger.exception('Intelligence Engine gagal memproses data')
        flash('Analisis gagal diproses.')
        return redirect(url_for('dashboard'))

    return render_template(
        'analisis.html', hasil=hasil, pid=pid, did=did,
        period_list=periods.query.order_by(periods.id.desc()).all(),
        division_list=divisions.query.order_by(divisions.nama_divisi).all(),
    )

if __name__ == '__main__':
    app.run(debug=True)