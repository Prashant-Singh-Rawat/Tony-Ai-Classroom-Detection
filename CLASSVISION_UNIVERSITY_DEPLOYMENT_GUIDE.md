# CLASSVISION AI — UNIVERSITY DEPLOYMENT & OPERATIONS MANUAL
**Enterprise Institutional Infrastructure, Edge Camera Networks & Server Setup**  
**Classification: Institutional DevOps & Systems Administration Guide**  
**Target Environment: University Campus Datacenter & Departmental Edge Nodes**  
**Version: 2.0 (Production Release)**

---

## 1. Hardware & Infrastructure Prerequisites

### 1.1 Central Campus Server (Cluster Node)
- **Processor:** 16-Core Intel Xeon Scalable or AMD EPYC (3.0 GHz+)
- **System Memory:** 64 GB DDR4/DDR5 ECC RAM
- **Dedicated Accelerator:** NVIDIA RTX A4000 (16GB VRAM) or RTX 4080 (16GB VRAM)
- **Primary Storage:** 1 TB NVMe SSD (Database & System)
- **Secondary Storage:** 4 TB Enterprise HDD / NAS (Lecture Archives & Video Storage)
- **Operating System:** Ubuntu Server 22.04 LTS or 24.04 LTS (x86_64)

### 1.2 Classroom Edge Node (Per 4–6 Classrooms)
- **Processor:** 8-Core Intel Core i7 / AMD Ryzen 7
- **System Memory:** 16 GB to 32 GB RAM
- **Dedicated Accelerator:** NVIDIA GeForce RTX 3060 / 4060 or GTX 1650 (4GB VRAM)
- **Network Interface:** Dual Gigabit Ethernet (NIC 1: Campus Intranet; NIC 2: Isolated Camera VLAN)

---

## 2. Network Topology & Port Allocations

```mermaid
graph TD
    subgraph VLAN10["Isolated Camera Security VLAN (10.0.10.0/24)"]
        CAM1["CS-101 IP Camera (RTSP :554)"]
        CAM2["EXAM-01 IP Camera (RTSP :554)"]
        CAM3["LAB-01 IP Camera (RTSP :554)"]
    end

    subgraph EDGE["Classroom Edge AI Ingestion Server"]
        GSTREAMER["RTSP Stream Transcoder / Buffer"]
        YOLO_WORKER["YOLO Pose & Tracking Engine"]
        FACE_WORKER["RetinaFace + ArcFace Verification Engine"]
    end

    subgraph DC["Central University Datacenter"]
        NGINX["Nginx TLS Reverse Proxy (:443)"]
        FASTAPI["ClassVision Backend Cluster (:8000)"]
        PG["PostgreSQL 16 Database + pgvector (:5432)"]
        REDIS["Redis Cache & Session Broker (:6379)"]
    end

    subgraph CLIENTS["Campus Endpoints (Intranet & Wi-Fi)"]
        ADMIN_PC["Administrator Workstation"]
        FAC_LAPTOP["Faculty Terminal"]
        INV_TABLET["Invigilator Hall Tablet"]
    end

    VLAN10 --> EDGE
    EDGE --> FASTAPI
    FASTAPI --> PG & REDIS
    CLIENTS --> NGINX --> FASTAPI
```

### Required Port Allocations:
- `80/TCP` — HTTP (Redirected to 443 HTTPS via Nginx)
- `443/TCP` — HTTPS (Institutional Frontend & REST API Gateway)
- `8000/TCP` — FastAPI Uvicorn Application Server (Internal only, proxied)
- `5432/TCP` — PostgreSQL Enterprise Database
- `554/TCP` — RTSP Streaming Protocol (Restricted to Camera VLAN)

---

## 3. Database Migration: SQLite to PostgreSQL 16 with pgvector

To transition from the local single-file SQLite database to production high-availability PostgreSQL:

### Step 1: Install PostgreSQL 16 & pgvector extension
```bash
sudo apt update
sudo apt install -y postgresql-16 postgresql-16-pgvector
sudo -u postgres psql -c "CREATE DATABASE classvision_db;"
sudo -u postgres psql -c "CREATE USER cv_admin WITH PASSWORD 'Enterprise@ClassVision2026!';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE classvision_db TO cv_admin;"
sudo -u postgres psql -d classvision_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### Step 2: Configure Environment Variables
Update `.env` in repository root:
```ini
DATABASE_URL=postgresql+psycopg2://cv_admin:Enterprise@ClassVision2026!@127.0.0.1:5432/classvision_db
JWT_SECRET_KEY=InstitutionalMasterSecretKey2026_ClassVisionUniversity
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
```

### Step 3: Run Database Initialization & Migration Script
```bash
python scripts/seed_university_data.py
```

---

## 4. Production Service Management (Systemd)

### 4.1 Backend Service (`/etc/systemd/system/classvision-backend.service`)
```ini
[Unit]
Description=ClassVision AI University Backend Daemon
After=network.target postgresql.service

[Service]
Type=simple
User=classvision
WorkingDirectory=/opt/classvision
ExecStart=/opt/classvision/venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 4
Restart=always
RestartSec=5
EnvironmentFile=/opt/classvision/.env

[Install]
WantedBy=multi-user.target
```

### 4.2 Nginx Reverse Proxy Configuration (`/etc/nginx/sites-available/classvision.conf`)
```nginx
server {
    listen 80;
    server_name classvision.university.edu;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name classvision.university.edu;

    ssl_certificate /etc/ssl/certs/classvision_university_edu.crt;
    ssl_certificate_key /etc/ssl/private/classvision_university_edu.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Frontend Single-Page Application (SPA)
    location / {
        root /opt/classvision/frontend/dist;
        try_files $uri $uri/ /index.html;
    }

    # Backend API Routing
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket Real-Time Feeds
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
    }
}
```

---

## 5. Routine Maintenance & Backup Procedures

1. **Automated Daily Database Dump (Cron):**
   ```bash
   0 2 * * * pg_dump -U cv_admin -Fc classvision_db > /backup/classvision_$(date +\%F).dump
   ```
2. **Biometric Gallery Synchronization:**
   The ArcFace biometric gallery is automatically loaded into RAM upon backend initialization. When new students are registered or photos updated, `reload_face_gallery()` synchronizes in-memory search matrices in $< 15\text{ ms}$ with zero server downtime.
3. **Log Rotation:**
   Configured via standard Linux `logrotate` to maintain a 30-day sliding window for access and error logs.

