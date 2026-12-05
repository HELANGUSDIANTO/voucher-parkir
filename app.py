# ============================================================
# APLIKASI VOUCHER PARKIR 
# Fitur: CRUD Voucher, Auto Expired, QR Code, Export PDF/Excel
# ============================================================

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, send_file, jsonify, Response)
from flask_login import (LoginManager, UserMixin, login_user,
                         login_required, logout_user, current_user)
import sqlite3
import os
import io
import base64
import qrcode
from datetime import datetime, timedelta
from io import BytesIO
from fpdf import FPDF
import pandas as pd
from werkzeug.security import generate_password_hash, check_password_hash

# ============================================================
# KONFIGURASI
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.db')

app = Flask(__name__)
app.secret_key = 'voucher-parkir-sinta3-2026'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


# ============================================================
# MODEL USER
# ============================================================
class User(UserMixin):
    def __init__(self, id, username, role):
        self.id = id
        self.username = username
        self.role = role


@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    if user:
        return User(user[0], user[1], user[3])
    return None


# ============================================================
# KONEKSI DATABASE
# ============================================================
def get_db():
    """Buka koneksi database"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def catat_log(aksi, detail=""):
    """Mencatat aktivitas user ke database"""
    try:
        conn = get_db()
        c = conn.cursor()
        
        # Ambil IP address
        ip = request.remote_addr if request else '0.0.0.0'
        
        # Ambil waktu sekarang
        waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Cek user
        if current_user.is_authenticated:
            user_id = current_user.id
            username = current_user.username
        else:
            user_id = None
            username = 'Anonim'
        
        # Simpan ke database
        c.execute('''INSERT INTO log_aktivitas 
                    (user_id, username, aksi, detail, ip_address, waktu)
                    VALUES (?, ?, ?, ?, ?, ?)''', (user_id, username, aksi, detail, ip, waktu))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error mencatat log: {e}")



# ============================================================
# INISIALISASI DATABASE
# ============================================================
def init_db():
    """Buat tabel jika belum ada"""
    conn = get_db()
    c = conn.cursor()

    
    # Tabel users
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'admin'
    )''')

    # Tabel voucher
    c.execute('''CREATE TABLE IF NOT EXISTS voucher (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nama_pasien TEXT NOT NULL,
        no_plat TEXT NOT NULL,
        ruangan TEXT NOT NULL,
        jenis_kendaraan TEXT NOT NULL,
        tgl_mulai TEXT NOT NULL,
        tgl_akhir TEXT NOT NULL,
        total_hari INTEGER NOT NULL,
        total_harga INTEGER NOT NULL,
        status TEXT DEFAULT 'aktif',
        qr_code TEXT,
        created_by INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Tabel pembayaran
    c.execute('''CREATE TABLE IF NOT EXISTS pembayaran (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        voucher_id INTEGER NOT NULL,
        jumlah INTEGER NOT NULL,
        tgl_bayar TEXT NOT NULL,
        metode TEXT NOT NULL,
        keterangan TEXT,
        FOREIGN KEY (voucher_id) REFERENCES voucher (id)
    )''')

    # Tabel settings
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')

    # Default admin
    c.execute("SELECT * FROM users WHERE username = 'admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                  ('admin', generate_password_hash('admin123'), 'admin'))

    # Default settings
    default_settings = [
        ('tarif_motor', '7500'),
        ('tarif_mobil', '11000'),
        ('maks_hari', '5'),
    ]
    for key, value in default_settings:
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                  (key, value))

    conn.commit()
    conn.close()
    print("✅ Database siap!")


# Panggil inisialisasi
init_db()


# FUNGSI BANTU
def get_setting(key):
    """Ambil setting dari database"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = ?", (key,))
    result = c.fetchone()
    conn.close()
    return result['value'] if result else None


def hitung_harga(jenis_kendaraan, hari):
    """Hitung total harga berdasarkan jenis dan hari"""
    if jenis_kendaraan == 'motor':
        tarif = int(get_setting('tarif_motor'))
    else:
        tarif = int(get_setting('tarif_mobil'))
    return hari * tarif


def validasi_hari(hari):
    """Validasi 1 <= hari <= maks_hari"""
    maks_hari = int(get_setting('maks_hari'))
    return 1 <= hari <= maks_hari


def generate_qr(data):
    """Generate QR code -> base64 string"""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()


def cek_voucher_expired():
    """Update status voucher yang sudah lewat tanggal akhir"""
    try:
        conn = get_db()
        c = conn.cursor()
        sekarang = datetime.now().strftime("%Y-%m-%d %H:%M")
        c.execute("""
            UPDATE voucher SET status = 'expired'
            WHERE status = 'aktif' AND tgl_akhir < ?
        """, (sekarang,))
        jumlah = c.rowcount
        conn.commit()
        conn.close()
        if jumlah > 0:
            print(f"✅ {jumlah} voucher expired otomatis diupdate")
    except Exception as e:
        print(f"❌ Error cek expired: {e}")


# ============================================================
# ROUTES - AUTH
# ============================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            user_obj = User(user['id'], user['username'], user['role'])
            catat_log('LOGIN', f'User {username} berhasil login')
            login_user(user_obj, remember=True)
            flash(f'✅ Selamat datang, {username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('❌ Username atau password salah!', 'error')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ============== ROUTES - KELOLA USER ==============
@app.route('/kelola-user', methods=['GET', 'POST'])
@login_required
def kelola_user():
    """Halaman kelola user (hanya admin)"""
    if current_user.role != 'admin':
        flash('❌ Hanya admin yang bisa mengakses halaman ini!', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        # Proses tambah user baru
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        
        hashed_password = generate_password_hash(password)
        
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                      (username, hashed_password, role))
            conn.commit()
            flash(f'✅ User {username} berhasil ditambahkan!', 'success')
        except sqlite3.IntegrityError:
            flash('❌ Username sudah digunakan!', 'error')
        finally:
            conn.close()
        return redirect(url_for('kelola_user'))
    
    # Tampilkan daftar user
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, username, role FROM users ORDER BY id")
    users = c.fetchall()
    conn.close()
    
    return render_template('kelola_user.html', users=users)

@app.route('/hapus-user/<int:id>')
@login_required
def hapus_user(id):
    """Hapus user (hanya admin)"""
    if current_user.role != 'admin':
        flash('❌ Akses ditolak!', 'error')
        return redirect(url_for('index'))
    
    if id == current_user.id:
        flash('❌ Tidak bisa menghapus akun sendiri!', 'error')
        return redirect(url_for('kelola_user'))
    
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    
    flash('✅ User berhasil dihapus!', 'success')
    return redirect(url_for('kelola_user'))


# ============================================================
# ROUTES - VOUCHER
# ============================================================
@app.route('/')
@login_required
def index():
    """Halaman utama - voucher aktif"""
    cek_voucher_expired()
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM voucher WHERE status='aktif' ORDER BY id DESC")
    vouchers = c.fetchall()
    conn.close()
    return render_template('index.html', vouchers=vouchers)


@app.route('/tambah', methods=['GET', 'POST'])
@login_required
def tambah_voucher():
    """Tambah voucher baru"""
    if request.method == 'POST':
        nama = request.form['nama'].upper()
        plat = request.form['plat'].upper()
        ruangan = request.form['ruangan'].upper()
        jenis = request.form['jenis']
        hari = int(request.form['hari'])
        catat_log('TAMBAH VOUCHER', f'Menambah voucher a.n {nama} ({plat})')

        # Validasi
        if not validasi_hari(hari):
            flash(f'❌ Maksimal {get_setting("maks_hari")} hari!', 'error')
            return redirect(url_for('tambah_voucher'))

        # Hitung tanggal
        tgl_mulai = datetime.now().strftime("%Y-%m-%d %H:%M")
        tgl_akhir = (datetime.now() + timedelta(days=hari)).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).strftime("%Y-%m-%d %H:%M")

        # Hitung harga
        total_harga = hitung_harga(jenis, hari)

        # Generate QR Code
        qr_data = f"""VOUCHER PARKIR
Nama: {nama}
Plat: {plat}
Ruangan: {ruangan}
Berlaku: {tgl_mulai} - {tgl_akhir}"""
        qr_base64 = generate_qr(qr_data)

        # Simpan ke database
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO voucher 
                    (nama_pasien, no_plat, ruangan, jenis_kendaraan,
                     tgl_mulai, tgl_akhir, total_hari, total_harga, qr_code, created_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (nama, plat, ruangan, jenis, tgl_mulai, tgl_akhir,
                   hari, total_harga, qr_base64, current_user.id))
        conn.commit()
        conn.close()

        flash(f'✅ Voucher berhasil dibuat! Total: Rp {total_harga:,}', 'success')
        return redirect(url_for('index'))

    return render_template('tambah.html')


@app.route('/detail/<int:id>')
@login_required
def detail_voucher(id):
    """Detail voucher + QR Code"""
    cek_voucher_expired()
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM voucher WHERE id = ?", (id,))
    voucher = c.fetchone()

    c.execute("SELECT * FROM pembayaran WHERE voucher_id = ? ORDER BY id DESC", (id,))
    pembayaran = c.fetchall()
    conn.close()

    return render_template('detail.html', voucher=voucher, pembayaran=pembayaran)


@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_plat(id):
    """Edit nomor plat"""
    conn = get_db()
    c = conn.cursor()

    if request.method == 'POST':
        plat_baru = request.form['plat_baru'].upper()
        c.execute("UPDATE voucher SET no_plat = ? WHERE id = ?", (plat_baru, id))
        conn.commit()
        conn.close()
        flash('✅ Nomor plat berhasil diupdate!', 'success')
        catat_log('EDIT PLAT', f'Mengubah plat ID {id} menjadi {plat_baru}')
        return redirect(url_for('index'))

    c.execute("SELECT * FROM voucher WHERE id = ?", (id,))
    voucher = c.fetchone()
    conn.close()
    return render_template('edit.html', voucher=voucher)


@app.route('/perpanjang/<int:id>', methods=['POST'])
@login_required
def perpanjang(id):
    """Perpanjang masa langganan"""
    tambah_hari = int(request.form['tambah_hari'])
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM voucher WHERE id = ?", (id,))
    voucher = c.fetchone()

    if voucher:
        hari_lama = voucher['total_hari']
        hari_baru = hari_lama + tambah_hari
        maks_hari = int(get_setting('maks_hari'))

        if hari_baru > maks_hari:
            flash(f'❌ Total hari tidak boleh lebih dari {maks_hari}!', 'error')
            conn.close()
            return redirect(url_for('index'))

        # Hitung tanggal akhir baru
        tgl_akhir_lama = datetime.strptime(voucher['tgl_akhir'], "%Y-%m-%d %H:%M")
        tgl_akhir_baru = (tgl_akhir_lama + timedelta(days=tambah_hari)).replace(
            hour=0, minute=0, second=0
        )

        # Hitung harga tambahan
        harga_tambah = hitung_harga(voucher['jenis_kendaraan'], tambah_hari)
        total_harga_baru = voucher['total_harga'] + harga_tambah

        # Update voucher
        c.execute('''UPDATE voucher 
                    SET total_hari = ?, tgl_akhir = ?, total_harga = ?, status = 'aktif'
                    WHERE id = ?''',
                  (hari_baru, tgl_akhir_baru.strftime("%Y-%m-%d %H:%M"),
                   total_harga_baru, id))

        # Catat pembayaran
        c.execute('''INSERT INTO pembayaran 
                    (voucher_id, jumlah, tgl_bayar, metode, keterangan)
                    VALUES (?, ?, ?, ?, ?)''',
                  (id, harga_tambah, datetime.now().strftime("%Y-%m-%d %H:%M"),
                   'tunai', f'PERPANJANGAN {tambah_hari} HARI'))

        conn.commit()
        flash(f'✅ Diperpanjang {tambah_hari} hari. Total: Rp {harga_tambah:,}', 'success')

    conn.close()
    return redirect(url_for('index'))


@app.route('/hapus/<int:id>')
@login_required
def hapus_voucher(id):
    """Soft delete voucher"""
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE voucher SET status = 'expired' WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('✅ Voucher dinonaktifkan', 'success')
    catat_log('HAPUS VOUCHER', f'Menonaktifkan voucher ID {id}')
    return redirect(url_for('index'))


@app.route('/daftar')
@login_required
def daftar_semua():
    """Lihat semua voucher"""
    cek_voucher_expired()
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM voucher ORDER BY id DESC")
    vouchers = c.fetchall()
    conn.close()
    return render_template('daftar.html', vouchers=vouchers)


# ============================================================
# ROUTES - EXPORT
# ============================================================
@app.route('/export-excel')
@login_required
def export_excel():
    """Export ke Excel"""
    conn = get_db()
    query = """SELECT id, nama_pasien, no_plat, ruangan, jenis_kendaraan,
                      tgl_mulai, tgl_akhir, total_hari, total_harga, status
               FROM voucher ORDER BY id DESC"""
    df = pd.read_sql_query(query, conn)
    conn.close()

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Voucher Parkir', index=False)
        worksheet = writer.sheets['Voucher Parkir']
        for column in worksheet.columns:
            max_length = 0
            col_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            worksheet.column_dimensions[col_letter].width = max_length + 2

    output.seek(0)
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'laporan_parkir_{datetime.now().strftime("%Y%m%d")}.xlsx'
    )


@app.route('/export-pdf-filtered')
@login_required
def export_pdf_filtered():
    """Export PDF dengan filter"""
    try:
        search = request.args.get('search', '')
        status = request.args.get('status', 'all')
        jenis = request.args.get('jenis', 'all')

        # Query data
        conn = get_db()
        c = conn.cursor()
        query = "SELECT * FROM voucher WHERE 1=1"
        params = []

        if status != 'all':
            query += " AND status = ?"
            params.append(status)
        if jenis != 'all':
            query += " AND jenis_kendaraan = ?"
            params.append(jenis)
        if search:
            query += " AND (nama_pasien LIKE ? OR no_plat LIKE ?)"
            params.extend([f'%{search}%', f'%{search}%'])

        query += " ORDER BY id DESC"
        c.execute(query, params)
        vouchers = c.fetchall()
        conn.close()

        # Buat PDF
        pdf = FPDF()
        pdf.add_page()

        pdf.set_font('Arial', 'B', 16)
        pdf.cell(0, 10, 'LAPORAN VOUCHER PARKIR', 0, 1, 'C')
        pdf.set_font('Arial', 'I', 10)
        pdf.cell(0, 6, f'Dicetak: {datetime.now().strftime("%Y-%m-%d %H:%M")}', 0, 1, 'C')
        pdf.ln(5)

        pdf.set_font('Arial', 'B', 10)
        pdf.cell(0, 6, f'Filter: Status={status}, Jenis={jenis}, Search="{search}"', 0, 1)
        pdf.cell(0, 6, f'Total Data: {len(vouchers)}', 0, 1)
        pdf.ln(5)

        # Header tabel
        pdf.set_font('Arial', 'B', 8)
        pdf.set_fill_color(200, 220, 255)
        col_widths = [10, 35, 25, 20, 15, 25, 25, 30]
        headers = ['ID', 'Nama', 'Plat', 'Ruangan', 'Jenis', 'Mulai', 'Akhir', 'Harga']

        for i, header in enumerate(headers):
            pdf.cell(col_widths[i], 8, header, 1, 0, 'C', 1)
        pdf.ln()

        # Data
        pdf.set_font('Arial', '', 8)
        total_semua = 0
        for v in vouchers:
            if pdf.get_y() > 250:
                pdf.add_page()
                pdf.set_font('Arial', 'B', 8)
                pdf.set_fill_color(200, 220, 255)
                for i, header in enumerate(headers):
                    pdf.cell(col_widths[i], 8, header, 1, 0, 'C', 1)
                pdf.ln()
                pdf.set_font('Arial', '', 8)

            pdf.cell(col_widths[0], 6, str(v['id']), 1, 0, 'C')
            pdf.cell(col_widths[1], 6, v['nama_pasien'][:25], 1, 0, 'L')
            pdf.cell(col_widths[2], 6, v['no_plat'], 1, 0, 'L')
            pdf.cell(col_widths[3], 6, v['ruangan'], 1, 0, 'C')
            pdf.cell(col_widths[4], 6, v['jenis_kendaraan'], 1, 0, 'C')
            pdf.cell(col_widths[5], 6, v['tgl_mulai'][:10], 1, 0, 'C')
            pdf.cell(col_widths[6], 6, v['tgl_akhir'][:10], 1, 0, 'C')
            pdf.cell(col_widths[7], 6, f"Rp {v['total_harga']:,}", 1, 1, 'R')
            total_semua += v['total_harga']

        pdf.ln(5)
        pdf.set_font('Arial', 'B', 10)
        pdf.cell(0, 8, f'Total Keseluruhan: Rp {total_semua:,}', 0, 1, 'R')

        pdf_bytes = pdf.output(dest='S')

        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'laporan_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
        )

    except Exception as e:
        print(f"Error export PDF: {e}")
        flash(f'Gagal export PDF: {str(e)}', 'error')
        return redirect(url_for('daftar_semua'))


# ============================================================
# ROUTES - DASHBOARD
# ============================================================
@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard statistik"""
    cek_voucher_expired()
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT COUNT(*) as n FROM voucher WHERE status='aktif'")
    aktif = c.fetchone()['n']

    c.execute("SELECT COUNT(*) as n FROM voucher")
    total = c.fetchone()['n']

    c.execute("SELECT COALESCE(SUM(total_harga), 0) as n FROM voucher WHERE status='aktif'")
    pendapatan_aktif = c.fetchone()['n']

    c.execute("SELECT COALESCE(SUM(total_harga), 0) as n FROM voucher")
    total_pendapatan = c.fetchone()['n']

    # Grafik 7 hari
    hari_labels, hari_data = [], []
    for i in range(6, -1, -1):
        tgl = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        hari_labels.append((datetime.now() - timedelta(days=i)).strftime("%d/%m"))
        c.execute("SELECT COALESCE(SUM(total_harga), 0) as n FROM voucher WHERE date(tgl_mulai) = ?", (tgl,))
        hari_data.append(c.fetchone()['n'])

    # Grafik jenis kendaraan
    c.execute("SELECT jenis_kendaraan, COUNT(*) as n FROM voucher GROUP BY jenis_kendaraan")
    jenis_data = [(row['jenis_kendaraan'], row['n']) for row in c.fetchall()]

    conn.close()

    return render_template('dashboard.html',
                           aktif=aktif, total=total,
                           pendapatan_aktif=pendapatan_aktif,
                           total_pendapatan=total_pendapatan,
                           hari_labels=hari_labels, hari_data=hari_data,
                           jenis_data=jenis_data)


# ============================================================
# ROUTES - SETTINGS
# ============================================================
@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    """Pengaturan tarif"""
    if current_user.role != 'admin':
        flash('❌ Hanya admin yang bisa mengakses!', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        data = {
            'tarif_motor': request.form['tarif_motor'],
            'tarif_mobil': request.form['tarif_mobil'],
            'maks_hari': request.form['maks_hari'],
            'kapasitas_motor': request.form['kapasitas_motor'],
            'kapasitas_mobil': request.form['kapasitas_mobil']
     }
        conn = get_db()
        c = conn.cursor()
        for key, value in data.items():
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (value, key))
        conn.commit()
        conn.close()
        flash('✅ Pengaturan berhasil disimpan!', 'success')
        return redirect(url_for('settings'))

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT key, value FROM settings")
    settings_data = {row['key']: row['value'] for row in c.fetchall()}
    conn.close()
    
    return render_template('settings.html', settings=settings_data)


# ============================================================
# ROUTES - RIWAYAT
# ============================================================
@app.route('/riwayat-pembayaran')
@login_required
def riwayat_pembayaran():
    """Riwayat pembayaran"""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT p.*, v.nama_pasien, v.no_plat
        FROM pembayaran p
        JOIN voucher v ON p.voucher_id = v.id
        ORDER BY p.id DESC
    """)
    pembayaran = c.fetchall()
    conn.close()
    return render_template('riwayat.html', pembayaran=pembayaran)

# ============================================================
# ROUTES - RESERVASI MANDIRI (CUSTOMER)
# ============================================================

@app.route('/reservasi', methods=['GET', 'POST'])
def reservasi_publik():
    """Halaman form reservasi untuk customer (tanpa login)"""
    if request.method == 'POST':
        nama = request.form['nama'].upper()
        plat = request.form['plat'].upper()
        jenis = request.form['jenis']
        tgl_datang_str = request.form['tgl_datang']
        
        # ====================================================
        # VALIDASI TANGGAL (Tidak boleh masa lalu)
        # ====================================================
        from datetime import datetime
        try:
            # Ubah input 'YYYY-MM-DDTHH:MM' menjadi objek datetime
            tgl_datang = datetime.strptime(tgl_datang_str, "%Y-%m-%dT%H:%M")
            waktu_sekarang = datetime.now()
            
            if tgl_datang < waktu_sekarang:
                flash('❌ Gagal! Anda tidak bisa memesan waktu yang sudah lewat.', 'error')
                return redirect(url_for('reservasi_publik'))
        except ValueError:
            flash('❌ Format tanggal tidak valid.', 'error')
            return redirect(url_for('reservasi_publik'))
        conn = get_db()
        c = conn.cursor()
        
        # 1. Ambil setting kapasitas
        c.execute("SELECT value FROM settings WHERE key = ?", (f'kapasitas_{jenis}',))
        kapasitas_maksimal = int(c.fetchone()['value'])
        
        # 2. Hitung berapa banyak kendaraan sejenis yang sedang parkir (voucher aktif)
        c.execute("SELECT COUNT(*) as jumlah FROM voucher WHERE jenis_kendaraan = ? AND status = 'aktif'", (jenis,))
        jumlah_aktif = c.fetchone()['jumlah']
        
        # 3. Hitung berapa banyak reservasi pending untuk kendaraan sejenis (biar tidak overbook)
        c.execute("SELECT COUNT(*) as jumlah FROM reservasi WHERE jenis_kendaraan = ? AND status = 'pending'", (jenis,))
        jumlah_reservasi = c.fetchone()['jumlah']
        
        # 4. Cek apakah total sudah melebihi kapasitas
        total_terpakai = jumlah_aktif + jumlah_reservasi
        if total_terpakai >= kapasitas_maksimal:
            conn.close()
            flash(f'❌ Maaf, kapasitas parkir {jenis.upper()} saat ini sudah penuh. Silakan coba lagi nanti.', 'error')
            return redirect(url_for('reservasi_publik'))

        # ====================================================
        
        # Simpan ke database
        c.execute('''INSERT INTO reservasi (nama, no_plat, jenis_kendaraan, tgl_kedatangan)
                     VALUES (?, ?, ?, ?)''', (nama, plat, jenis, tgl_datang_str))
        conn.commit()
        conn.close()
        
        flash('✅ Reservasi berhasil! Silakan tunjukkan bukti ini ke petugas saat tiba.', 'success')
        return redirect(url_for('reservasi_publik'))
    
       # Tampilkan halaman form (GET)
    conn = get_db()
    c = conn.cursor()
    
    # Hitung sisa slot MOTOR
    c.execute("SELECT value FROM settings WHERE key = 'kapasitas_motor'")
    kap_motor = int(c.fetchone()['value'])
    c.execute("SELECT (SELECT COUNT(*) FROM voucher WHERE jenis_kendaraan = 'motor' AND status = 'aktif') + (SELECT COUNT(*) FROM reservasi WHERE jenis_kendaraan = 'motor' AND status = 'pending') as total")
    terpakai_motor = c.fetchone()['total']
    sisa_motor = max(0, kap_motor - terpakai_motor) # Jika minus, paksa jadi 0
    
    # Hitung sisa slot MOBIL
    c.execute("SELECT value FROM settings WHERE key = 'kapasitas_mobil'")
    kap_mobil = int(c.fetchone()['value'])
    c.execute("SELECT (SELECT COUNT(*) FROM voucher WHERE jenis_kendaraan = 'mobil' AND status = 'aktif') + (SELECT COUNT(*) FROM reservasi WHERE jenis_kendaraan = 'mobil' AND status = 'pending') as total")
    terpakai_mobil = c.fetchone()['total']
    sisa_mobil = max(0, kap_mobil - terpakai_mobil)
    
    conn.close()
    
    return render_template('reservasi_publik.html', sisa_motor=sisa_motor, sisa_mobil=sisa_mobil)   


@app.route('/qr-reservasi')
@login_required
def qr_reservasi():
    """Halaman untuk menampilkan QR Code link reservasi publik"""
    if current_user.role != 'admin':
        flash('❌ Hanya admin yang bisa mengakses halaman ini!', 'error')
        return redirect(url_for('index'))
    
   
    link_reservasi = "http://192.168.243.143:5000/reservasi"
    
    # Generate QR Code
    qr_base64 = generate_qr(link_reservasi)
    
    return render_template('qr_reservasi.html', qr_code=qr_base64, link=link_reservasi)

# ROUTES - KELOLA RESERVASI (ADMIN/PETUGAS)

@app.route('/kelola-reservasi')
@login_required
def kelola_reservasi():
    """Halaman untuk petugas melihat data reservasi masuk"""
    conn = get_db()
    c = conn.cursor()
    # Ambil SEMUA data reservasi
    c.execute("SELECT * FROM reservasi ORDER BY tgl_kedatangan DESC")
    semua_reservasi = c.fetchall()
    conn.close()
    
    return render_template('kelola_reservasi.html', reservasi=semua_reservasi)

@app.route('/reservasi-checkin/<int:id>')
@login_required
def checkin_reservasi(id):
    """Ubah status reservasi menjadi sukses/check-in"""
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE reservasi SET status = 'checkin' WHERE id = ?", (id,))
    conn.commit()
    conn.close()

    catat_log('CHECK-IN RESERVASI', f'Memvalidasi kedatangan reservasi ID {id}')
    flash('✅ Customer berhasil Check-in!', 'success')
    return redirect(url_for('kelola_reservasi'))

@app.route('/log-aktivitas')
@login_required
def lihat_log():
    """Menampilkan log aktivitas"""
    if current_user.role != 'admin':
        flash('❌ Hanya admin yang bisa mengakses log aktivitas!', 'error')
        return redirect(url_for('index'))
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM log_aktivitas ORDER BY id DESC LIMIT 100") # Ambil 100 log terakhir
    logs = c.fetchall()
    conn.close()
    
    return render_template('log_aktivitas.html', logs=logs)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)