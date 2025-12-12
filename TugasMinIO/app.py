from flask import Flask, render_template_string, request, redirect, url_for
from minio import Minio
import mysql.connector
import os
from datetime import timedelta

# Flask Setup
app = Flask(__name__)

# Config MinIO & MySQL
client_minio = Minio("127.0.0.1:9000", access_key="minioadmin", secret_key="minioadmin", secure=False)
NAMA_BUCKET = "galeri-foto"

def buka_koneksi_db():
    return mysql.connector.connect(host="localhost", user="root", password="", database="db_galeri")

# HTML & CSS
tampilan_web = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <title>Tugas MinIO</title>
    <style>
        body { font-family: sans-serif; background: #f4f4f9; max-width: 900px; margin: 30px auto; padding: 20px; }
        .box { background: white; padding: 25px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); margin-bottom: 20px; }
        input[type="text"], input[type="file"] { width: 100%; padding: 10px; margin: 10px 0; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box; }
        button { width: 100%; background: #007bff; color: white; padding: 12px; border: none; border-radius: 4px; cursor: pointer; font-weight: bold; }
        button:hover { background: #0056b3; }
        .btn-cari { width: auto; background: #28a745; margin-left: 10px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 20px; }
        .card { background: white; padding: 10px; border-radius: 8px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        img { width: 100%; height: 180px; object-fit: cover; border-radius: 4px; }
        footer { margin-top: 40px; text-align: center; color: #666; font-size: 0.9em; border-top: 1px solid #ccc; padding-top: 20px; }
    </style>
</head>
<body>
    <h2 style="text-align:center;">Galeri Foto (MinIO + MySQL)</h2>

    <div class="box">
        <h3>Upload</h3>
        <form action="/upload" method="post" enctype="multipart/form-data">
            <input type="file" name="file" required>
            <input type="text" name="desc" placeholder="Caption..." required>
            <button type="submit">Simpan</button>
        </form>
    </div>

    <div class="box" style="display: flex;">
        <form action="/" method="get" style="display: flex; width: 100%;">
            <input type="text" name="q" placeholder="Cari..." value="{{ kw }}" style="margin:0;">
            <button type="submit" class="btn-cari">Cari</button>
        </form>
    </div>

    <div class="grid">
        {% for x in data %}
        <div class="card">
            <img src="{{ x['url'] }}">
            <p><b>{{ x['description'] }}</b></p>
            <small>{{ x['filename'] }}</small>
        </div>
        {% else %}
        <p>Kosong.</p>
        {% endfor %}
    </div>

    <footer>
        Meldiana Handayani - 2210817220011
    </footer>
</body>
</html>
"""

# Flask Routes
@app.route('/', methods=['GET'])
def index():
    kw = request.args.get('q', '')
    conn = buka_koneksi_db()
    cur = conn.cursor(dictionary=True)
    
    # Query DB
    if kw:
        cur.execute("SELECT * FROM photos WHERE description LIKE %s ORDER BY id DESC", ('%' + kw + '%',))
    else:
        cur.execute("SELECT * FROM photos ORDER BY id DESC")
    res = cur.fetchall()

    # Generate Link MinIO
    final_data = []
    for row in res:
        try:
            row['url'] = client_minio.get_presigned_url("GET", NAMA_BUCKET, row['filename'], expires=timedelta(hours=1))
            final_data.append(row)
        except: pass
    
    cur.close()
    conn.close()
    return render_template_string(tampilan_web, data=final_data, kw=kw)

@app.route('/upload', methods=['POST'])
def upload():
    f = request.files['file']
    d = request.form['desc']
    if f.filename == '': return "No file"

    # Save to MinIO
    size = os.fstat(f.fileno()).st_size
    client_minio.put_object(NAMA_BUCKET, f.filename, f, size, content_type=f.content_type)

    # Save to DB
    conn = buka_koneksi_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO photos (filename, description, url) VALUES (%s, %s, %s)", (f.filename, d, "minio"))
    conn.commit()
    conn.close()

    return redirect(url_for('index'))

# Run App
if __name__ == '__main__':
    if not client_minio.bucket_exists(NAMA_BUCKET):
        client_minio.make_bucket(NAMA_BUCKET)
    app.run(debug=True, port=5000)