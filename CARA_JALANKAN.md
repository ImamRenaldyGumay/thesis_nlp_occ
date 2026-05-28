# Cara Menjalankan Program

Panduan ini ditulis untuk Windows (PowerShell).

## 1) Buka folder project

Pastikan terminal berada di folder:

```powershell
cd "d:\Imam Project\Python\occ_urgency_app"
```

## 2) Buat virtual environment (sekali saja)

```powershell
python -m venv .venv
```

## 3) Aktifkan virtual environment

```powershell
.\.venv\Scripts\Activate.ps1
```

Jika muncul error execution policy, jalankan ini dulu (sekali):

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Lalu aktifkan lagi:

```powershell
.\.venv\Scripts\Activate.ps1
```

## 4) Install dependency

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 5) Jalankan Streamlit

Gunakan cara ini (lebih aman):

```powershell
python -m streamlit run app.py
```

Setelah jalan, buka URL yang muncul di terminal (biasanya `http://localhost:8501`).

---

## Menjalankan ulang di lain waktu

Setiap kali buka project lagi:

```powershell
cd "d:\Imam Project\Python\occ_urgency_app"
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

---

## Troubleshooting

### Error: `streamlit is not recognized`

Jalankan:

```powershell
python -m pip install streamlit
python -m streamlit run app.py
```

### Port 8501 dipakai aplikasi lain

```powershell
python -m streamlit run app.py --server.port 8502
```

### Cek streamlit sudah terpasang atau belum

```powershell
python -m pip show streamlit
```

Jika kosong, install lagi:

```powershell
python -m pip install streamlit
```
