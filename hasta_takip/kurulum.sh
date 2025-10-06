#!/bin/bash
echo "=== TAM KURULUM SCRIPT'I ==="

cd /home/iz/My_project/hasta_takip

echo "1. Eski sanal ortam siliniyor..."
rm -rf venv

echo "2. Yeni sanal ortam oluşturuluyor..."
python3 -m venv venv

echo "3. Sanal ortam aktif ediliyor..."
source venv/bin/activate

echo "4. Pip güncelleniyor..."
pip install --upgrade pip

echo "5. Paketler yükleniyor..."
pip install Flask
echo "Flask yüklendi"

pip install PyMySQL
echo "PyMySQL yüklendi"

pip install Flask-Login
echo "Flask-Login yüklendi"

pip install WTForms
echo "WTForms yüklendi"

echo "6. Kurulum kontrol ediliyor..."
echo "=== YÜKLÜ PAKETLER ==="
pip list

echo "=== TEST ==="
python -c "import flask; print('✓ Flask çalışıyor')"
python -c "import pymysql; print('✓ PyMySQL çalışıyor')"
python -c "from flask_login import LoginManager; print('✓ Flask-Login çalışıyor')"
python -c "from wtforms import Form; print('✓ WTForms çalışıyor')"

echo ""
echo "=== KURULUM TAMAMLANDI ==="
echo "Uygulamayı çalıştırmak için:"
echo "source venv/bin/activate"
echo "python app.py"
