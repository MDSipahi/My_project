from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from wtforms import Form, StringField, DateField, TextAreaField, PasswordField, SelectField, validators, IntegerField, BooleanField, DateTimeField
from datetime import datetime, timedelta
import secrets
import sqlite3
import os
import threading
import time
from contextlib import contextmanager

app = Flask(__name__)

# SQLite Configuration
app.config['DATABASE'] = 'hasta_takip.db'
app.config['SECRET_KEY'] = secrets.token_hex(16)

# Flask-Login Configuration
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Doktor listesi
DOKTORLAR = [
    ('dr_civas', 'Dr. Ekrem Civaş'),
    ('dr_akpinar', 'Dr. Ümit Akpınar'),
]

# İşlem listesi
ISLEMLER = [
    ('2d', '2D'),
    ('lazer_non_ablatif', 'Lazer İle Non Ablatif (Soymadan) Deri Yineleme'),
    ('3d', '3D'),
    ('aquashine', 'Aquashine Tedavisi'),
    ('batik_tirnak', 'Batık Tırnak Tedavisi'),
    ('botoks', 'Botoks Uygulaması'),
    ('kimyasal_peeling', 'Kimyasal Peeling'),
    ('dermapen', 'Dermapen Tedavi Konsültasyon'),
    ('dolgu', 'Dolgu'),
    ('eksizyon', 'Eksizyon Tedavisi'),
    ('interlezyonel', 'İnterlezyonel Enjeksiyon Tedavisi'),
    ('keloid', 'Keloid Tedavisi'),
    ('lazer_kilcal_damar', 'Lazerle Kılcal Damar Tedavisi'),
    ('elektrokoterizasyon', 'Elektrokoterizasyon'),
    ('dermatoloji_elektrokoter', 'Dermatoloji Elektrokoter'),
    ('nctf', 'NCTF 135 HA'),
    ('radiesse', 'Radiesse'),
    ('regenera', 'Regenera Activa'),
    ('lazer_sigil', 'Lazer ile Siğil Tedavisi'),
    ('subsizyon', 'Subsizyon İşlemi'),
    ('lazer_tirnak_mantar', 'Lazer ile Tırnak Mantarı Tedavisi'),
    ('trikopat', 'Trikopat Tedavisi'),
    ('lazer_epilasyon', 'Lazer Epilasyon'),
    ('titan', 'Titan')
    ('rejuvanation', 'Rejuvanation'),
    ('leke', 'Leke'),
    ('dermatolojik_muayene', 'Dermatolojik MUayene'),
    ('skar', 'Skar Tedavisi'),
    ('kulak', 'Kulak'),
    ('kucuk_cerrahi', 'Küçük Cerrahi'),
    ('plastik_cerrahi', 'plastik Cerrahi'),
    ('2d_leke_+_rej', '2D + Rej'),
    ('3d_leke_+_rej_+Titan', '3D + Rej + Titan'),
    ('sac_muayenesi', 'Saç Muayenesi'),
    ('sac_ekim_gorusme', 'Saç Ekim Görüşmesi'),
    ('regenera', 'Regenera'),
    ('lazer_cap', 'Lazer Cap'),
    ('genclik_asısı', 'Gençlik Aşısı'),
    ('diger', 'Diğer İşlem')
]

# Database bağlantı fonksiyonu
def get_db():
    db = sqlite3.connect(app.config['DATABASE'])
    db.row_factory = sqlite3.Row
    return db

# Database bağlantı context manager'ı
@contextmanager
def db_connection():
    db = get_db()
    try:
        yield db
    finally:
        db.close()

# Database başlatma
def init_db():
    with db_connection() as db:
        # Users tablosu
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        
        # Hastalar tablosu - RANDEVU SAATİ ve DOKTOR alanları eklendi
        db.execute('''
            CREATE TABLE IF NOT EXISTS hastalar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hasta_adi TEXT NOT NULL,
                iletisim_numarasi TEXT NOT NULL,
                konu TEXT NOT NULL,
                gorusme_tarihi DATE NOT NULL,
                randevu_saati DATETIME,
                doktor TEXT,
                operasyon_tarihi DATE,
                yeniden_aranacak_tarih DATE,
                durum TEXT DEFAULT 'kararsiz',
                durum_gostergesi TEXT DEFAULT '#FFCC00',
                gorusme_notu TEXT,
                user_id INTEGER,
                ekim_tarihi DATE,
                ekim_bolgesi TEXT,
                greft_sayisi INTEGER,
                doktor_adi TEXT,
                bildirim_gonderildi BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # Postop kayıtları tablosu
        db.execute('''
            CREATE TABLE IF NOT EXISTS postop_kayitlari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hasta_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                kontrol_tarihi DATE,
                kullanilan_ilaclar TEXT,
                yikama_protokol TEXT,
                doktor_notlari TEXT,
                hasta_memnuniyeti TEXT DEFAULT 'orta',
                fotograf_izin BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (hasta_id) REFERENCES hastalar (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # Varsayılan kullanıcı ekle
        try:
            db.execute(
                "INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)",
                ('admin', 'admin123')
            )
        except:
            pass
            
        db.commit()

# Template filtrelerini ve fonksiyonlarını ekle
@app.context_processor
def utility_processor():
    def get_durum_color(durum):
        color_map = {
            'olumlu': '#28a745',
            'kararsiz': '#ffc107',
            'olumsuz': '#dc3545'
        }
        return color_map.get(durum, '#ffc107')
    
    def get_memnuniyet_color(memnuniyet):
        color_map = {
            'cok_memnun': '#28a745',
            'memnun': '#17a2b8',
            'orta': '#ffc107',
            'memnun_degil': '#dc3545'
        }
        return color_map.get(memnuniyet, '#ffc107')
    
    def get_doktor_adi(doktor_kodu):
        for kod, ad in DOKTORLAR:
            if kod == doktor_kodu:
                return ad
        return "Doktor Belirtilmemiş"
    
    return dict(
        get_durum_color=get_durum_color,
        get_memnuniyet_color=get_memnuniyet_color,
        get_doktor_adi=get_doktor_adi,
        DOKTORLAR=DOKTORLAR
    )

# User Loader
class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    with db_connection() as db:
        user_data = db.execute(
            'SELECT * FROM users WHERE id = ?', (user_id,)
        ).fetchone()
        
        if user_data:
            return User(id=user_data['id'], username=user_data['username'])
        return None

# Forms
class LoginForm(Form):
    username = StringField('Kullanıcı Adı', [validators.InputRequired()])
    password = PasswordField('Şifre', [validators.InputRequired()])

class HastaForm(Form):
    hasta_adi = StringField('Hasta Adı Soyadı', [validators.InputRequired()])
    iletisim_numarasi = StringField('İletişim Numarası', [validators.InputRequired()])
    konu = StringField('Konu / İşlem', [validators.InputRequired()])
    gorusme_tarihi = DateField('Görüşme Tarihi', format='%Y-%m-%d', validators=[validators.InputRequired()])
    
    # DateTimeField yerine StringField kullanıp manuel kontrol yapacağız
    randevu_saati = StringField('Randevu Saati', [validators.InputRequired()])
    
    doktor = SelectField('Doktor', choices=DOKTORLAR, validators=[validators.InputRequired()])
    operasyon_tarihi = DateField('Operasyon Tarihi', format='%Y-%m-%d')
    yeniden_aranacak_tarih = DateField('Yeniden Aranacak Tarih', format='%Y-%m-%d')
    durum = SelectField('Durum', choices=[
        ('olumlu', 'Olumlu'), 
        ('kararsiz', 'Kararsız'), 
        ('olumsuz', 'Olumsuz')
    ], default='kararsiz')
    gorusme_notu = TextAreaField('Görüşme Notu')
    ekim_tarihi = DateField('Ekim Tarihi', format='%Y-%m-%d')
    ekim_bolgesi = StringField('Ekim Bölgesi')
    greft_sayisi = IntegerField('Greft Sayısı')
    doktor_adi = StringField('Doktor Adı')  

class PostopForm(Form):
    kontrol_tarihi = DateField('Kontrol Tarihi', format='%Y-%m-%d', validators=[validators.InputRequired()])
    kullanilan_ilaclar = TextAreaField('Kullanılan İlaçlar')
    yikama_protokol = TextAreaField('Yıkama Protokolü')
    doktor_notlari = TextAreaField('Doktor Notları')
    hasta_memnuniyeti = SelectField('Hasta Memnuniyeti', choices=[
        ('cok_memnun', 'Çok Memnun'),
        ('memnun', 'Memnun'),
        ('orta', 'Orta'),
        ('memnun_degil', 'Memnun Değil')
    ], default='orta')
    fotograf_izin = BooleanField('Fotoğraf İzni')

class RegisterForm(Form):
    username = StringField('Kullanıcı Adı', [validators.InputRequired(), validators.Length(min=4, max=50)])
    password = PasswordField('Şifre', [
        validators.InputRequired(),
        validators.Length(min=6),
        validators.EqualTo('confirm', message='Şifreler eşleşmiyor')
    ])
    confirm = PasswordField('Şifreyi Tekrar Girin')

# Randevu bildirim fonksiyonu
def check_randevu_bildirimleri():
    while True:
        try:
            with db_connection() as db:
                # Şu anki zaman + 10 dakika
                simdi = datetime.now()
                on_dakika_sonra = simdi + timedelta(minutes=10)
                
                # 10 dakika içinde başlayacak randevuları bul
                randevular = db.execute('''
                    SELECT * FROM hastalar 
                    WHERE randevu_saati BETWEEN ? AND ? 
                    AND bildirim_gonderildi = FALSE
                ''', (simdi, on_dakika_sonra)).fetchall()
                
                for randevu in randevular:
                    print(f"🔔 BİLDİRİM: {randevu['hasta_adi']} - {randevu['randevu_saati']}")
                    # Burada bildirim gönderildi olarak işaretle
                    db.execute(
                        "UPDATE hastalar SET bildirim_gonderildi = TRUE WHERE id = ?",
                        (randevu['id'],)
                    )
                    db.commit()
                    
        except Exception as e:
            print(f"Bildirim kontrol hatası: {e}")
        
        # 30 saniyede bir kontrol et
        time.sleep(30)

# Bildirim thread'ini başlat
def start_bildirim_thread():
    thread = threading.Thread(target=check_randevu_bildirimleri, daemon=True)
    thread.start()

# Routes
@app.route('/')
@login_required
def index():
    durum_filtre = request.args.get('durum_filtre', '')
    hasta_tipi = request.args.get('hasta_tipi', 'tum')
    doktor_filtre = request.args.get('doktor_filtre', '')
    
    with db_connection() as db:
        base_query = "SELECT * FROM hastalar WHERE user_id = ?"
        params = [current_user.id]
        
        if durum_filtre:
            base_query += " AND durum = ?"
            params.append(durum_filtre)
        
        if hasta_tipi == 'sac_ekim':
            base_query += " AND ekim_tarihi IS NOT NULL"
        elif hasta_tipi == 'diger':
            base_query += " AND ekim_tarihi IS NULL"
        
        if doktor_filtre:
            base_query += " AND doktor = ?"
            params.append(doktor_filtre)
        
        base_query += " ORDER BY randevu_saati DESC, gorusme_tarihi DESC"
        
        hastalar = db.execute(base_query, params).fetchall()
    
    return render_template('index.html', hastalar=hastalar, durum_filtre=durum_filtre, hasta_tipi=hasta_tipi, doktor_filtre=doktor_filtre)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm(request.form)
    if request.method == 'POST' and form.validate():
        username = form.username.data
        password = form.password.data
        
        with db_connection() as db:
            user_data = db.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            
            if user_data and user_data['password'] == password:
                user = User(id=user_data['id'], username=user_data['username'])
                login_user(user)
                flash('Başarıyla giriş yaptınız', 'success')
                return redirect(url_for('index'))
            else:
                flash('Kullanıcı adı veya şifre hatalı', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Başarıyla çıkış yaptınız', 'success')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm(request.form)
    if request.method == 'POST' and form.validate():
        username = form.username.data
        password = form.password.data
        
        with db_connection() as db:
            try:
                db.execute(
                    "INSERT INTO users (username, password) VALUES (?, ?)",
                    (username, password)
                )
                db.commit()
                flash('Kayıt başarılı. Giriş yapabilirsiniz.', 'success')
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                flash('Bu kullanıcı adı zaten alınmış', 'danger')
    
    return render_template('register.html', form=form)

@app.route('/hasta_ekle', methods=['GET', 'POST'])
@login_required
def hasta_ekle():
    form = HastaForm(request.form)
    print(f"DEBUG: Method: {request.method}")
    print(f"DEBUG: Form validate: {form.validate()}")
    
    if request.method == 'POST':
        print(f"DEBUG: Form data: {request.form}")
        print(f"DEBUG: Form errors: {form.errors}")
        
        if form.validate():
            print("DEBUG: Form validation PASSED")
            try:
                with db_connection() as db:
                    print("DEBUG: Database connection successful")
                    
                    # Debug için verileri yazdır
                    print(f"DEBUG: hasta_adi: {form.hasta_adi.data}")
                    print(f"DEBUG: iletisim_numarasi: {form.iletisim_numarasi.data}")
                    print(f"DEBUG: konu: {form.konu.data}")
                    print(f"DEBUG: gorusme_tarihi: {form.gorusme_tarihi.data}")
                    print(f"DEBUG: randevu_saati: {form.randevu_saati.data}")
                    print(f"DEBUG: doktor: {form.doktor.data}")
                    
                    db.execute('''
                        INSERT INTO hastalar (
                            hasta_adi, iletisim_numarasi, konu, gorusme_tarihi, 
                            randevu_saati, doktor, operasyon_tarihi, yeniden_aranacak_tarih, 
                            durum, durum_gostergesi, gorusme_notu, user_id, 
                            ekim_tarihi, ekim_bolgesi, greft_sayisi, doktor_adi
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        form.hasta_adi.data,
                        form.iletisim_numarasi.data,
                        form.konu.data,
                        form.gorusme_tarihi.data.isoformat() if form.gorusme_tarihi.data else None,
                        form.randevu_saati.data.isoformat() if form.randevu_saati.data else None,
                        form.doktor.data,
                        form.operasyon_tarihi.data.isoformat() if form.operasyon_tarihi.data else None,
                        form.yeniden_aranacak_tarih.data.isoformat() if form.yeniden_aranacak_tarih.data else None,
                        form.durum.data,
                        get_durum_color(form.durum.data),
                        form.gorusme_notu.data,
                        current_user.id,
                        form.ekim_tarihi.data.isoformat() if form.ekim_tarihi.data else None,
                        form.ekim_bolgesi.data,
                        form.greft_sayisi.data,
                        form.doktor_adi.data
                    ))
                    db.commit()
                    print("DEBUG: Record inserted successfully!")
                
                flash('Hasta başarıyla eklendi', 'success')
                return redirect(url_for('index'))
                
            except Exception as e:
                print(f"DEBUG: Database error: {e}")
                flash(f'Veritabanı hatası: {e}', 'danger')
        else:
            print("DEBUG: Form validation FAILED")
            flash('Lütfen tüm zorunlu alanları doğru şekilde doldurun', 'danger')
    
    return render_template('hasta_ekle.html', form=form)

@app.route('/hasta_duzenle/<string:id>', methods=['GET', 'POST'])
@login_required
def hasta_duzenle(id):
    with db_connection() as db:
        hasta = db.execute(
            "SELECT * FROM hastalar WHERE id = ? AND user_id = ?", (id, current_user.id)
        ).fetchone()
    
    if not hasta:
        flash('Hasta bulunamadı veya erişim izniniz yok', 'danger')
        return redirect(url_for('index'))
    
    form = HastaForm(request.form)
    
    if request.method == 'POST' and form.validate():
        with db_connection() as db:
            db.execute('''
                UPDATE hastalar SET 
                    hasta_adi = ?, iletisim_numarasi = ?, konu = ?, 
                    gorusme_tarihi = ?, randevu_saati = ?, doktor = ?,
                    operasyon_tarihi = ?, yeniden_aranacak_tarih = ?, 
                    durum = ?, durum_gostergesi = ?, gorusme_notu = ?,
                    ekim_tarihi = ?, ekim_bolgesi = ?, greft_sayisi = ?, doktor_adi = ?
                WHERE id = ? AND user_id = ?
            ''', (
                form.hasta_adi.data,
                form.iletisim_numarasi.data,
                form.konu.data,
                form.gorusme_tarihi.data.isoformat() if form.gorusme_tarihi.data else None,
                form.randevu_saati.data.isoformat() if form.randevu_saati.data else None,
                form.doktor.data,
                form.operasyon_tarihi.data.isoformat() if form.operasyon_tarihi.data else None,
                form.yeniden_aranacak_tarih.data.isoformat() if form.yeniden_aranacak_tarih.data else None,
                form.durum.data,
                get_durum_color(form.durum.data),
                form.gorusme_notu.data,
                form.ekim_tarihi.data.isoformat() if form.ekim_tarihi.data else None,
                form.ekim_bolgesi.data,
                form.greft_sayisi.data,
                form.doktor_adi.data,
                id, current_user.id
            ))
            db.commit()
        
        flash('Hasta bilgileri güncellendi', 'success')
        return redirect(url_for('index'))
    
    # Formu hasta bilgileriyle doldur
    form.hasta_adi.data = hasta['hasta_adi']
    form.iletisim_numarasi.data = hasta['iletisim_numarasi']
    form.konu.data = hasta['konu']
    form.gorusme_tarihi.data = datetime.strptime(hasta['gorusme_tarihi'], '%Y-%m-%d').date() if hasta['gorusme_tarihi'] else None
    form.randevu_saati.data = datetime.strptime(hasta['randevu_saati'], '%Y-%m-%d %H:%M:%S') if hasta['randevu_saati'] else None
    form.doktor.data = hasta['doktor']
    form.operasyon_tarihi.data = datetime.strptime(hasta['operasyon_tarihi'], '%Y-%m-%d').date() if hasta['operasyon_tarihi'] else None
    form.yeniden_aranacak_tarih.data = datetime.strptime(hasta['yeniden_aranacak_tarih'], '%Y-%m-%d').date() if hasta['yeniden_aranacak_tarih'] else None
    form.durum.data = hasta['durum']
    form.gorusme_notu.data = hasta['gorusme_notu']
    form.ekim_tarihi.data = datetime.strptime(hasta['ekim_tarihi'], '%Y-%m-%d').date() if hasta['ekim_tarihi'] else None
    form.ekim_bolgesi.data = hasta['ekim_bolgesi']
    form.greft_sayisi.data = hasta['greft_sayisi']
    form.doktor_adi.data = hasta['doktor_adi']
    
    return render_template('hasta_duzenle.html', form=form, hasta=hasta)

@app.route('/yaklasan_randevular')
@login_required
def yaklasan_randevular():
    with db_connection() as db:
        # Önümüzdeki 1 saat içindeki randevular
        simdi = datetime.now()
        bir_saat_sonra = simdi + timedelta(hours=1)
        
        randevular = db.execute('''
            SELECT * FROM hastalar 
            WHERE user_id = ? AND randevu_saati BETWEEN ? AND ?
            ORDER BY randevu_saati ASC
        ''', (current_user.id, simdi, bir_saat_sonra)).fetchall()
    
    return render_template('yaklasan_randevular.html', randevular=randevular)

@app.route('/bildirim_test')
@login_required
def bildirim_test():
    # Test için yaklaşan randevuları göster
    with db_connection() as db:
        simdi = datetime.now()
        on_dakika_sonra = simdi + timedelta(minutes=10)
        
        test_randevular = db.execute('''
            SELECT * FROM hastalar 
            WHERE user_id = ? AND randevu_saati BETWEEN ? AND ?
            ORDER BY randevu_saati ASC
        ''', (current_user.id, simdi, on_dakika_sonra)).fetchall()
    
    return jsonify({
        'test_randevular': [
            {
                'hasta_adi': r['hasta_adi'],
                'iletisim_numarasi': r['iletisim_numarasi'],
                'konu': r['konu'],
                'doktor': get_doktor_adi(r['doktor']),
                'randevu_saati': r['randevu_saati']
            }
            for r in test_randevular
        ]
    })

if __name__ == '__main__':
    # Database'i başlat
    init_db()
    
    # Bildirim thread'ini başlat
    start_bildirim_thread()
    
    print("Database başlatıldı!")
    print("Kullanıcı adı: admin, Şifre: admin123")
    print("Bildirim sistemi aktif!")
    print("Uygulama http://localhost:5000 adresinde çalışıyor...")
    app.run(debug=True)