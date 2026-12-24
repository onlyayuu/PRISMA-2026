from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class periods(db.Model):
    __tablename__ = "periods"
    id = db.Column(db.Integer, primary_key=True)
    nama_periode = db.Column(db.String(50), nullable=False)
    tahun_mulai = db.Column(db.Integer)
    tahun_selesai = db.Column(db.Integer)
    ketua_id = db.Column(
        db.Integer,
        db.ForeignKey("division_members.id", use_alter=True, name="fk_periods_ketua_id"),
        nullable=True,
    )
    is_active = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    ketua = db.relationship("division_members", foreign_keys=[ketua_id], post_update=True)

class divisions(db.Model):
    __tablename__ = "divisions"
    id = db.Column(db.Integer, primary_key=True)
    nama_divisi = db.Column(db.String(100), unique=True, nullable=False)
    deskripsi = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

class division_members(db.Model):
    __tablename__ = "division_members"
    id = db.Column(db.Integer, primary_key=True)
    period_id = db.Column(db.Integer, db.ForeignKey("periods.id"), nullable=True)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    nama = db.Column(db.String(100), nullable=False)
    jabatan = db.Column(db.String(100), default="Anggota")
    peran_akses = db.Column(db.String(30), default="Anggota")  # "Kepala" | "Anggota"
    created_at = db.Column(db.DateTime, default=datetime.now)

    period = db.relationship(
        "periods",
        foreign_keys=[period_id],
        backref=db.backref("division_member", foreign_keys=[period_id]),
    )
    division = db.relationship("divisions", backref="members")
    user = db.relationship("users", backref="division_memberships")

class programs(db.Model):
    __tablename__ = "programs"
    id = db.Column(db.Integer, primary_key=True)
    period_id = db.Column(db.Integer, db.ForeignKey("periods.id"), nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False)
    nama_program = db.Column(db.String(150), nullable=False)
    deskripsi = db.Column(db.Text)
    target_peserta = db.Column(db.Integer, default=0)
    anggaran_rencana = db.Column(db.Numeric(15, 2), default=0)
    tanggal_mulai = db.Column(db.Date)
    tanggal_selesai = db.Column(db.Date)
    status = db.Column(
        db.Enum("planned", "ongoing", "completed", name="status_program"),
        default="planned",
    )
    created_at = db.Column(db.DateTime, default=datetime.now)

    period = db.relationship("periods", backref="program")
    division = db.relationship("divisions", backref="program")
    recommendation_decision = db.relationship(
        "recommendation_decisions",
        back_populates="program",
        uselist=False,
        cascade="all, delete-orphan",
    )

class recommendation_decisions(db.Model):
    __tablename__ = "recommendation_decisions"
    program_id = db.Column(
        db.Integer,
        db.ForeignKey("programs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    status = db.Column(db.String(20), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    program = db.relationship("programs", back_populates="recommendation_decision")

class evaluations(db.Model):
    __tablename__ = "evaluations"
    id = db.Column(db.Integer, primary_key=True)
    program_id = db.Column(db.Integer, db.ForeignKey("programs.id"), nullable=False)
    realisasi_capaian = db.Column(db.Integer, default=0)
    realisasi_anggaran = db.Column(db.Numeric(15, 2), default=0)
    tanggal_evaluasi = db.Column(db.Date)
    kendala = db.Column(db.Text)
    hasil_kegiatan = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    program = db.relationship("programs", backref="evaluation")

class users(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user")
    created_at = db.Column(db.DateTime, default=datetime.now)