def analisis(rows):
    program = []
    ringkasan = {'total_program': len(rows), 'tercapai': 0, 'sebagian': 0,
                 'belum_tercapai': 0, 'perlu_evaluasi': 0}

    for r in rows:
        rekomendasi = []
        capaian = r['capaian_pct'] or 0
        serapan = r['serapan_pct'] or 0

        if r['jumlah_evaluasi'] == 0:
            status = 'Perlu Evaluasi'
            ringkasan['perlu_evaluasi'] += 1
            rekomendasi.append('Program belum dievaluasi, segera isi evaluasi.')
        elif capaian >= 100:
            status = 'Tercapai'
            ringkasan['tercapai'] += 1
        elif capaian > 0:
            status = 'Sebagian'
            ringkasan['sebagian'] += 1
            rekomendasi.append('Capaian belum penuh, tinjau kendala yang dilaporkan.')
        else:
            status = 'Belum Tercapai'
            ringkasan['belum_tercapai'] += 1
            rekomendasi.append('Capaian nol, perlu evaluasi menyeluruh.')

        if serapan > 100:
            rekomendasi.append('Anggaran terpakai melebihi rencana.')

        program.append({
            'program_id': r['program_id'],
            'nama_program': r['nama_program'],
            'status': status,
            'rekomendasi': rekomendasi,
        })

    return {'ringkasan': ringkasan, 'program': program}