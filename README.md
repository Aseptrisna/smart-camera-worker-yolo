# Worker YOLO — YOLO Detection Worker Service

Layanan background worker yang memproses antrian deteksi objek menggunakan model **YOLOv8**. Worker ini merupakan bagian dari sistem **Smart Camera / Smart Parking** berbasis arsitektur microservice.

---

## Cara Kerja

```
RabbitMQ Queue          Worker YOLO              Output
─────────────    ─────────────────────────    ──────────────
detection.yolo ──▶ Download Image from URL ──▶ MongoDB (detections)
                ──▶ Run YOLOv8 Inference   ──▶ Annotated Image (PNG)
                ──▶ Annotate Bounding Box  ──▶ Telegram Notification
                ──▶ Update Status DB       ──▶ DLQ (on max retries)
```

1. Worker **mendengarkan** antrian RabbitMQ (`detection.yolo`)
2. Setiap pesan berisi `raw_image_id`, `filename`, `device_id`, dan `image_url`
3. Gambar **diunduh** dari URL yang diberikan
4. **Inferensi YOLOv8** dijalankan untuk mendeteksi objek
5. Gambar dianotasi dengan bounding box dan label kelas
6. Hasil deteksi **disimpan ke MongoDB** (koleksi `detections`)
7. Status `raw_image` diperbarui menjadi `completed`
8. **Notifikasi Telegram** dikirim dengan foto beranotasi
9. File sementara dibersihkan
10. Pesan di-acknowledge; gagal melebihi batas retry → dikirim ke DLQ

---

## Teknologi

| Komponen       | Teknologi / Library                    |
|----------------|----------------------------------------|
| Deteksi Objek  | YOLOv8 (Ultralytics >= 8.2.0)          |
| Pemrosesan Img | OpenCV >= 4.9.0, Pillow >= 10.3.0      |
| Message Broker | RabbitMQ (pika >= 1.3.2)               |
| Database       | MongoDB (pymongo >= 4.6.3)             |
| Notifikasi     | Telegram Bot (python-telegram-bot >= 21.3) |
| Retry Logic    | Tenacity >= 8.3.0                      |
| Logging        | Loguru >= 0.7.2                        |
| Konfigurasi    | python-dotenv >= 1.0.1                 |

---

## Prasyarat

- Python 3.9+
- RabbitMQ server (lokal atau remote)
- MongoDB instance (lokal atau remote)
- File model YOLO (`.pt`) — contoh: `yolov8n.pt`
- *(Opsional)* Telegram Bot Token dan Chat ID

---

## Instalasi

### 1. Clone repository

```bash
git clone <repository-url>
cd worker_yolo
```

### 2. Buat virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate
```

### 3. Install dependensi

```bash
pip install -r requirements.txt
```

### 4. Konfigurasi environment variables

```bash
cp .env.example .env
```

Edit file `.env` sesuai kebutuhan (lihat bagian [Konfigurasi](#konfigurasi) di bawah).

### 5. Siapkan model YOLO

Letakkan file model (`.pt`) di direktori root `worker_yolo/`. Model default yang digunakan adalah `yolov8n.pt`. Model bisa diunduh dari [Ultralytics](https://github.com/ultralytics/ultralytics).

```bash
# Contoh unduh otomatis saat pertama run (jika belum ada)
# ultralytics akan mengunduh model secara otomatis
```

---

## Konfigurasi

Semua konfigurasi dikelola melalui file `.env`. Salin dari `.env.example` sebagai template.

| Variable                  | Default               | Keterangan                                      |
|---------------------------|-----------------------|-------------------------------------------------|
| `ENV`                     | `development`         | Environment aplikasi (`development`/`production`) |
| `LOG_LEVEL`               | `INFO`                | Level logging (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `RABBITMQ_HOST`           | `localhost`           | Hostname RabbitMQ server                        |
| `RABBITMQ_PORT`           | `5672`                | Port RabbitMQ                                   |
| `RABBITMQ_USERNAME`       | `guest`               | Username RabbitMQ                               |
| `RABBITMQ_PASSWORD`       | `guest`               | Password RabbitMQ                               |
| `RABBITMQ_VHOST`          | `/`                   | Virtual host RabbitMQ                           |
| `RABBITMQ_URL`            | *(opsional)*          | URL lengkap AMQP (override host/port/user)      |
| `RABBITMQ_QUEUE_CONSUME`  | `detection.yolo`      | Nama queue yang dikonsumsi                      |
| `RABBITMQ_QUEUE_DLQ`      | `detection.yolo.dlq`  | Dead Letter Queue untuk pesan gagal             |
| `RABBITMQ_PREFETCH`       | `1`                   | Jumlah pesan yang diproses bersamaan            |
| `RABBITMQ_RECONNECT_DELAY`| `5`                   | Detik jeda sebelum reconnect                    |
| `RABBITMQ_MAX_RETRIES`    | `3`                   | Maks percobaan ulang sebelum ke DLQ             |
| `MONGODB_URI`             | `mongodb://localhost:27017/smart-camera` | URI koneksi MongoDB         |
| `YOLO_MODEL`              | `yolov8n.pt`          | Nama file model YOLO                            |
| `YOLO_CONFIDENCE_THRESHOLD`| `0.5`                | Ambang batas kepercayaan deteksi (0.0–1.0)     |
| `YOLO_DEVICE`             | `cpu`                 | Device inferensi (`cpu` atau `cuda`)            |
| `TELEGRAM_BOT_TOKEN`      | *(wajib jika notif)*  | Token bot Telegram                              |
| `TELEGRAM_CHAT_ID`        | *(wajib jika notif)*  | Chat ID tujuan notifikasi                       |
| `TEMP_DIR`                | `temp`                | Direktori penyimpanan gambar sementara          |
| `UPLOAD_DIR`              | `uploads/detection`   | Direktori output gambar beranotasi              |

---

## Menjalankan Worker

```bash
python main.py
```

Worker akan berjalan dan menunggu pesan dari queue RabbitMQ. Gunakan `Ctrl+C` untuk menghentikan worker secara graceful.

### Contoh output log

```
2024-01-15 10:30:00 | INFO  | Connected to MongoDB
2024-01-15 10:30:01 | INFO  | Connected to RabbitMQ, consuming queue: detection.yolo
2024-01-15 10:30:15 | INFO  | [MSG] raw_image_id=abc123 | Downloading image...
2024-01-15 10:30:16 | INFO  | [YOLO] Detected 3 objects: person(0.92), car(0.87), motorcycle(0.75)
2024-01-15 10:30:16 | INFO  | [DB] Detection saved: det_id=xyz789
2024-01-15 10:30:17 | INFO  | [TELEGRAM] Notification sent
2024-01-15 10:30:17 | INFO  | [MSG] Message acknowledged
```

---

## Struktur Proyek

```
worker_yolo/
├── main.py                      # Entry point — consumer loop utama
├── config.py                    # Manajemen konfigurasi dari .env
├── logger.py                    # Setup logging (loguru)
├── requirements.txt             # Dependensi Python
├── .env                         # Environment variables (tidak di-commit)
├── .env.example                 # Template konfigurasi
│
├── services/                    # Layer layanan
│   ├── yolo_service.py         # Unduh gambar, inferensi YOLO, anotasi
│   ├── rabbitmq.py             # Koneksi & konsumsi RabbitMQ
│   ├── database.py             # Koneksi MongoDB & indexing
│   └── telegram_service.py     # Notifikasi Telegram
│
├── repositories/                # Layer akses data (MongoDB)
│   ├── raw_image_repository.py # CRUD koleksi raw_images
│   └── detection_repository.py # CRUD koleksi detections
│
├── logs/                        # File log (auto-generated)
│   ├── combined.log            # Semua log (rotasi 10 MB, simpan 30 hari)
│   └── error.log               # Log error saja (rotasi 5 MB, simpan 30 hari)
│
├── temp/                        # Gambar sementara selama pemrosesan
└── uploads/detection/           # Output gambar beranotasi
```

---

## Skema Database MongoDB

### Koleksi `raw_images`

| Field        | Tipe       | Keterangan                                          |
|-------------|------------|-----------------------------------------------------|
| `_id`       | ObjectId   | ID dokumen                                          |
| `filename`  | string     | Nama file gambar                                    |
| `device_id` | string     | ID kamera/perangkat pengirim                        |
| `status`    | string     | Status: `received` → `processing` → `completed`/`failed` |
| `received_at` | datetime | Waktu penerimaan                                   |

### Koleksi `detections`

| Field                | Tipe       | Keterangan                              |
|----------------------|------------|-----------------------------------------|
| `_id`               | ObjectId   | ID dokumen                              |
| `raw_image_id`      | ObjectId   | Referensi ke `raw_images`               |
| `filename`          | string     | Nama file gambar                        |
| `device_id`         | string     | ID kamera/perangkat                     |
| `original_image_url`| string     | URL gambar asli                         |
| `detected_image_path`| string    | Path gambar beranotasi                  |
| `total_objects`     | int        | Jumlah objek terdeteksi                 |
| `objects`           | array      | Daftar objek: `class_name`, `confidence`, `bbox` |
| `detected_at`       | datetime   | Waktu deteksi                           |

---

## Penanganan Error & Resiliensi

- **Retry dengan exponential backoff** saat mengunduh gambar (3 percobaan)
- **Reconnect otomatis** ke RabbitMQ dengan delay yang dapat dikonfigurasi
- **Reconnect otomatis** ke MongoDB dengan timeout handling
- **Dead Letter Queue (DLQ)**: pesan dikirim ke `detection.yolo.dlq` setelah melebihi `RABBITMQ_MAX_RETRIES`
- **Graceful shutdown** melalui signal `SIGINT`/`SIGTERM`
- Notifikasi Telegram **tidak wajib** — dilewati jika token tidak dikonfigurasi

---

## Pengembangan

### Menambah model YOLO baru

1. Letakkan file `.pt` di direktori root
2. Ubah `YOLO_MODEL` di `.env` sesuai nama file baru
3. Restart worker

### Mengganti device inferensi ke GPU

```env
YOLO_DEVICE=cuda
```

Pastikan CUDA dan PyTorch dengan dukungan GPU sudah terinstall.

---

## Lisensi

Proyek ini dibuat untuk keperluan akademik — mata kuliah **Sistem Cerdas dan Otomasi**, Program Studi Teknik Informatika.
