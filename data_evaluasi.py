from sqlalchemy.orm import selectinload
from models import programs


def _f(angka):
    return float(angka) if angka is not None else 0.0


def ambil_data_evaluasi(period_id=None, division_id=None, program_id=None):
    """Satu baris per program: rencana + hasil evaluasi, siap dianalisis."""
    q = programs.query.options(
        selectinload(programs.period),
        selectinload(programs.division),
        selectinload(programs.evaluation),
    )
    if period_id:
        q = q.filter(programs.period_id == period_id)
    if division_id:
        q = q.filter(programs.division_id == division_id)
    if program_id:
        q = q.filter(programs.id == program_id)

    hasil = []
    for p in q.order_by(programs.id).all():
        evals = sorted(p.evaluation or [], key=lambda e: e.id or 0)
        terakhir = evals[-1] if evals else None

        target = p.target_peserta or 0
        rencana = _f(p.anggaran_rencana)
        capaian = (terakhir.realisasi_capaian or 0) if terakhir else 0
        terpakai = sum(_f(e.realisasi_anggaran) for e in evals)

        hasil.append({
            'program_id': p.id,
            'nama_program': p.nama_program,
            'period_id': p.period_id,
            'periode': p.period.nama_periode,
            'division_id': p.division_id,
            'divisi': p.division.nama_divisi,
            'status_rencana': p.status,
            'target_peserta': target,
            'anggaran_rencana': rencana,
            'jumlah_evaluasi': len(evals),
            'realisasi_capaian': capaian,
            'realisasi_anggaran': terpakai,
            'capaian_pct': round(capaian / target * 100, 1) if target else None,
            'serapan_pct': round(terpakai / rencana * 100, 1) if rencana else None,
            'tanggal_evaluasi_terakhir': (
                terakhir.tanggal_evaluasi.isoformat()
                if terakhir and terakhir.tanggal_evaluasi else None
            ),
            'kendala': (terakhir.kendala or '') if terakhir else '',
            'hasil_kegiatan': (terakhir.hasil_kegiatan or '') if terakhir else '',
        })
    return hasil