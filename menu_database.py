# menu_database.py
import sqlite3
import os
import csv
import shutil
from datetime import datetime

DB_PATH = 'database.db'

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def tampilkan_header(judul):
    print("=" * 80)
    print(f"📋 {judul}")
    print("=" * 80)

def cek_database():
    if not os.path.exists(DB_PATH):
        print(f"❌ File {DB_PATH} tidak ditemukan!")
        print(f"📁 Folder sekarang: {os.getcwd()}")
        return False
    return True

def koneksi_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ============================================================
# 1-5. LIHAT DATA
# ============================================================
def lihat_semua_voucher():
    tampilkan_header("SEMUA VOUCHER")
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT id, nama_pasien, no_plat, ruangan, jenis_kendaraan, total_harga, status FROM voucher ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    if not rows:
        print("\n📭 Belum ada data voucher")
        return
    print(f"\n📊 Total: {len(rows)} voucher\n")
    print(f"{'ID':<4} {'Nama':<18} {'Plat':<12} {'Ruangan':<10} {'Jenis':<7} {'Harga':<12} {'Status':<10}")
    print("-" * 80)
    for r in rows:
        icon = "✅" if r['status'] == 'aktif' else "⏰"
        print(f"{r['id']:<4} {r['nama_pasien'][:16]:<18} {r['no_plat']:<12} {r['ruangan']:<10} {r['jenis_kendaraan']:<7} Rp {r['total_harga']:<9,} {icon} {r['status']:<8}")
    print("-" * 80)

def lihat_voucher_aktif():
    tampilkan_header("VOUCHER AKTIF")
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT id, nama_pasien, no_plat, ruangan, total_harga FROM voucher WHERE status='aktif' ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    if not rows:
        print("\n📭 Belum ada data voucher aktif")
        return
    print(f"\n📊 Total: {len(rows)} voucher aktif\n")
    for r in rows:
        print(f"[{r['id']}] {r['nama_pasien']} | {r['no_plat']} | {r['ruangan']} | Rp {r['total_harga']:,}")

def lihat_voucher_expired():
    tampilkan_header("VOUCHER EXPIRED")
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT id, nama_pasien, no_plat, ruangan, total_harga FROM voucher WHERE status='expired' ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    if not rows:
        print("\n📭 Belum ada data voucher expired")
        return
    print(f"\n📊 Total: {len(rows)} voucher expired\n")
    for r in rows:
        print(f"[{r['id']}] {r['nama_pasien']} | {r['no_plat']} | {r['ruangan']} | Rp {r['total_harga']:,}")

def lihat_statistik():
    tampilkan_header("STATISTIK DATABASE")
    conn = koneksi_db()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM voucher")
    total_v = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM voucher WHERE status='aktif'")
    aktif_v = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM voucher WHERE status='expired'")
    expired_v = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM reservasi")
    total_r = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM users")
    total_u = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM log_aktivitas")
    total_l = c.fetchone()[0]
    
    conn.close()
    
    print("\n📊 RINGKASAN DATA:")
    print(f"   📁 Voucher    : {total_v} (Aktif: {aktif_v}, Expired: {expired_v})")
    print(f"   📁 Reservasi  : {total_r}")
    print(f"   📁 User       : {total_u}")
    print(f"   📁 Log Akses  : {total_l}")

def cari_voucher():
    keyword = input("🔍 Masukkan Nama atau No Plat: ").upper()
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT id, nama_pasien, no_plat, ruangan, status FROM voucher WHERE nama_pasien LIKE ? OR no_plat LIKE ?", (f'%{keyword}%', f'%{keyword}%'))
    rows = c.fetchall()
    conn.close()
    
    tampilkan_header(f"HASIL PENCARIAN: {keyword}")
    if not rows:
        print("\n📭 Tidak ditemukan.")
        return
    for r in rows:
        print(f"[{r['id']}] {r['nama_pasien']} | {r['no_plat']} | {r['ruangan']} | {r['status']}")

# ============================================================
# 6-12. HAPUS DATA
# ============================================================
def konfirmasi_hapus(pesan):
    print(f"\n⚠️  PERINGATAN: {pesan}")
    yakin = input("Ketik 'HAPUS' (huruf besar) untuk melanjutkan: ")
    return yakin == 'HAPUS'

def hapus_voucher_expired():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM voucher WHERE status='expired'")
    jml = c.fetchone()[0]
    if jml == 0:
        print("\n📭 Tidak ada voucher expired.")
        conn.close()
        return
    if konfirmasi_hapus(f"Akan menghapus {jml} voucher expired."):
        c.execute("DELETE FROM voucher WHERE status='expired'")
        conn.commit()
        print(f"✅ Berhasil menghapus {jml} voucher expired.")
    conn.close()

def hapus_voucher_by_id():
    try:
        vid = int(input("Masukkan ID Voucher yang akan dihapus: "))
    except ValueError:
        print("❌ ID harus berupa angka!")
        return
    
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT nama_pasien FROM voucher WHERE id=?", (vid,))
    data = c.fetchone()
    if not data:
        print(f"❌ Voucher ID {vid} tidak ditemukan.")
        conn.close()
        return
        
    if konfirmasi_hapus(f"Menghapus voucher ID {vid} a.n {data['nama_pasien']}."):
        c.execute("DELETE FROM voucher WHERE id=?", (vid,))
        conn.commit()
        print("✅ Berhasil dihapus.")
    conn.close()

def hapus_semua_voucher():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM voucher")
    jml = c.fetchone()[0]
    if jml == 0:
        print("\n📭 Tabel voucher sudah kosong.")
        conn.close()
        return
    if konfirmasi_hapus(f"Menghapus SEMUA {jml} data voucher."):
        c.execute("DELETE FROM voucher")
        c.execute("DELETE FROM sqlite_sequence WHERE name='voucher'")
        conn.commit()
        print("✅ Semua voucher dihapus (ID direset).")
    conn.close()

def hapus_semua_data():
    if konfirmasi_hapus("Menghapus SEMUA DATA (Voucher, Reservasi, Log, Pembayaran). User tetap aman."):
        conn = koneksi_db()
        c = conn.cursor()
        tabel = ['voucher', 'reservasi', 'log_aktivitas', 'pembayaran']
        for t in tabel:
            c.execute(f"DELETE FROM {t}")
            c.execute(f"DELETE FROM sqlite_sequence WHERE name='{t}'")
        conn.commit()
        conn.close()
        print("✅ Semua data transaksi dan log berhasil dihapus.")

def hapus_log_aktivitas():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM log_aktivitas")
    jml = c.fetchone()[0]
    if jml == 0:
        print("\n📭 Log sudah kosong.")
        conn.close()
        return
    if konfirmasi_hapus(f"Menghapus {jml} Log Aktivitas."):
        c.execute("DELETE FROM log_aktivitas")
        c.execute("DELETE FROM sqlite_sequence WHERE name='log_aktivitas'")
        conn.commit()
        print("✅ Log aktivitas dibersihkan.")
    conn.close()

def hapus_reservasi():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM reservasi")
    jml = c.fetchone()[0]
    if jml == 0:
        print("\n📭 Data reservasi kosong.")
        conn.close()
        return
    if konfirmasi_hapus(f"Menghapus {jml} Data Reservasi."):
        c.execute("DELETE FROM reservasi")
        c.execute("DELETE FROM sqlite_sequence WHERE name='reservasi'")
        conn.commit()
        print("✅ Data reservasi dibersihkan.")
    conn.close()

def hapus_user():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'")
    jml = c.fetchone()[0]
    if jml == 0:
        print("\n📭 Tidak ada user selain admin.")
        conn.close()
        return
    if konfirmasi_hapus(f"Menghapus {jml} user (Admin utama tidak akan terhapus)."):
        c.execute("DELETE FROM users WHERE role != 'admin'")
        conn.commit()
        print("✅ User (selain admin) dihapus.")
    conn.close()

# ============================================================
# 13-15. BACKUP & RESTORE
# ============================================================
def backup_database():
    if not os.path.exists('backup'):
        os.makedirs('backup')
    filename = f"backup/database_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy2(DB_PATH, filename)
    print(f"\n✅ Backup berhasil: {filename}")

def restore_database():
    import glob
    files = glob.glob('backup/*.db')
    if not files:
        print("\n📭 Tidak ada file backup.")
        return
    print("\n📁 File Backup yang tersedia:")
    for i, f in enumerate(files):
        print(f"   {i+1}. {f}")
    try:
        pilihan = int(input("\nPilih nomor file: ")) - 1
        if 0 <= pilihan < len(files):
            if konfirmasi_hapus("Database saat ini akan diganti dengan file backup."):
                shutil.copy2(files[pilihan], DB_PATH)
                print("✅ Restore berhasil.")
        else:
            print("❌ Pilihan tidak valid.")
    except ValueError:
        print("❌ Input harus angka.")

def export_csv():
    conn = koneksi_db()
    c = conn.cursor()
    c.execute("SELECT * FROM voucher")
    rows = c.fetchall()
    if not rows:
        print("\n📭 Data kosong.")
        conn.close()
        return
    
    filename = f"export_voucher_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(rows[0].keys())
        for r in rows:
            writer.writerow(list(r))
    conn.close()
    print(f"\n✅ Export CSV berhasil: {filename}")

# ============================================================
# 16-17. LAINNYA
# ============================================================
def test_koneksi():
    try:
        conn = koneksi_db()
        v = conn.execute("SELECT sqlite_version()").fetchone()[0]
        conn.close()
        print(f"\n✅ Koneksi Database OK. Versi SQLite: {v}")
    except Exception as e:
        print(f"\n❌ Koneksi Gagal: {e}")

def reset_id():
    if konfirmasi_hapus("Menghapus SEMUA data voucher dan mereset ID ke 1."):
        conn = koneksi_db()
        c = conn.cursor()
        c.execute("DELETE FROM voucher")
        c.execute("DELETE FROM sqlite_sequence WHERE name='voucher'")
        conn.commit()
        conn.close()
        print("✅ Data voucher dihapus dan ID berhasil direset.")

# ============================================================
# MENU UTAMA
# ============================================================
def menu():
    while True:
        clear_screen()
        print("=" * 80)
        print("   📋 MENU DATABASE SPS")
        print("=" * 80)
        print(f"   📁 Lokasi DB: {os.path.abspath(DB_PATH)}\n")
        
        print("📊 LIHAT DATA:")
        print("   1. Lihat semua voucher")
        print("   2. Lihat voucher aktif")
        print("   3. Lihat voucher expired")
        print("   4. Lihat statistik database")
        print("   5. Cari voucher")
        
        print("\n🗑️  HAPUS DATA:")
        print("   6. Hapus voucher expired")
        print("   7. Hapus voucher berdasarkan ID")
        print("   8. Hapus semua voucher (reset)")
        print("   9. Hapus semua data (termasuk pembayaran)")
        print("  10. Hapus data log aktivitas ")
        print("  11. Hapus data reservasi")
        print("  12. Hapus user kecuali admin utama")
        
        print("\n💾 BACKUP & RESTORE:")
        print("  13. Backup database")
        print("  14. Restore database")
        print("  15. Export ke CSV")
        
        print("\n⚙️  LAINNYA:")
        print("  16. Test koneksi database")
        print("  17. Reset auto-increment ID")
        
        print("\n   0. Keluar")
        print("-" * 80)

        pilihan = input("👉 Pilih menu (0-17): ").strip()

        # Pemetaan menu ke fungsi
        if pilihan == '1': lihat_semua_voucher()
        elif pilihan == '2': lihat_voucher_aktif()
        elif pilihan == '3': lihat_voucher_expired()
        elif pilihan == '4': lihat_statistik()
        elif pilihan == '5': cari_voucher()
        
        elif pilihan == '6': hapus_voucher_expired()
        elif pilihan == '7': hapus_voucher_by_id()
        elif pilihan == '8': hapus_semua_voucher()
        elif pilihan == '9': hapus_semua_data()
        elif pilihan == '10': hapus_log_aktivitas()
        elif pilihan == '11': hapus_reservasi()
        elif pilihan == '12': hapus_user()
        
        elif pilihan == '13': backup_database()
        elif pilihan == '14': restore_database()
        elif pilihan == '15': export_csv()
        
        elif pilihan == '16': test_koneksi()
        elif pilihan == '17': reset_id()
        
        elif pilihan == '0':
            print("\n👋 Sampai jumpa!")
            break
        else:
            print("\n❌ Pilihan tidak valid!")
        
        input("\n🔹 Tekan Enter untuk melanjutkan...")

if __name__ == '__main__':
    if cek_database():
        menu()
    else:
        print("\n❌ Pastikan script ini berada di folder yang sama dengan database.db")