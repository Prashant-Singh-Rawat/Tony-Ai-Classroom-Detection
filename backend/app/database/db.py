"""
backend/app/database/db.py — SQLAlchemy Database Engine
========================================================
Manages a local SQLite database for ClassVision AI.
All data is stored locally; no cloud upload.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session as DBSession

from backend.app.database.models import Base
from backend.app.core.config import REPO_ROOT

# Dual Engine Support: PostgreSQL (Enterprise) with SQLite Fallback
DB_PATH = REPO_ROOT / "classvision_ai.db"
ENV_DB_URL = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")

if ENV_DB_URL and (ENV_DB_URL.startswith("postgresql://") or ENV_DB_URL.startswith("postgres://")):
    DATABASE_URL = ENV_DB_URL
    engine = create_engine(
        DATABASE_URL,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        echo=False,
    )
else:
    DATABASE_URL = f"sqlite:///{DB_PATH}"
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},  # Required for SQLite + threading
        echo=False,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Creates all tables if they don't already exist. Safe to call multiple times."""
    Base.metadata.create_all(bind=engine)

    # Lightweight schema migrations for existing SQLite databases
    with engine.connect() as conn:
        try:
            # Check sessions table columns
            columns = [c[1] for c in conn.exec_driver_sql("PRAGMA table_info(sessions)").fetchall()]
            if "instructor_roi_polygon" not in columns:
                conn.exec_driver_sql("ALTER TABLE sessions ADD COLUMN instructor_roi_polygon JSON;")
            if "zone_filtering_enabled" not in columns:
                conn.exec_driver_sql("ALTER TABLE sessions ADD COLUMN zone_filtering_enabled BOOLEAN DEFAULT 1;")

            # Check hand_raise_events table columns
            hre_columns = [c[1] for c in conn.exec_driver_sql("PRAGMA table_info(hand_raise_events)").fetchall()]
            if "zone_classification" not in hre_columns:
                conn.exec_driver_sql("ALTER TABLE hand_raise_events ADD COLUMN zone_classification VARCHAR(32) DEFAULT 'STUDENT_ZONE';")

            # Check students table columns
            stu_columns = [c[1] for c in conn.exec_driver_sql("PRAGMA table_info(students)").fetchall()]
            if "photo_url" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN photo_url VARCHAR(256);")
            if "photo_left_url" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN photo_left_url VARCHAR(256);")
            if "photo_right_url" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN photo_right_url VARCHAR(256);")
            if "department" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN department VARCHAR(64) DEFAULT 'Computer Science';")
            if "semester" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN semester VARCHAR(16) DEFAULT '6th';")
            if "email" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN email VARCHAR(128);")
            if "phone" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN phone VARCHAR(32);")
            if "is_active" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN is_active BOOLEAN DEFAULT 1;")
            if "registration_method" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN registration_method VARCHAR(32) DEFAULT 'TEACHER_CAMERA_REGISTRATION';")
            if "notes" not in stu_columns:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN notes TEXT;")

            conn.commit()
        except Exception:
            pass


def get_db() -> Generator[DBSession, None, None]:
    """FastAPI dependency — yields a database session and ensures proper cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

