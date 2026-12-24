import os
from functools import wraps
from datetime import timedelta, datetime, date
from decimal import Decimal, InvalidOperation
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from models import (
    db,
    periods,
    divisions,
    division_members,
    programs,
    evaluations,
    recommendation_decisions,
    users,
)
from data_evaluasi import ambil_data_evaluasi
from engine import analisis

load_dotenv()

app = Flask(__name__)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

database_url = (os.getenv('DATABASE_URL') or '').strip()
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql+psycopg2://', 1)
elif database_url.startswith('postgresql://'):
    database_url = database_url.replace('postgresql://', 'postgresql+psycopg2://', 1)
elif database_url.startswith('postgresql+psycopg://'):
    database_url = database_url.replace('postgresql+psycopg://', 'postgresql+psycopg2://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url or None
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY') or 'dev-secret-prisma'

db.init_app(app)

if os.getenv('RUN_DB_CREATE_ALL') == '1' and app.config['SQLALCHEMY_DATABASE_URI']:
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


def hapus(obj, label, pesan_fk, anchor=''):
    try:
        db.session.delete(obj)
        db.session.commit()
        flash(f'{label} berhasil dihapus.')
    except IntegrityError:
        db.session.rollback()
        flash(pesan_fk)
    return redirect(url_for('dashboard') + anchor)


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


@app.route("/")
def index():
    return render_template("landing.html", is_logged_in=bool(session.get("user_id")))


@app.route("/masuk")
def masuk():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET' and session.get('user_id'):
        return redirect(url_for('dashboard'))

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

        flash('Username atau password salah.')
        return render_template('index.html')

    return render_template('index.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    period_list = periods.query.order_by(periods.id.desc()).all()
    division_list = divisions.query.order_by(divisions.nama_divisi.asc()).all()
    member_list = division_members.query.order_by(division_members.nama.asc()).all()
    program_list = programs.query.order_by(programs.id.desc()).all()
    eval_list = evaluations.query.order_by(evaluations.id.desc()).all()
    recommendation_decision_map = {
        decision.program_id: decision.status
        for decision in recommendation_decisions.query.all()
    }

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
        members=member_list,
        programs=program_list,
        evaluations=eval_list,
        recommendation_decision_map=recommendation_decision_map,
        ringkasan=ringkasan,
        total_anggaran=total_anggaran,
        total_realisasi=total_realisasi,
        serapan_pct=serapan_pct,
    )


# === PERIODS ===
@app.route('/periods', methods=['POST'])
@login_required
def create_period():
    nama = request.form.get('nama_periode', '').strip()
    mulai = ke_int(request.form.get('tahun_mulai'))
    selesai = ke_int(request.form.get('tahun_selesai'))
    tgl_mulai = ke_tanggal(request.form.get('tanggal_mulai'))
    tgl_selesai = ke_tanggal(request.form.get('tanggal_selesai'))
    ketua_id = ke_int(request.form.get('ketua_id'))
    if mulai is None and tgl_mulai:
        mulai = tgl_mulai.year
    if selesai is None and tgl_selesai:
        selesai = tgl_selesai.year
    is_active = bool(request.form.get('is_active'))

    if not nama:
        flash('Nama periode wajib diisi.')
        return redirect(url_for('dashboard') + '#periode')

    if (mulai is not None and selesai is not None) and selesai < mulai:
        flash('Tahun selesai tidak boleh lebih kecil dari tahun mulai.')
        return redirect(url_for('dashboard') + '#periode')

    valid_ketua_id = ketua_id if (ketua_id and db.session.get(division_members, ketua_id)) else None

    baru = periods(
        nama_periode=nama,
        tahun_mulai=mulai,
        tahun_selesai=selesai,
        ketua_id=valid_ketua_id,
        is_active=is_active,
    )
    db.session.add(baru)
    db.session.flush()

    if is_active:
        periods.query.filter(periods.id != baru.id).update({'is_active': False})

    db.session.commit()
    flash('Periode ditambahkan.')
    return redirect(url_for('dashboard') + '#periode')


@app.route('/periods/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_period(id):
    p = db.get_or_404(periods, id)

    anggota_list = (
        division_members.query
        .filter_by(period_id=p.id)
        .order_by(division_members.nama.asc())
        .all()
    )
    if not anggota_list:
        anggota_list = division_members.query.order_by(division_members.nama.asc()).all()

    default_ketua = None
    for m in anggota_list:
        nama_div = (m.division.nama_divisi or '').lower() if m.division else ''
        jab = (m.jabatan or '').lower()
        if 'bph' in nama_div and 'ketua' in jab and m.period_id == p.id:
            default_ketua = m
            break
    if not default_ketua:
        for m in anggota_list:
            nama_div = (m.division.nama_divisi or '').lower() if m.division else ''
            jab = (m.jabatan or '').lower()
            if 'bph' in nama_div and 'ketua' in jab:
                default_ketua = m
                break

    selected_ketua_id = p.ketua_id or (default_ketua.id if default_ketua else None)

    if request.method == 'POST':
        nama = request.form.get('nama_periode', '').strip()
        mulai = ke_int(request.form.get('tahun_mulai'))
        selesai = ke_int(request.form.get('tahun_selesai'))
        ketua_id = ke_int(request.form.get('ketua_id'))

        if not nama or mulai is None or selesai is None or selesai < mulai:
            flash('Isi nama dan tahun dengan benar.')
        else:
            p.nama_periode = nama
            p.tahun_mulai = mulai
            p.tahun_selesai = selesai
            p.ketua_id = ketua_id if (ketua_id and db.session.get(division_members, ketua_id)) else None
            p.is_active = bool(request.form.get('is_active'))
            if p.is_active:
                periods.query.filter(periods.id != p.id).update({'is_active': False})
            db.session.commit()
            flash('Periode diperbarui.')
            return redirect(url_for('dashboard') + '#periode')

    return render_template(
        'edit_period.html',
        p=p,
        anggota_list=anggota_list,
        selected_ketua_id=selected_ketua_id,
    )


@app.route('/periods/<int:id>/delete', methods=['POST'])
@login_required
def delete_period(id):
    return hapus(
        db.get_or_404(periods, id),
        'Periode',
        'Periode masih dipakai program, tidak bisa dihapus.',
        anchor='#periode',
    )


# === DIVISIONS ===
@app.route('/divisions', methods=['POST'])
@login_required
def create_division():
    nama = request.form.get('nama_divisi', '').strip()
    if not nama:
        flash('Nama divisi wajib diisi.')
        return redirect(url_for('dashboard') + '#divisi')
    if divisions.query.filter_by(nama_divisi=nama).first():
        flash('Nama divisi sudah ada.')
        return redirect(url_for('dashboard') + '#divisi')

    db.session.add(divisions(
        nama_divisi=nama,
        deskripsi=request.form.get('deskripsi', '').strip(),
    ))
    db.session.commit()
    flash('Divisi ditambahkan.')
    return redirect(url_for('dashboard') + '#divisi')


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
            return redirect(url_for('dashboard') + '#divisi')
    return render_template('edit_division.html', d=d)


@app.route('/divisions/<int:id>/delete', methods=['POST'])
@login_required
def delete_division(id):
    return hapus(
        db.get_or_404(divisions, id),
        'Divisi',
        'Divisi masih dipakai program, tidak bisa dihapus.',
        anchor='#divisi',
    )


# === DIVISION MEMBERS ===
@app.route('/divisions/members/create', methods=['POST'])
@login_required
def create_division_member():
    f = request.form
    did = ke_int(f.get('division_id'))
    pid = ke_int(f.get('period_id'))
    nama = f.get('nama', '').strip()
    jabatan = f.get('jabatan', '').strip() or 'Anggota'
    peran = f.get('peran_akses', 'Anggota').strip()
    if peran not in ('Kepala', 'Anggota'):
        peran = 'Anggota'

    if not did or not db.session.get(divisions, did):
        flash('Divisi tidak valid.')
        return redirect(url_for('dashboard') + '#divisi')
    if not nama:
        flash('Nama anggota wajib diisi.')
        return redirect(url_for('dashboard') + '#divisi')

    valid_pid = pid if (pid and db.session.get(periods, pid)) else None

    db.session.add(division_members(
        division_id=did,
        period_id=valid_pid,
        nama=nama,
        jabatan=jabatan,
        peran_akses=peran,
    ))
    db.session.commit()
    flash('Anggota ditambahkan.')
    if valid_pid:
        return redirect(url_for('dashboard', period_id=valid_pid) + '#divisi')
    return redirect(url_for('dashboard') + '#divisi')


@app.route('/divisions/members/<int:id>/edit', methods=['POST'])
@login_required
def edit_division_member(id):
    m = db.get_or_404(division_members, id)
    f = request.form
    nama = f.get('nama', '').strip()
    jabatan = f.get('jabatan', '').strip() or 'Anggota'
    peran = f.get('peran_akses', 'Anggota').strip()
    pid = ke_int(f.get('period_id'))
    did = ke_int(f.get('division_id'))

    if not nama:
        flash('Nama anggota wajib diisi.')
        return redirect(url_for('dashboard') + '#divisi')

    m.nama = nama
    m.jabatan = jabatan
    m.peran_akses = peran if peran in ('Kepala', 'Anggota') else 'Anggota'
    if did and db.session.get(divisions, did):
        m.division_id = did
    if pid and db.session.get(periods, pid):
        m.period_id = pid

    db.session.commit()
    flash('Anggota diperbarui.')
    if m.period_id:
        return redirect(url_for('dashboard', period_id=m.period_id) + '#divisi')
    return redirect(url_for('dashboard') + '#divisi')


@app.route('/divisions/members/<int:id>/delete', methods=['POST'])
@login_required
def delete_division_member(id):
    m = db.get_or_404(division_members, id)
    pid = m.period_id
    periods.query.filter_by(ketua_id=m.id).update({'ketua_id': None})
    db.session.delete(m)
    db.session.commit()
    flash('Anggota dihapus.')
    if pid:
        return redirect(url_for('dashboard', period_id=pid) + '#divisi')
    return redirect(url_for('dashboard') + '#divisi')


# === PROGRAMS ===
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
    return redirect(url_for('dashboard') + '#program')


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
            return redirect(url_for('dashboard') + '#program')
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
        anchor='#program',
    )


@app.route('/programs/<int:id>/recommendation-decision', methods=['POST'])
@login_required
def set_recommendation_decision(id):
    program = db.get_or_404(programs, id)
    decision_status = request.form.get('decision', '').strip()
    raw_period_id = request.form.get('period_id', '').strip()
    period_id = ke_int(raw_period_id)

    if program.status != 'completed' or decision_status not in ('accepted', 'rejected'):
        flash('Keputusan rekomendasi tidak valid.')
    else:
        decision = db.session.get(recommendation_decisions, program.id)
        if decision is None:
            decision = recommendation_decisions(
                program_id=program.id,
                status=decision_status,
            )
            db.session.add(decision)
        else:
            decision.status = decision_status

        db.session.commit()
        flash('Rekomendasi diterima.' if decision_status == 'accepted' else 'Rekomendasi ditolak.')

    if raw_period_id and (not period_id or not db.session.get(periods, period_id)):
        period_id = program.period_id
    dashboard_url = url_for('dashboard', period_id=period_id) if period_id else url_for('dashboard')
    return redirect(dashboard_url + '#rekomendasi')


# === EVALUATIONS ===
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
    completed_query = (
        programs.query
        .filter(programs.status == 'completed')
        .order_by(programs.id.desc())
        .all()
    )

    completed_programs = []
    for prog in completed_query:
        evals = sorted(prog.evaluation or [], key=lambda e: e.id or 0)
        latest_ev = evals[-1] if evals else None

        if prog.tanggal_mulai and prog.tanggal_selesai:
            jadwal = (
                f"{prog.tanggal_mulai.strftime('%d %b %Y')} "
                f"s/d {prog.tanggal_selesai.strftime('%d %b %Y')}"
            )
        elif prog.tanggal_mulai:
            jadwal = prog.tanggal_mulai.strftime('%d %b %Y')
        else:
            jadwal = 'Sepanjang periode'

        completed_programs.append({
            'id': prog.id,
            'nama': prog.nama_program,
            'divisi': prog.division.nama_divisi if prog.division else '-',
            'jadwal': jadwal,
            'anggaran': float(prog.anggaran_rencana or 0),
            'status': str(prog.status or 'completed'),
            'indikator': [('Peserta', prog.target_peserta or 0)],
            'sudah_dievaluasi': len(evals) > 0,
            'evaluation': [
                {
                    'id': e.id,
                    'tanggal_evaluasi': e.tanggal_evaluasi.strftime('%d %b %Y') if e.tanggal_evaluasi else '',
                    'realisasi_capaian': e.realisasi_capaian or 0,
                    'realisasi_anggaran': float(e.realisasi_anggaran or 0),
                    'hasil_kegiatan': e.hasil_kegiatan or '',
                    'kendala': e.kendala or '',
                }
                for e in evals
            ],
            'latest_evaluation': (
                {
                    'id': latest_ev.id,
                    'tanggal_evaluasi': latest_ev.tanggal_evaluasi.strftime('%d %b %Y') if latest_ev.tanggal_evaluasi else '',
                    'realisasi_capaian': latest_ev.realisasi_capaian or 0,
                    'realisasi_anggaran': float(latest_ev.realisasi_anggaran or 0),
                    'hasil_kegiatan': latest_ev.hasil_kegiatan or '',
                    'kendala': latest_ev.kendala or '',
                }
                if latest_ev else None
            ),
        })

    pid = ke_int(request.args.get('id'))
    selected = next((x for x in completed_programs if x['id'] == pid), None)
    if selected is None and completed_programs:
        selected = completed_programs[0]

    daftar = [{'id': x['id'], 'nama': x['nama']} for x in completed_programs]

    return render_template(
        'evaluasi.html',
        completed_programs=completed_programs,
        daftar=daftar,
        p=selected,
    )


@app.route('/evaluasi/<int:pid>', methods=['POST'])
@login_required
def kirim_evaluasi(pid):
    p = db.get_or_404(programs, pid)
    realisasi = ke_int(request.form.get('real0'), default=0)
    real_anggaran = ke_desimal(request.form.get('real_anggaran'), default=Decimal('0'))

    if realisasi is None or realisasi < 0 or real_anggaran is None:
        flash('Realisasi dan anggaran harus berupa angka yang valid.')
        return redirect(url_for('evaluasi'))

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
    return redirect(url_for('evaluasi'))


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
    if pid:
        return redirect(url_for('dashboard', period_id=pid) + '#analisis')
    return redirect(url_for('dashboard') + '#analisis')


@app.route('/rekomendasi')
@login_required
def halaman_rekomendasi():
    pid = ke_int(request.args.get('period_id'))
    if pid:
        return redirect(url_for('dashboard', period_id=pid) + '#rekomendasi')
    return redirect(url_for('dashboard') + '#rekomendasi')


if __name__ == '__main__':
    app.run(debug=True)