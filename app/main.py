import os
import io
import csv
import zipfile
import json
import re
import time
import secrets
import traceback
import unicodedata
import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional
import httpx

logger = logging.getLogger("uvicorn.error")

try:
    import pymupdf
except ImportError:
    import fitz as pymupdf

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, status, Response, Request, BackgroundTasks, Query
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from fastapi.templating import Jinja2Templates
from app.config import BASE_DIR, DATA_DIR, PROTOCOLS_DIR, DB_PATH, BACKUPS_DIR
from app.database import get_db, init_db, create_sqlite_backup, perform_daily_auto_backup, log_event, extract_dates_from_pdf_text
from app.auth import verify_password, get_password_hash, create_access_token, get_current_user
from app.models import (
    UserLogin, UserCreate, UserResponse, ChangePasswordRequest,
    SemesterCreate, SemesterUpdate, SemesterResponse,
    SlotCreate, SlotUpdate, SlotResponse,
    MeasurementCreate, MeasurementUpdate, MeasurementResponse,
    PresetCreate, PresetResponse,
    EvaluationSaveRequest, AutosaveRequest, ProtocolAssignRequest, AnnotationSaveRequest,
    ProtocolMetadataUpdateRequest, BulkDeleteRequest, BulkUpdateRequest, AISettingsRequest, AdminPasswordResetRequest, ProfileUpdateRequest,
    UserAdminUpdateRequest, AutodetectResponse, AIProposalActionRequest,
    AIChatMessage, AIChatRequest, AIChatResponse,
    StudentHeartbeatRequest, ProtocolViewsResponse, StudentViewSession,
    MoodleConfig, MoodleCourseStructureResponse, MoodleDownloadRequest, MoodleUploadRequest,
    MoodlePendingSubmissionItem, MoodleDownloadSelectedRequest, MoodleGradableProtocolItem,
    AssignedTasksUpdateRequest, MoodleCredentialLoginRequest, Moodle2FACodeRequest
)
from app.moodle_service import (
    get_moodle_config, save_moodle_setting, check_moodle_session_validity,
    fetch_course_structure, fetch_pending_submissions, submit_moodle_grade, calculate_cvut_grade,
    fetch_course_user_groups_map, download_moodle_assignment_zip, extract_submissions_from_zip,
    build_moodle_feedback_zip, parse_moodle_submission_filename, MoodleAuthError, MoodleServiceError,
    moodle_keepalive_ping, moodle_pending_cache
)
from app.moodle_login_service import MoodleInteractiveLoginManager
from app.storage import save_source_file, save_corrected_file, save_bodovani_file, slugify, format_slot_folder, format_semester_folder
from app.pdf_service import extract_pdf_annotations, burn_annotations_to_pdf, format_points, calculate_grade_letter
from app.ai_service import (
    analyze_protocol, get_gemini_api_key, save_gemini_api_key, get_ai_setting, save_ai_setting,
    get_gemini_paid_key, save_gemini_paid_key, get_gemini_key_mode, save_gemini_key_mode,
    get_gemini_thinking_level, save_gemini_thinking_level,
    get_key_tiers_to_try, get_candidate_models, build_tier_model_plan,
    build_gemini_generation_config, extract_gemini_response_text, is_paid_only_gemini_model,
    run_background_ai_analysis, generate_task_rubric, merge_ai_results,
    chat_with_ai, get_protocol_chat_history, clear_protocol_chat_history,
    get_ai_provider, get_openai_settings, call_openai_compatible,
    set_ai_progress, get_ai_progress
)
from app.version import VERSION


# Initialize Database & run daily backup check
init_db()
perform_daily_auto_backup()

app = FastAPI(title="Praktika Evaluation Studio", version=VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_dir = BASE_DIR / "app" / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# ==========================================
# MOODLE BACKGROUND KEEP-ALIVE WORKER
# ==========================================

async def _moodle_keepalive_loop():
    """Periodically sends keep-alive request to Moodle every 15 minutes to prevent idle session timeout."""
    await asyncio.sleep(30)  # Initial delay after server boot
    while True:
        try:
            alive, msg = await moodle_keepalive_ping()
            if alive:
                logger.info("Moodle keep-alive heartbeat successful.")
            else:
                logger.warning(f"Moodle keep-alive heartbeat returned inactive: {msg}")
        except Exception as e:
            logger.warning(f"Moodle keep-alive exception: {e}")

        try:
            await asyncio.sleep(15 * 60)
        except asyncio.CancelledError:
            break

@app.on_event("startup")
async def start_background_workers():
    asyncio.create_task(_moodle_keepalive_loop())

# ==========================================
# STRING & FILENAME NORMALIZATION HELPERS
# ==========================================

def normalize_latex_pdf_text(text: str) -> str:
    """
    Normalizes standalone TeX/LaTeX diacritical marks with adjacent base characters.
    Handles acute accent (´, \u00b4), caron/háček (ˇ, \u02c7), diaeresis (¨, \u00a8),
    ring (˚, \u02da), and dotless i (ı, \u0131).
    Converts to composed NFC unicode string.
    """
    if not text:
        return ""
    # Dotless i with acute
    text = text.replace('´ı', 'í').replace('ı´', 'í').replace('ı', 'i')
    # Acute accent (´)
    text = re.sub(r'´([aeiouyAEIOUY])', lambda m: m.group(1) + '\u0301', text)
    text = re.sub(r'([aeiouyAEIOUY])´', lambda m: m.group(1) + '\u0301', text)
    # Caron / háček (ˇ)
    text = re.sub(r'ˇ([cdenrstzCDENRSTZ])', lambda m: m.group(1) + '\u030c', text)
    text = re.sub(r'([cdenrstzCDENRSTZ])ˇ', lambda m: m.group(1) + '\u030c', text)
    # Ring (˚)
    text = re.sub(r'˚([uU])', lambda m: m.group(1) + '\u030a', text)
    text = re.sub(r'([uU])˚', lambda m: m.group(1) + '\u030a', text)
    # Diaeresis (¨)
    text = re.sub(r'¨([aeiouAEIOU])', lambda m: m.group(1) + '\u0308', text)
    text = re.sub(r'([aeiouAEIOU])¨', lambda m: m.group(1) + '\u0308', text)
    # Normalize to NFC
    return unicodedata.normalize('NFC', text)

def remove_accents(text: str) -> str:
    """Strips combining diacritical marks for ASCII-safe filenames and search matching."""
    if not text:
        return ""
    nfkd = unicodedata.normalize('NFKD', str(text))
    return "".join(c for c in nfkd if not unicodedata.combining(c))

def build_standard_export_filename(course_code: Optional[str], meas_num: Optional[int], student_name: Optional[str]) -> str:
    """
    Generates standardized filename:
    {Předmět}_Uloha_{číslo}_{Příjmení}_{Jméno}_opraveno.pdf
    e.g. FPRA1_Uloha_06_Petrzilek_Jakub_opraveno.pdf
    """
    course = (course_code or "FPRA1").strip().upper()
    num_str = f"{int(meas_num):02d}" if meas_num is not None else "01"
    
    clean_name = (student_name or "Student").strip()
    clean_name = normalize_latex_pdf_text(clean_name)
    parts = clean_name.split()
    if len(parts) >= 2:
        surname_raw = parts[-1]
        firstname_raw = "_".join(parts[:-1])
        surname = re.sub(r'[^a-zA-Z0-9]', '', remove_accents(surname_raw)).capitalize()
        firstname = re.sub(r'[^a-zA-Z0-9_]', '', remove_accents(firstname_raw)).capitalize()
        name_part = f"{surname}_{firstname}" if surname and firstname else (surname or firstname or "Student")
    elif len(parts) == 1:
        name_part = re.sub(r'[^a-zA-Z0-9]', '', remove_accents(parts[0])).capitalize() or "Student"
    else:
        name_part = "Student"
        
    return f"{course}_Uloha_{num_str}_{name_part}_opraveno.pdf"

# ==========================================
# GLOBAL EXCEPTION HANDLER & SYSTEM ERROR LOGGING
# ==========================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Pass-through for standard HTTP exceptions with status code < 500
    if isinstance(exc, HTTPException):
        if exc.status_code >= 500:
            client_ip = request.client.host if request.client else None
            log_event(
                level="ERROR",
                category="system",
                action="server_exception",
                details=f"{request.method} {request.url.path} -> HTTP {exc.status_code}: {exc.detail}",
                ip_address=client_ip
            )
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    client_ip = request.client.host if request.client else None
    tb = traceback.format_exc()
    tb_lines = [line.strip() for line in tb.split("\n") if line.strip()]
    short_tb = " | ".join(tb_lines[-3:]) if tb_lines else str(exc)

    user_name = None
    try:
        token = request.cookies.get("access_token")
        if token and token.startswith("Bearer "):
            raw_token = token.split(" ")[1]
            from jose import jwt
            from app.config import SECRET_KEY, ALGORITHM
            payload = jwt.decode(raw_token, SECRET_KEY, algorithms=[ALGORITHM])
            user_name = payload.get("sub")
    except Exception:
        pass

    log_event(
        level="ERROR",
        category="system",
        user_name=user_name,
        action="server_exception",
        details=f"{request.method} {request.url.path} -> {type(exc).__name__}: {str(exc)} [{short_tb[:240]}]",
        ip_address=client_ip
    )

    return JSONResponse(
        status_code=500,
        content={"detail": f"Interní chyba serveru: {type(exc).__name__} - {str(exc)}"}
    )

# ==========================================
# AUTHENTICATION & USER MANAGEMENT
# ==========================================

@app.post("/api/auth/login")
def login(credentials: UserLogin, response: Response, request: Request):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, password_hash, full_name, role FROM users WHERE username = ?", (credentials.username,))
    user = cur.fetchone()
    conn.close()

    client_ip = request.client.host if request.client else None
    if not user or not verify_password(credentials.password, user["password_hash"]):
        log_event(
            level="WARNING",
            category="auth",
            user_id=None,
            user_name=credentials.username,
            action="login_failed",
            details="Nesprávné uživatelské jméno nebo heslo",
            ip_address=client_ip
        )
        raise HTTPException(status_code=400, detail="Nesprávné uživatelské jméno nebo heslo")

    token = create_access_token({"sub": user["username"], "role": user["role"]})
    response.set_cookie(key="access_token", value=f"Bearer {token}", httponly=True, max_age=60*60*24*7)

    log_event(
        level="INFO",
        category="auth",
        user_id=user["id"],
        user_name=user["username"],
        action="login_success",
        details=f"Přihlášen uživatel {user['full_name']} ({user['role']})",
        ip_address=client_ip
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"]
        }
    }

@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return user

@app.post("/api/auth/logout")
def logout(response: Response, request: Request, user: dict = Depends(get_current_user)):
    response.delete_cookie("access_token")
    log_event(
        level="INFO",
        category="auth",
        user_id=user.get("id"),
        user_name=user.get("username"),
        action="logout",
        details="Uživatel se odhlásil",
        ip_address=request.client.host if request.client else None
    )
    return {"status": "ok", "message": "Odhlášeno"}

@app.post("/api/auth/change-password")
def change_password(req: ChangePasswordRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],))
    row = cur.fetchone()

    if not row or not verify_password(req.old_password, row["password_hash"]):
        conn.close()
        raise HTTPException(status_code=400, detail="Současné heslo není správné")

    new_hash = get_password_hash(req.new_password)
    cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user["id"]))
    conn.commit()
    conn.close()

    log_event(
        level="INFO",
        category="auth",
        user_id=user["id"],
        user_name=user["username"],
        action="change_password",
        details="Změna vlastního hesla"
    )
    return {"status": "ok", "message": "Heslo bylo úspěšně změněno"}

@app.post("/api/auth/profile")
def update_profile(req: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    if not req.full_name or not req.full_name.strip():
        raise HTTPException(status_code=400, detail="Jméno nesmí být prázdné")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET full_name = ? WHERE id = ?", (req.full_name.strip(), user["id"]))
    conn.commit()
    conn.close()
    return {"status": "ok", "message": "Profil byl úspěšně aktualizován", "full_name": req.full_name.strip()}

@app.get("/api/users", response_model=List[UserResponse])
def list_users(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace má přístup ke správě uživatelů")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, full_name, role, COALESCE(is_active, 1) as is_active FROM users ORDER BY full_name")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.put("/api/users/{user_id}", response_model=UserResponse)
def update_user(user_id: int, req: UserAdminUpdateRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může upravovat uživatele")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, full_name, role, COALESCE(is_active, 1) as is_active FROM users WHERE id = ?", (user_id,))
    target = cur.fetchone()
    if not target:
        conn.close()
        raise HTTPException(status_code=404, detail="Uživatel nebyl nalezen")
    
    fields = []
    vals = []
    if req.full_name is not None and req.full_name.strip():
        fields.append("full_name = ?")
        vals.append(req.full_name.strip())
    if req.role is not None and req.role in ("admin", "assistant"):
        fields.append("role = ?")
        vals.append(req.role.strip())
    if req.is_active is not None:
        fields.append("is_active = ?")
        vals.append(1 if req.is_active else 0)
    
    if fields:
        vals.append(user_id)
        cur.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", tuple(vals))
        conn.commit()

    cur.execute("SELECT id, username, full_name, role, COALESCE(is_active, 1) as is_active FROM users WHERE id = ?", (user_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated

@app.post("/api/users", response_model=UserResponse)
def create_user(new_user: UserCreate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může vytvářet nové uživatele")

    conn = get_db()
    cur = conn.cursor()
    try:
        pw_hash = get_password_hash(new_user.password)
        now = datetime.now().isoformat()
        cur.execute("""
        INSERT INTO users (username, password_hash, full_name, role, created_at)
        VALUES (?, ?, ?, ?, ?)
        """, (new_user.username.strip(), pw_hash, new_user.full_name.strip(), new_user.role, now))
        user_id = cur.lastrowid
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="Uživatel s tímto jménem již existuje")
    conn.close()

    return {"id": user_id, "username": new_user.username, "full_name": new_user.full_name, "role": new_user.role}

@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může mazat uživatele")

    if user["id"] == user_id:
        raise HTTPException(status_code=400, detail="Nemůžete smazat svůj vlastní administrátorský účet")

    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Uživatel nenalezen")

        # Unassign any protocols assigned to this user so foreign keys don't fail
        cur.execute("UPDATE protocols SET evaluator_id = NULL WHERE evaluator_id = ?", (user_id,))
        # Remove presets created by this user
        cur.execute("DELETE FROM presets WHERE user_id = ?", (user_id,))
        # Delete user
        cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
    finally:
        conn.close()

    return {"status": "ok", "message": "Uživatel byl smazán"}

@app.post("/api/users/{user_id}/reset-password")
def admin_reset_password(user_id: int, req: AdminPasswordResetRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může resetovat hesla")
    if not req.new_password or len(req.new_password.strip()) < 3:
        raise HTTPException(status_code=400, detail="Nové heslo musí mít alespoň 3 znaky")
    
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, full_name FROM users WHERE id = ?", (user_id,))
    target_user = cur.fetchone()
    if not target_user:
        conn.close()
        raise HTTPException(status_code=404, detail="Uživatel nebyl nalezen")
    
    pw_hash = get_password_hash(req.new_password.strip())
    cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, user_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "message": f"Heslo pro uživatele {target_user['full_name'] or target_user['username']} bylo úspěšně nastaveno"}

# ==========================================
# USER ASSIGNED TASKS ("Moje úlohy")
# ==========================================

@app.get("/api/users/me/assigned-tasks")
def get_my_assigned_tasks(user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT assigned_tasks FROM users WHERE id = ?", (user["id"],))
    row = cur.fetchone()
    assigned_ids = []
    if row and row["assigned_tasks"]:
        try:
            assigned_ids = json.loads(row["assigned_tasks"])
        except Exception:
            assigned_ids = []

    cur.execute("SELECT id, code, number, name, semester_type, course_code, description FROM measurements ORDER BY course_code, number")
    all_meas = [dict(r) for r in cur.fetchall()]
    conn.close()

    return {
        "assigned_ids": assigned_ids,
        "measurements": all_meas
    }

@app.post("/api/users/me/assigned-tasks")
def update_my_assigned_tasks(req: AssignedTasksUpdateRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    clean_ids = [int(i) for i in req.task_ids if isinstance(i, (int, str)) and str(i).isdigit()]
    tasks_json = json.dumps(clean_ids)
    cur.execute("UPDATE users SET assigned_tasks = ? WHERE id = ?", (tasks_json, user["id"]))
    conn.commit()
    conn.close()

    return {
        "status": "ok",
        "assigned_ids": clean_ids,
        "message": "Přiřazené úlohy byly úspěšně uloženy."
    }

# ==========================================
# SEMESTERS & SLOTS (TERMÍNY)
# ==========================================

@app.get("/api/semesters", response_model=List[SemesterResponse])
def get_semesters():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, code, name, is_active FROM semesters ORDER BY id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/api/semesters", response_model=SemesterResponse)
def create_semester(item: SemesterCreate, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    try:
        cur.execute("""
        INSERT INTO semesters (code, name, is_active, created_at)
        VALUES (?, ?, ?, ?)
        """, (item.code.strip(), item.name.strip(), 1 if item.is_active else 0, now))
        sem_id = cur.lastrowid
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="Semestr s tímto kódem již existuje")
    conn.close()
    return {"id": sem_id, "code": item.code, "name": item.name, "is_active": item.is_active}

@app.post("/api/semesters/{sem_id}/activate")
def activate_semester(sem_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE semesters SET is_active = 0")
    cur.execute("UPDATE semesters SET is_active = 1 WHERE id = ?", (sem_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.put("/api/semesters/{sem_id}", response_model=SemesterResponse)
def update_semester(sem_id: int, item: SemesterUpdate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může upravovat semestry")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, is_active FROM semesters WHERE id = ?", (sem_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Semestr nebyl nalezen")
    
    try:
        cur.execute("UPDATE semesters SET code = ?, name = ? WHERE id = ?", (item.code.strip(), item.name.strip(), sem_id))
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="Semestr s tímto kódem již existuje")
    conn.close()
    return {"id": sem_id, "code": item.code.strip(), "name": item.name.strip(), "is_active": bool(row["is_active"])}

@app.delete("/api/semesters/{sem_id}")
def delete_semester(sem_id: int, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze správce aplikace může mazat semestry")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM protocols WHERE semester_id = ?", (sem_id,))
    proto_count = cur.fetchone()[0]
    if proto_count > 0:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Nelze smazat semestr, který obsahuje {proto_count} protokolů. Nejprve smažte nebo přesuňte protokoly.")
    
    cur.execute("DELETE FROM slots WHERE semester_id = ?", (sem_id,))
    cur.execute("DELETE FROM semesters WHERE id = ?", (sem_id,))
    conn.commit()
    conn.close()
    return {"status": "ok", "message": "Semestr byl smazán"}

@app.get("/api/slots", response_model=List[SlotResponse])
def get_slots(semester_id: Optional[int] = None, course_code: Optional[str] = None):
    conn = get_db()
    cur = conn.cursor()
    query = """
    SELECT id, semester_id, name, day_of_week, time_start, time_end, room, COALESCE(course_code, 'FPRA1') as course_code
    FROM slots WHERE 1=1
    """
    params = []
    if semester_id:
        query += " AND semester_id = ?"
        params.append(semester_id)
    if course_code:
        query += " AND (course_code = ? OR course_code IS NULL)"
        params.append(course_code)
    query += " ORDER BY semester_id DESC, day_of_week, time_start"
    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/api/slots", response_model=SlotResponse)
def create_slot(slot: SlotCreate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může vytvářet termíny cvičení.")
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    c_code = slot.course_code or "FPRA1"
    cur.execute("""
    INSERT INTO slots (semester_id, name, day_of_week, time_start, time_end, room, course_code, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (slot.semester_id, slot.name.strip(), slot.day_of_week.strip(), slot.time_start.strip(), slot.time_end.strip(), slot.room.strip() if slot.room else "", c_code, now))
    slot_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": slot_id,
        "semester_id": slot.semester_id,
        "name": slot.name,
        "day_of_week": slot.day_of_week,
        "time_start": slot.time_start,
        "time_end": slot.time_end,
        "room": slot.room,
        "course_code": c_code
    }

@app.put("/api/slots/{slot_id}", response_model=SlotResponse)
def update_slot(slot_id: int, slot: SlotUpdate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může upravovat termíny cvičení.")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, semester_id, name, day_of_week, time_start, time_end, room, COALESCE(course_code, 'FPRA1') as course_code FROM slots WHERE id = ?", (slot_id,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Termín nenalezen")

    name = slot.name.strip() if slot.name is not None else existing["name"]
    day_of_week = slot.day_of_week.strip() if slot.day_of_week is not None else existing["day_of_week"]
    time_start = slot.time_start.strip() if slot.time_start is not None else existing["time_start"]
    time_end = slot.time_end.strip() if slot.time_end is not None else existing["time_end"]
    room = slot.room.strip() if slot.room is not None else existing["room"]
    course_code = slot.course_code.strip() if slot.course_code is not None else existing["course_code"]

    cur.execute("""
    UPDATE slots SET name = ?, day_of_week = ?, time_start = ?, time_end = ?, room = ?, course_code = ?
    WHERE id = ?
    """, (name, day_of_week, time_start, time_end, room, course_code, slot_id))
    conn.commit()
    conn.close()
    return {
        "id": slot_id,
        "semester_id": existing["semester_id"],
        "name": name,
        "day_of_week": day_of_week,
        "time_start": time_start,
        "time_end": time_end,
        "room": room,
        "course_code": course_code
    }

@app.delete("/api/slots/{slot_id}")
def delete_slot(slot_id: int, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může mazat termíny cvičení.")
    conn = get_db()
    cur = conn.cursor()
    # Check if any protocol is assigned to this slot
    cur.execute("SELECT COUNT(*) FROM protocols WHERE slot_id = ?", (slot_id,))
    if cur.fetchone()[0] > 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Termín nelze smazat, protože obsahuje přiřazené protokoly.")

    cur.execute("DELETE FROM slots WHERE id = ?", (slot_id,))
    conn.commit()
    conn.close()
    return {"status": "ok", "message": "Termín byl smazán"}

# ==========================================
# MEASUREMENTS (ÚLOHY)
# ==========================================

@app.get("/api/measurements", response_model=List[MeasurementResponse])
def get_measurements(course_code: Optional[str] = None, semester_type: Optional[str] = None):
    conn = get_db()
    cur = conn.cursor()
    query = "SELECT id, code, number, name, COALESCE(course_code, 'FPRA1') as course_code, semester_type, description, COALESCE(instructions_text, '') as instructions_text FROM measurements WHERE 1=1"
    params = []
    if course_code:
        query += " AND course_code = ?"
        params.append(course_code)
    elif semester_type:
        query += " AND semester_type = ?"
        params.append(semester_type)
    query += " ORDER BY course_code, number ASC"
    cur.execute(query, tuple(params))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/api/measurements", response_model=MeasurementResponse)
def create_measurement(meas: MeasurementCreate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může spravovat laboratorní úlohy.")
    conn = get_db()
    cur = conn.cursor()
    c_code = meas.course_code or ("FPRA1" if meas.semester_type == "ZS" else ("FPRA2" if meas.semester_type == "LS" else "ZFM2"))
    sem_type = meas.semester_type or ("ZS" if c_code == "FPRA1" else "LS")
    cur.execute("""
    INSERT INTO measurements (code, number, name, course_code, semester_type, description, instructions_text)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (meas.code.strip(), meas.number, meas.name.strip(), c_code, sem_type, meas.description or "", meas.instructions_text or ""))
    meas_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": meas_id,
        "code": meas.code,
        "number": meas.number,
        "name": meas.name,
        "course_code": c_code,
        "semester_type": sem_type,
        "description": meas.description,
        "instructions_text": meas.instructions_text or ""
    }

@app.put("/api/measurements/{meas_id}")
def update_measurement(meas_id: int, meas: MeasurementUpdate, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může spravovat laboratorní úlohy.")
    conn = get_db()
    cur = conn.cursor()
    fields = []
    vals = []
    if meas.name is not None:
        fields.append("name = ?")
        vals.append(meas.name.strip())
    if meas.code is not None:
        fields.append("code = ?")
        vals.append(meas.code.strip())
    if meas.number is not None:
        fields.append("number = ?")
        vals.append(meas.number)
    if meas.course_code is not None:
        fields.append("course_code = ?")
        vals.append(meas.course_code.strip())
    if meas.semester_type is not None:
        fields.append("semester_type = ?")
        vals.append(meas.semester_type.strip())
    if meas.description is not None:
        fields.append("description = ?")
        vals.append(meas.description.strip())
    if meas.instructions_text is not None:
        fields.append("instructions_text = ?")
        vals.append(meas.instructions_text.strip())
    if fields:
        vals.append(meas_id)
        cur.execute(f"UPDATE measurements SET {', '.join(fields)} WHERE id = ?", tuple(vals))
        conn.commit()
    conn.close()
    return {"status": "ok"}

@app.post("/api/measurements/{meas_id}/upload-instructions")
async def upload_measurement_instructions(meas_id: int, file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může nahrávat zadání úloh.")
    contents = await file.read()
    filename = (file.filename or "").lower()
    extracted_text = ""
    if filename.endswith(".pdf"):
        try:
            doc = pymupdf.open(stream=contents, filetype="pdf")
            pages_text = [page.get_text() for page in doc]
            extracted_text = "\n\n".join(pages_text).strip()
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Chyba při čtení PDF zadání: {e}")
    else:
        try:
            extracted_text = contents.decode("utf-8").strip()
        except Exception:
            extracted_text = contents.decode("latin2", errors="ignore").strip()

    if not extracted_text:
        raise HTTPException(status_code=400, detail="Ze souboru se nepodařilo vytěžit žádný čitelný text.")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT name, number FROM measurements WHERE id = ?", (meas_id,))
    m_row = cur.fetchone()
    task_name = m_row["name"] if m_row else "Laboratorní úloha"
    task_num = m_row["number"] if m_row else 1

    try:
        rubric_text = await generate_task_rubric(extracted_text, task_name, task_num)
    except Exception as e:
        print("Rubric synthesis fallback error:", e)
        rubric_text = extracted_text[:20000]

    cur.execute("UPDATE measurements SET instructions_text = ? WHERE id = ?", (rubric_text, meas_id))
    conn.commit()
    conn.close()
    return {
        "status": "ok",
        "instructions_text": rubric_text,
        "chars_extracted": len(extracted_text),
        "rubric_generated": bool(rubric_text != extracted_text[:20000])
    }

@app.post("/api/measurements/{meas_id}/generate-rubric")
async def generate_measurement_rubric(meas_id: int, req: Optional[dict] = None, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může generovat metodiku úlohy.")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT name, number, instructions_text FROM measurements WHERE id = ?", (meas_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Úloha nenalezena")

    input_text = ""
    if req and isinstance(req, dict) and req.get("instructions_text"):
        input_text = req["instructions_text"].strip()
    if not input_text:
        input_text = (row["instructions_text"] or "").strip()

    if not input_text:
        conn.close()
        raise HTTPException(status_code=400, detail="Pro tuto úlohu není k dispozici žádný text zadání k přeformulování.")

    try:
        rubric = await generate_task_rubric(input_text, row["name"], row["number"])
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Chyba při generování rubriky: {e}")

    cur.execute("UPDATE measurements SET instructions_text = ? WHERE id = ?", (rubric, meas_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "instructions_text": rubric}

@app.delete("/api/measurements/{meas_id}")
def delete_measurement(meas_id: int, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může mazat laboratorní úlohy.")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM protocols WHERE measurement_id = ?", (meas_id,))
    if cur.fetchone()[0] > 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Úlohu nelze smazat, protože jsou k ní přiřazeny protokoly.")

    cur.execute("DELETE FROM measurements WHERE id = ?", (meas_id,))
    conn.commit()
    conn.close()
    return {"status": "ok", "message": "Úloha byla smazána"}

# ==========================================
# PRESETS (ČASTÉ CHYBY & RYCHLÉ KOMENTÁŘE)
# ==========================================

@app.get("/api/presets", response_model=List[PresetResponse])
def get_presets(type: Optional[str] = None, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    if type:
        cur.execute("""
        SELECT id, user_id, type, category, pts, text FROM presets
        WHERE type = ? AND (user_id IS NULL OR user_id = ?)
        ORDER BY (user_id = ?) DESC, category, pts DESC, id ASC
        """, (type, user["id"], user["id"]))
    else:
        cur.execute("""
        SELECT id, user_id, type, category, pts, text FROM presets
        WHERE user_id IS NULL OR user_id = ?
        ORDER BY type, (user_id = ?) DESC, category, pts DESC, id ASC
        """, (user["id"], user["id"]))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/api/presets", response_model=PresetResponse)
def create_preset(preset: PresetCreate, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    # If user is admin and explicitly requested user_id is None, make global preset; otherwise assign user["id"]
    assigned_user_id = None if (user["role"] == "admin" and preset.user_id is None) else (preset.user_id if user["role"] == "admin" else user["id"])
    cur.execute("""
    INSERT INTO presets (user_id, type, category, pts, text, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (assigned_user_id, preset.type, preset.category, preset.pts, preset.text.strip(), now))
    p_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": p_id,
        "user_id": assigned_user_id,
        "type": preset.type,
        "category": preset.category,
        "pts": preset.pts,
        "text": preset.text
    }

@app.delete("/api/presets/{preset_id}")
def delete_preset(preset_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT user_id, text FROM presets WHERE id = ?", (preset_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Předvolba nenalezena")
    if user["role"] != "admin" and row["user_id"] != user["id"]:
        conn.close()
        raise HTTPException(
            status_code=403,
            detail="Systémovou předvolbu může smazat pouze správce aplikace. Asistent smí mazat pouze své vlastní vytvořené předvolby."
        )
    cur.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
    conn.commit()
    conn.close()
    log_event(
        level="INFO",
        category="system",
        user_id=user["id"],
        user_name=user["username"],
        action="delete_preset",
        details=f"Smazána předvolba #{preset_id}: {(row['text'] or '')[:60]}"
    )
    return {"status": "ok", "message": "Předvolba byla smazána"}

# ==========================================
# PROTOCOLS MANAGEMENT & ROLE RESTRICTIONS
# ==========================================

@app.get("/api/protocols")
def list_protocols(
    semester_id: Optional[int] = None,
    slot_id: Optional[int] = None,
    measurement_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    evaluator_id: Optional[str] = None,
    search: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    conn = get_db()
    cur = conn.cursor()

    query = """
    SELECT 
        p.id, p.semester_id, p.slot_id, p.measurement_id, p.student_name,
        p.status, p.source_filename, p.corrected_filename, p.total_points, p.grade,
        p.evaluator_id, p.share_token, p.graded_at, p.submitted_at, p.measured_at, p.moodle_uploaded_at, p.created_at, p.updated_at,
        p.student_view_count, p.student_view_total_seconds, p.student_view_first_at, p.student_view_last_at,
        s.code as semester_code, s.name as semester_name,
        sl.name as slot_name, sl.day_of_week, sl.time_start, sl.time_end, sl.room as slot_room,
        m.code as measurement_code, m.number as measurement_number, m.name as measurement_name,
        u.full_name as evaluator_name
    FROM protocols p
    JOIN semesters s ON p.semester_id = s.id
    JOIN slots sl ON p.slot_id = sl.id
    JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN users u ON p.evaluator_id = u.id
    WHERE 1=1
    """
    params = []

    # Role restriction and evaluator filtering
    if user["role"] == "assistant":
        if evaluator_id == "me":
            query += " AND p.evaluator_id = ?"
            params.append(user["id"])
        elif evaluator_id == "unassigned":
            query += " AND p.evaluator_id IS NULL"
        elif evaluator_id in ("others", "other"):
            query += " AND 1=0"
        else:
            query += " AND (p.evaluator_id = ? OR p.evaluator_id IS NULL)"
            params.append(user["id"])
    else:
        # Admin or other roles - default to own protocols unless explicitly requested
        if evaluator_id == "all":
            pass  # Show all protocols from all assistants
        elif evaluator_id == "me" or evaluator_id is None or evaluator_id == "":
            query += " AND p.evaluator_id = ?"
            params.append(user["id"])
        elif evaluator_id in ("others", "other"):
            query += " AND p.evaluator_id != ? AND p.evaluator_id IS NOT NULL"
            params.append(user["id"])
        elif evaluator_id == "unassigned":
            query += " AND p.evaluator_id IS NULL"
        elif evaluator_id and str(evaluator_id).isdigit():
            query += " AND p.evaluator_id = ?"
            params.append(int(evaluator_id))

    if semester_id:
        query += " AND p.semester_id = ?"
        params.append(semester_id)
    if slot_id:
        query += " AND p.slot_id = ?"
        params.append(slot_id)
    if measurement_id:
        query += " AND p.measurement_id = ?"
        params.append(measurement_id)
    if status_filter:
        query += " AND p.status = ?"
        params.append(status_filter)
    if search:
        search_clean = remove_accents(search.strip()).lower()
        query += " AND (unaccent(p.student_name) LIKE ? OR unaccent(p.source_filename) LIKE ?)"
        params.extend([f"%{search_clean}%", f"%{search_clean}%"])

    query += " ORDER BY p.id DESC"
    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/api/protocols/upload")
async def upload_protocol(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    semester_id: int = Form(...),
    slot_id: int = Form(...),
    measurement_id: Optional[int] = Form(0),
    student_name: Optional[str] = Form(None),
    user: dict = Depends(get_current_user)
):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Podporovány jsou pouze soubory PDF")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT code FROM semesters WHERE id = ?", (semester_id,))
    sem_row = cur.fetchone()
    cur.execute("SELECT name, day_of_week, time_start, room FROM slots WHERE id = ?", (slot_id,))
    slot_row = cur.fetchone()

    if not sem_row or not slot_row:
        conn.close()
        raise HTTPException(status_code=400, detail="Neplatný semestr nebo termín")

    content = await file.read()

    # Extract first page text with LaTeX normalization for name & task autodetect
    first_page_text = ""
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
        first_page_text = doc[0].get_text() if len(doc) > 0 else ""
        doc.close()
        first_page_text = normalize_latex_pdf_text(first_page_text)
    except Exception as ex:
        print("PDF stream text extraction warning:", ex)

    # 1. Resolve Measurement (Autodetect if measurement_id is 0 or invalid)
    meas_row = None
    if measurement_id and measurement_id > 0:
        cur.execute("SELECT id, code, number, course_code FROM measurements WHERE id = ?", (measurement_id,))
        meas_row = cur.fetchone()

    if not meas_row:
        cur.execute("SELECT id, code, number, name, course_code FROM measurements ORDER BY number")
        all_meas = cur.fetchall()

        # Check filename first
        m_fn = re.search(r'(?:FPRA[12]|ZFM2)[_\s]+(\d{1,2})(?:[_\s\-.]|$)', file.filename, re.I)
        if not m_fn:
            m_fn = re.search(r'(?:uloha|meranie)[_\s]*(\d{1,2})(?:[_\s\-.]|$)', file.filename, re.I)
        if not m_fn:
            m_fn = re.search(r'^(\d{1,2})[_\s\-.]', file.filename)

        fn_num = int(m_fn.group(1)) if m_fn else None
        if fn_num:
            for m in all_meas:
                if m["number"] == fn_num:
                    meas_row = m
                    break

        # If not found in filename, check first page text
        if not meas_row and first_page_text:
            m_task = re.search(r'(?:Úloha|Meranie|Uloha|číslo úlohy)\s*[:=]?\s*(?:č\.?)?\s*(\d+)', first_page_text, re.I)
            if m_task:
                t_num = int(m_task.group(1))
                for m in all_meas:
                    if m["number"] == t_num:
                        meas_row = m
                        break
            if not meas_row:
                for m in all_meas:
                    words = [w.lower() for w in re.split(r'[\s\-,\.]+', m["name"]) if len(w) >= 5]
                    if any(w in first_page_text[:1000].lower() for w in words):
                        meas_row = m
                        break

        # Fallback to first measurement if still not detected
        if not meas_row and all_meas:
            meas_row = all_meas[0]

    if not meas_row:
        conn.close()
        raise HTTPException(status_code=400, detail="Nepodařilo se určit úlohu pro protokol")

    measurement_id = meas_row["id"]

    # 2. Resolve Student Name
    actual_student_name = student_name.strip() if student_name and student_name.strip() else ""
    if not actual_student_name or actual_student_name.lower() in ("student", "protokol", "null", "undefined"):
        if first_page_text:
            m_name = re.search(r'(?:Jm[ée]no(?:\s+a\s+\S+)?|Meno(?:\s+a\s+\S+)?|Vypracoval(?:a)?|Autor(?:ka)?|Student(?:ka)?)\s*[:=]\s*([^\n\r,]+)', first_page_text, re.I)
            if not m_name:
                m_name = re.search(r'(?:Jm[ée]no(?:\s+a\s+\S+)?|Meno(?:\s+a\s+\S+)?|Vypracoval(?:a)?|Autor(?:ka)?|Student(?:ka)?)\s*[:=]?\s*\n\s*([^\n\r,]+)', first_page_text, re.I)
            if m_name and m_name.group(1).strip():
                detected = m_name.group(1).strip()
                detected = re.sub(r'[\(\[\{].*?[\)\]\}]', '', detected).strip()
                detected = re.sub(r'\s+(?:datum|krou[zž]ek|skupina|obor|ro[cč]n[ií]k|spolupr[aá]ce|kolega).*$', '', detected, flags=re.I).strip()
                if len(detected) >= 3 and not any(k in detected.lower() for k in ["úloha", "datum", "skupina", "obor", "mereni", "meranie"]):
                    actual_student_name = detected

    if not actual_student_name:
        clean = Path(file.filename).stem
        for s in ['_opravene', '_opraveno', '-opravene', 'FPRA1_', 'FPRA2_', 'ZFM2_', 'FPRA_']:
            clean = clean.replace(s, '')
        parts = [p for p in clean.split('_') if not any(k in p.lower() for k in ["uloha", "meranie", "opraven", "fpra", "zfm"])]
        if parts:
            actual_student_name = parts[-1].capitalize()
        else:
            actual_student_name = clean.replace("_", " ")

    slot_folder = format_slot_folder(day_of_week=slot_row["day_of_week"], time_start=slot_row["time_start"], room=slot_row["room"], raw_name=slot_row["name"])
    source_path = save_source_file(
        file_bytes=content,
        filename=file.filename,
        semester_code=sem_row["code"],
        slot_name=slot_folder,
        measurement_code=meas_row["code"],
        student_name=actual_student_name
    )

    existing_annots = []
    try:
        existing_annots = extract_pdf_annotations(source_path)
    except Exception as e:
        print("Note extraction warning:", e)

    now = datetime.now().isoformat()
    meas_date, detected_sub_date = extract_dates_from_pdf_text(first_page_text)
    submitted_at_val = detected_sub_date if detected_sub_date else now
    measured_at_val = meas_date

    # Automatically assign current user (assistant or admin) as initial evaluator so it immediately appears in "Moje protokoly"
    evaluator_id = user["id"]
    share_token = secrets.token_urlsafe(16)

    cur.execute("""
    INSERT INTO protocols (
        semester_id, slot_id, measurement_id, student_name, status,
        source_filename, source_path, evaluator_id, share_token,
        submitted_at, measured_at, created_at, updated_at
    ) VALUES (?, ?, ?, ?, 'new', ?, ?, ?, ?, ?, ?, ?, ?)
    """, (semester_id, slot_id, measurement_id, actual_student_name, file.filename, str(source_path), evaluator_id, share_token, submitted_at_val, measured_at_val, now, now))
    protocol_id = cur.lastrowid

    if existing_annots:
        cur.execute("""
        INSERT INTO annotations (protocol_id, annotations_json, updated_at)
        VALUES (?, ?, ?)
        """, (protocol_id, json.dumps(existing_annots, ensure_ascii=False), now))

    conn.commit()
    conn.close()

    log_event(
        level="INFO",
        category="protocol",
        user_id=user["id"],
        user_name=user["username"],
        action="upload_protocol",
        details=f"Nahrán protokol #{protocol_id}: {actual_student_name} ({file.filename})"
    )

    # Automatically trigger background AI analysis if enabled
    if get_ai_setting("auto_analyze_on_upload", "true").lower() in ("true", "1", "yes"):
        background_tasks.add_task(run_background_ai_analysis, protocol_id)

    return {
        "id": protocol_id,
        "student_name": actual_student_name,
        "source_filename": file.filename,
        "extracted_annotations_count": len(existing_annots)
    }

@app.get("/api/protocols/{proto_id}")
def get_protocol_detail(proto_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT 
        p.*,
        s.code as semester_code, s.name as semester_name,
        sl.name as slot_name, sl.day_of_week, sl.time_start, sl.time_end, sl.room as slot_room,
        m.code as measurement_code, m.number as measurement_number, m.name as measurement_name,
        u.full_name as evaluator_name
    FROM protocols p
    JOIN semesters s ON p.semester_id = s.id
    JOIN slots sl ON p.slot_id = sl.id
    JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN users u ON p.evaluator_id = u.id
    WHERE p.id = ?
    """, (proto_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    proto = dict(row)

    # Check permission
    if user["role"] == "assistant" and proto["evaluator_id"] and proto["evaluator_id"] != user["id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Nemáte oprávnění k tomuto protokolu")

    cur.execute("SELECT * FROM evaluations WHERE protocol_id = ?", (proto_id,))
    eval_row = cur.fetchone()
    proto["evaluation"] = dict(eval_row) if eval_row else None
    if proto["evaluation"]:
        proto["evaluation"]["deductions"] = json.loads(proto["evaluation"]["deductions_json"])

    cur.execute("SELECT annotations_json FROM annotations WHERE protocol_id = ?", (proto_id,))
    annot_row = cur.fetchone()
    raw_annots = json.loads(annot_row[0]) if annot_row else []
    
    def _norm_rect_coords(r):
        if isinstance(r, (list, tuple)) and len(r) >= 4:
            return [float(r[0]), float(r[1]), float(r[2]), float(r[3])]
        elif isinstance(r, dict):
            x = float(r.get("x", r.get("x0", 0)))
            y = float(r.get("y", r.get("y0", 0)))
            w = float(r["width"]) if "width" in r else (float(r.get("x1", x)) - x)
            h = float(r.get("height", 0)) if "height" in r else (float(r.get("y1", y)) - y)
            return [x, y, x + w, y + h]
        return None

    normalized_annots = []
    for a in raw_annots:
        if isinstance(a, dict):
            if "rect" in a and a["rect"]:
                nr = _norm_rect_coords(a["rect"])
                if nr:
                    a["rect"] = nr
            if "rects" in a and a["rects"]:
                a["rects"] = [_norm_rect_coords(r) for r in a["rects"] if _norm_rect_coords(r)]
            normalized_annots.append(a)
    proto["annotations"] = normalized_annots

    # If database annotations are empty, check if PDF file contains native annotations (e.g. Acrobat)
    if not proto["annotations"]:
        pdf_to_check = proto.get("corrected_path") or proto.get("source_path")
        if pdf_to_check and Path(pdf_to_check).exists():
            try:
                extracted = extract_pdf_annotations(pdf_to_check)
                if extracted:
                    proto["annotations"] = extracted
                    cur.execute("""
                    INSERT INTO annotations (protocol_id, annotations_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(protocol_id) DO UPDATE SET
                        annotations_json = excluded.annotations_json,
                        updated_at = excluded.updated_at
                    """, (proto_id, json.dumps(extracted, ensure_ascii=False), datetime.now().isoformat()))
                    conn.commit()
            except Exception as e:
                print("Warning: could not extract native PDF annotations:", e)

    proto["ai_proposals"] = json.loads(proto["ai_proposals_json"]) if proto.get("ai_proposals_json") else None
    proto["ai_status"] = proto.get("ai_status") or ("ready" if proto.get("ai_proposals") else "idle")

    conn.close()
    return proto

@app.delete("/api/protocols/{proto_id}")
def delete_protocol(proto_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT source_path, corrected_path, evaluator_id FROM protocols WHERE id = ?", (proto_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Protokol nenalezen")

        if user["role"] == "assistant" and row["evaluator_id"] and row["evaluator_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Nemáte oprávnění smazat tento protokol")

        cur.execute("DELETE FROM evaluations WHERE protocol_id = ?", (proto_id,))
        cur.execute("DELETE FROM annotations WHERE protocol_id = ?", (proto_id,))
        cur.execute("DELETE FROM protocols WHERE id = ?", (proto_id,))
        conn.commit()
    finally:
        conn.close()

    log_event(
        level="WARNING",
        category="protocol",
        user_id=user["id"],
        user_name=user["username"],
        action="delete_protocol",
        details=f"Smazán protokol #{proto_id}"
    )

    for p in [row["source_path"], row["corrected_path"]]:
        if p and Path(p).exists():
            try:
                Path(p).unlink()
            except Exception:
                pass

    return {"status": "ok", "message": "Protokol byl smazán"}

# ==========================================
# PDF STREAMING & FILE SERVING
# ==========================================

@app.get("/api/protocols/{proto_id}/pdf/source")
def get_source_pdf(proto_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT source_path, source_filename FROM protocols WHERE id = ?", (proto_id,))
    row = cur.fetchone()
    conn.close()

    if not row or not Path(row["source_path"]).exists():
        raise HTTPException(status_code=404, detail="Soubor PDF nenalezen")

    return FileResponse(
        path=row["source_path"],
        media_type="application/pdf",
        filename=row["source_filename"]
    )

@app.get("/api/protocols/{proto_id}/pdf/corrected")
def get_corrected_pdf(proto_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.corrected_path, p.corrected_filename, p.student_name,
           m.code as measurement_code, m.number as meas_num, m.course_code as meas_course_code,
           s.code as semester_code
    FROM protocols p
    LEFT JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN semesters s ON p.semester_id = s.id
    WHERE p.id = ?
    """, (proto_id,))
    row = cur.fetchone()
    conn.close()

    if not row or not row["corrected_path"] or not Path(row["corrected_path"]).exists():
        raise HTTPException(status_code=404, detail="Opravené PDF dosud nebylo vytvořeno")

    std_filename = build_standard_export_filename(
        course_code=row["meas_course_code"] or row["semester_code"] or "FPRA1",
        meas_num=row["meas_num"],
        student_name=row["student_name"]
    )

    return FileResponse(
        path=row["corrected_path"],
        media_type="application/pdf",
        filename=std_filename,
        headers={"Content-Disposition": f'attachment; filename="{std_filename}"'}
    )

@app.get("/api/protocols/{proto_id}/export/bodovani.txt")
def download_bodovani(proto_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT e.raw_output_2, p.student_name, m.code as measurement_code
    FROM evaluations e
    JOIN protocols p ON e.protocol_id = p.id
    JOIN measurements m ON p.measurement_id = m.id
    WHERE e.protocol_id = ?
    """, (proto_id,))
    row = cur.fetchone()
    conn.close()

    if not row or not row["raw_output_2"]:
        raise HTTPException(status_code=404, detail="Hodnocení dosud nebylo uloženo")

    safe_name = slugify(row['student_name'])
    filename = f"bodovani_{safe_name}_{row['measurement_code']}.txt"
    return Response(
        content=row["raw_output_2"],
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

# ==========================================
# SAVING EVALUATION & BURNING CORRECTIONS
# ==========================================

@app.post("/api/protocols/{proto_id}/annotations")
def save_annotations(proto_id: int, req: AnnotationSaveRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    annot_json = json.dumps(req.annotations, ensure_ascii=False)

    cur.execute("""
    INSERT INTO annotations (protocol_id, annotations_json, updated_at)
    VALUES (?, ?, ?)
    ON CONFLICT(protocol_id) DO UPDATE SET
        annotations_json = excluded.annotations_json,
        updated_at = excluded.updated_at
    """, (proto_id, annot_json, now))

    cur.execute("UPDATE protocols SET status = 'in_progress', evaluator_id = COALESCE(evaluator_id, ?), updated_at = ? WHERE id = ? AND status = 'new'", (user["id"], now, proto_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "count": len(req.annotations)}

@app.post("/api/protocols/{proto_id}/evaluation")
def save_evaluation(proto_id: int, req: EvaluationSaveRequest, request: Request, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.*, s.code as semester_code, sl.name as slot_name, sl.day_of_week, sl.time_start, sl.room as slot_room,
           m.code as measurement_code, m.number as meas_num, m.course_code as meas_course_code
    FROM protocols p
    JOIN semesters s ON p.semester_id = s.id
    JOIN slots sl ON p.slot_id = sl.id
    JOIN measurements m ON p.measurement_id = m.id
    WHERE p.id = ?
    """, (proto_id,))
    proto_row = cur.fetchone()
    if not proto_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")
    proto = dict(proto_row)

    now = datetime.now().isoformat()
    deductions_raw = [d.dict() for d in req.deductions]
    deductions_json_str = json.dumps(deductions_raw, ensure_ascii=False)

    clean_override = req.manual_grade_override if (isinstance(req.manual_grade_override, str) and req.manual_grade_override.upper() in ['A', 'B', 'C', 'D', 'E', 'F']) else None
    grade_val = clean_override or (req.grade if req.grade and req.grade in ['A', 'B', 'C', 'D', 'E', 'F'] else calculate_grade_mark(req.total_points))

    cur.execute("""
    INSERT INTO evaluations (
        protocol_id, vysledky_score, diskuze_score, format_score, chyby_score,
        total_points, grade, manual_grade_override, deductions_json,
        raw_output_1, raw_output_2, general_comment, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(protocol_id) DO UPDATE SET
        vysledky_score = excluded.vysledky_score,
        diskuze_score = excluded.diskuze_score,
        format_score = excluded.format_score,
        chyby_score = excluded.chyby_score,
        total_points = excluded.total_points,
        grade = excluded.grade,
        manual_grade_override = excluded.manual_grade_override,
        deductions_json = excluded.deductions_json,
        raw_output_1 = excluded.raw_output_1,
        raw_output_2 = excluded.raw_output_2,
        general_comment = excluded.general_comment,
        updated_at = excluded.updated_at
    """, (
        proto_id, req.vysledky_score, req.diskuze_score, req.format_score, req.chyby_score,
        req.total_points, grade_val, clean_override, deductions_json_str,
        req.raw_output_1, req.raw_output_2, req.general_comment or "", now
    ))

    slot_folder = format_slot_folder(day_of_week=proto["day_of_week"], time_start=proto["time_start"], room=proto["slot_room"], raw_name=proto["slot_name"])

    save_bodovani_file(
        content=req.raw_output_2,
        semester_code=proto["semester_code"],
        slot_name=slot_folder,
        measurement_code=proto["measurement_code"],
        student_name=proto["student_name"]
    )

    std_filename = build_standard_export_filename(
        course_code=proto.get("meas_course_code") or proto.get("semester_code") or "FPRA1",
        meas_num=proto.get("meas_num"),
        student_name=proto.get("student_name")
    )
    corrected_filename = std_filename
    corrected_path_str = None

    if req.annotations is not None:
        annot_json = json.dumps(req.annotations, ensure_ascii=False)
        cur.execute("""
        INSERT INTO annotations (protocol_id, annotations_json, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(protocol_id) DO UPDATE SET
            annotations_json = excluded.annotations_json,
            updated_at = excluded.updated_at
        """, (proto_id, annot_json, now))

    if req.burn_to_pdf:
        if req.annotations is not None:
            annots = req.annotations
        else:
            cur.execute("SELECT annotations_json FROM annotations WHERE protocol_id = ?", (proto_id,))
            annot_row = cur.fetchone()
            annots = json.loads(annot_row[0]) if annot_row else []

        eval_summary = {
            "total_points": req.total_points,
            "grade": grade_val or calculate_grade_mark(req.total_points),
            "vysledky_score": req.vysledky_score,
            "diskuze_score": req.diskuze_score,
            "format_score": req.format_score,
            "chyby_score": req.chyby_score,
            "deductions": deductions_raw,
            "general_comment": req.general_comment or ""
        }

        source_path = Path(proto["source_path"])
        if not source_path.exists():
            try:
                source_path.parent.mkdir(parents=True, exist_ok=True)
                fb_doc = pymupdf.open()
                fb_page = fb_doc.new_page(width=595, height=842)
                fb_page.insert_text((50, 50), f"Protokol: {proto.get('student_name', 'Student')}\nUloha: {proto.get('measurement_code', 'Uloha')}")
                fb_doc.save(str(source_path))
                fb_doc.close()
            except Exception as ex:
                print("Could not recreate missing source PDF:", ex)

        share_tok = proto.get("share_token")
        if not share_tok:
            share_tok = secrets.token_urlsafe(16)
            cur.execute("UPDATE protocols SET share_token = ? WHERE id = ?", (share_tok, proto_id))
            conn.commit()

        base_url = str(request.base_url).rstrip("/")
        try:
            cur.execute("SELECT value FROM app_settings WHERE key = 'app_public_url'")
            setting_row = cur.fetchone()
            if setting_row and setting_row[0] and setting_row[0].strip():
                base_url = setting_row[0].strip().rstrip("/")
        except Exception:
            pass

        try:
            burned_bytes = burn_annotations_to_pdf(
                source_pdf_path=source_path,
                annotations_list=annots,
                evaluation=eval_summary,
                evaluator_name=user["full_name"],
                share_token=share_tok,
                base_url=base_url,
                student_name=proto.get("student_name"),
                task_code=proto.get("measurement_code"),
                general_comment=req.general_comment
            )
            saved_path = save_corrected_file(
                file_bytes=burned_bytes,
                filename=corrected_filename,
                semester_code=proto["semester_code"],
                slot_name=slot_folder,
                measurement_code=proto["measurement_code"],
                student_name=proto["student_name"]
            )
            corrected_path_str = str(saved_path)
        except Exception as e:
            print("PDF burning error:", e)

    target_status = "revision" if req.status == "revision" else ("graded" if req.burn_to_pdf else "in_progress")

    cur.execute("""
    UPDATE protocols SET
        status = ?,
        total_points = ?,
        grade = ?,
        evaluator_id = ?,
        corrected_filename = ?,
        corrected_path = COALESCE(?, corrected_path),
        graded_at = ?,
        updated_at = ?
    WHERE id = ?
    """, (
        target_status, req.total_points, req.grade, user["id"],
        corrected_filename, corrected_path_str, now, now, proto_id
    ))

    conn.commit()
    conn.close()

    log_event(
        level="INFO",
        category="grading",
        user_id=user["id"],
        user_name=user["username"],
        action="save_evaluation",
        details=f"Hodnocení protokolu #{proto_id}: {req.total_points} b, známka {req.grade or '-'}, status {target_status}"
    )

    return {
        "status": "ok",
        "protocol_id": proto_id,
        "total_points": req.total_points,
        "grade": req.grade,
        "protocol_status": target_status,
        "corrected_pdf_created": corrected_path_str is not None
    }

@app.post("/api/protocols/{proto_id}/autosave")
def autosave_protocol(proto_id: int, req: AutosaveRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM protocols WHERE id = ?", (proto_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    now = datetime.now().isoformat()

    if req.annotations is not None:
        annot_json = json.dumps(req.annotations, ensure_ascii=False)
        cur.execute("""
        INSERT INTO annotations (protocol_id, annotations_json, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(protocol_id) DO UPDATE SET
            annotations_json = excluded.annotations_json,
            updated_at = excluded.updated_at
        """, (proto_id, annot_json, now))

    if req.ai_proposals is not None:
        cur.execute(
            "UPDATE protocols SET ai_proposals_json = ? WHERE id = ?",
            (json.dumps(req.ai_proposals, ensure_ascii=False), proto_id)
        )

    if req.evaluation is not None:
        ev = req.evaluation
        deductions_raw = [d.dict() for d in (ev.deductions or [])]
        deductions_json_str = json.dumps(deductions_raw, ensure_ascii=False)
        clean_override = ev.manual_grade_override if (isinstance(ev.manual_grade_override, str) and ev.manual_grade_override.upper() in ['A', 'B', 'C', 'D', 'E', 'F']) else None
        tot_pts = ev.total_points if ev.total_points is not None else 10.0
        grade_val = clean_override or (ev.grade if ev.grade and ev.grade in ['A', 'B', 'C', 'D', 'E', 'F'] else calculate_grade_mark(tot_pts))
        gen_comm_val = ev.general_comment if (ev and ev.general_comment is not None) else (req.general_comment or "")
        cur.execute("""
        INSERT INTO evaluations (
            protocol_id, vysledky_score, diskuze_score, format_score, chyby_score,
            total_points, grade, manual_grade_override, deductions_json,
            raw_output_1, raw_output_2, general_comment, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(protocol_id) DO UPDATE SET
            vysledky_score = excluded.vysledky_score,
            diskuze_score = excluded.diskuze_score,
            format_score = excluded.format_score,
            chyby_score = excluded.chyby_score,
            total_points = excluded.total_points,
            grade = excluded.grade,
            manual_grade_override = excluded.manual_grade_override,
            deductions_json = excluded.deductions_json,
            raw_output_1 = excluded.raw_output_1,
            raw_output_2 = excluded.raw_output_2,
            general_comment = excluded.general_comment,
            updated_at = excluded.updated_at
        """, (
            proto_id, ev.vysledky_score or 3.0, ev.diskuze_score or 3.0, ev.format_score or 2.0, ev.chyby_score or 2.0,
            tot_pts, grade_val, clean_override, deductions_json_str,
            ev.raw_output_1 or "", ev.raw_output_2 or "", gen_comm_val or "", now
        ))

    cur.execute("""
    UPDATE protocols SET
        status = CASE WHEN status = 'new' THEN 'in_progress' ELSE status END,
        evaluator_id = COALESCE(evaluator_id, ?),
        updated_at = ?
    WHERE id = ?
    """, (user["id"], now, proto_id))

    conn.commit()
    conn.close()
    return {"status": "ok", "saved_at": now}

# Assign evaluator to protocol
@app.put("/api/protocols/{proto_id}/assign")
def assign_protocol(proto_id: int, req: ProtocolAssignRequest, user: dict = Depends(get_current_user)):
    # Assistant can only assign protocol to themselves or unassign
    if user["role"] == "assistant":
        if req.evaluator_id is not None and req.evaluator_id != user["id"]:
            raise HTTPException(status_code=403, detail="Asistent může protokol přiřadit pouze sobě nebo zrušit své přiřazení.")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, evaluator_id FROM protocols WHERE id = ?", (proto_id,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    if user["role"] == "assistant" and existing["evaluator_id"] and existing["evaluator_id"] != user["id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Nemáte oprávnění měnit přiřazení cizího protokolu.")

    eval_name = None
    if req.evaluator_id:
        cur.execute("SELECT full_name FROM users WHERE id = ?", (req.evaluator_id,))
        urow = cur.fetchone()
        if not urow:
            conn.close()
            raise HTTPException(status_code=400, detail="Uživatel nenalezen")
        eval_name = urow[0]

    now = datetime.now().isoformat()
    cur.execute("UPDATE protocols SET evaluator_id = ?, updated_at = ? WHERE id = ?", (req.evaluator_id, now, proto_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "evaluator_id": req.evaluator_id, "evaluator_name": eval_name}

# Update Protocol Metadata (Student Name, Semester, Slot, Measurement)
@app.put("/api/protocols/{proto_id}/metadata")
def update_protocol_metadata(proto_id: int, req: ProtocolMetadataUpdateRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM protocols WHERE id = ?", (proto_id,))
    proto = cur.fetchone()
    if not proto:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    # Verify target metadata exist
    cur.execute("SELECT code FROM semesters WHERE id = ?", (req.semester_id,))
    sem_row = cur.fetchone()
    cur.execute("SELECT name, day_of_week, time_start, room FROM slots WHERE id = ?", (req.slot_id,))
    slot_row = cur.fetchone()
    cur.execute("SELECT code FROM measurements WHERE id = ?", (req.measurement_id,))
    meas_row = cur.fetchone()

    if not sem_row or not slot_row or not meas_row:
        conn.close()
        raise HTTPException(status_code=400, detail="Neplatný semestr, termín nebo úloha")

    student_name = req.student_name.strip()
    if not student_name:
        conn.close()
        raise HTTPException(status_code=400, detail="Jméno studenta nesmí být prázdné")

    now = datetime.now().isoformat()
    cur.execute("""
    UPDATE protocols SET
        student_name = ?,
        semester_id = ?,
        slot_id = ?,
        measurement_id = ?,
        submitted_at = CASE WHEN ? IS NOT NULL THEN ? ELSE submitted_at END,
        measured_at = CASE WHEN ? IS NOT NULL THEN ? ELSE measured_at END,
        updated_at = ?
    WHERE id = ?
    """, (student_name, req.semester_id, req.slot_id, req.measurement_id, req.submitted_at, req.submitted_at, req.measured_at, req.measured_at, now, proto_id))
    conn.commit()
    conn.close()
    return {
        "status": "ok",
        "message": "Metadata protokolu byla úspěšně aktualizována",
        "id": proto_id,
        "student_name": student_name,
        "semester_id": req.semester_id,
        "slot_id": req.slot_id,
        "measurement_id": req.measurement_id
    }

# Bulk Delete Protocols Endpoint
@app.post("/api/protocols/bulk-delete")
def bulk_delete_protocols(req: BulkDeleteRequest, user: dict = Depends(get_current_user)):
    if not req.protocol_ids:
        return {"status": "ok", "deleted_count": 0}
    
    conn = get_db()
    deleted_count = 0
    try:
        cur = conn.cursor()
        for proto_id in req.protocol_ids:
            cur.execute("SELECT id, source_path, corrected_path, evaluator_id FROM protocols WHERE id = ?", (proto_id,))
            row = cur.fetchone()
            if not row:
                continue
            # Assistant can only delete their own protocols
            if user["role"] == "assistant" and row["evaluator_id"] and row["evaluator_id"] != user["id"]:
                continue
            
            cur.execute("DELETE FROM evaluations WHERE protocol_id = ?", (proto_id,))
            cur.execute("DELETE FROM annotations WHERE protocol_id = ?", (proto_id,))
            cur.execute("DELETE FROM protocols WHERE id = ?", (proto_id,))
            deleted_count += 1
            
            for p in [row["source_path"], row["corrected_path"]]:
                if p and Path(p).exists():
                    try:
                        Path(p).unlink()
                    except Exception:
                        pass
        conn.commit()
    finally:
        conn.close()

    if deleted_count > 0:
        log_event(
            level="WARNING",
            category="protocol",
            user_id=user["id"],
            user_name=user["username"],
            action="bulk_delete_protocols",
            details=f"Hromadně smazáno {deleted_count} protokolů (IDs: {req.protocol_ids[:10]})"
        )
        
    return {"status": "ok", "deleted_count": deleted_count}

# Bulk Update Protocols Metadata Endpoint
@app.post("/api/protocols/bulk-update")
def bulk_update_protocols(req: BulkUpdateRequest, user: dict = Depends(get_current_user)):
    if not req.protocol_ids:
        return {"status": "ok", "updated_count": 0}
    
    conn = get_db()
    updated_count = 0
    now = datetime.now().isoformat()
    try:
        cur = conn.cursor()
        for proto_id in req.protocol_ids:
            cur.execute("SELECT id, evaluator_id FROM protocols WHERE id = ?", (proto_id,))
            row = cur.fetchone()
            if not row:
                continue
            # Assistant cannot change protocols assigned to other assistants
            if user["role"] == "assistant" and row["evaluator_id"] and row["evaluator_id"] != user["id"]:
                continue
            
            updates = ["updated_at = ?"]
            params = [now]
            
            if req.semester_id is not None:
                updates.append("semester_id = ?")
                params.append(req.semester_id)
            if req.slot_id is not None:
                updates.append("slot_id = ?")
                params.append(req.slot_id)
            if req.measurement_id is not None:
                updates.append("measurement_id = ?")
                params.append(req.measurement_id)
            if req.evaluator_id is not None:
                target_eval = None if req.evaluator_id <= 0 else req.evaluator_id
                if user["role"] == "assistant" and target_eval is not None and target_eval != user["id"]:
                    pass
                else:
                    updates.append("evaluator_id = ?")
                    params.append(target_eval)
            
            params.append(proto_id)
            cur.execute(f"UPDATE protocols SET {', '.join(updates)} WHERE id = ?", params)
            updated_count += 1
            
        conn.commit()
    finally:
        conn.close()
        
    return {"status": "ok", "updated_count": updated_count}

# Autodetect Protocol Metadata Endpoint
@app.post("/api/protocols/autodetect", response_model=AutodetectResponse)
async def autodetect_protocol_metadata(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Lze analyzovat pouze soubory PDF")
    
    content = await file.read()
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Nelze otevřít PDF soubor: {str(e)}")

    page_text = doc[0].get_text() if len(doc) > 0 else ""
    page_text = normalize_latex_pdf_text(page_text)
    preview = page_text[:1200]
    filename = file.filename

    conn = get_db()
    cur = conn.cursor()

    # 1. Course Code
    course_code = "FPRA1"
    if re.search(r'praktik(?:um|a)\s*1\b|FPRA1\b', page_text, re.I) or "FPRA1" in filename:
        course_code = "FPRA1"
    elif re.search(r'praktik(?:um|a)\s*2\b|FPRA2\b', page_text, re.I) or "FPRA2" in filename:
        course_code = "FPRA2"
    elif re.search(r'základní fyzikální měření 2|ZFM2\b', page_text, re.I) or "ZFM2" in filename:
        course_code = "ZFM2"

    # 2. Student Name
    student_name = ""
    m_name = re.search(r'(?:Jm[ée]no(?:\s+a\s+\S+)?|Meno(?:\s+a\s+\S+)?|Vypracoval(?:a)?|Autor(?:ka)?|Student(?:ka)?)\s*[:=]\s*([^\n\r,]+)', page_text, re.I)
    if not m_name:
        m_name = re.search(r'(?:Jm[ée]no(?:\s+a\s+\S+)?|Meno(?:\s+a\s+\S+)?|Vypracoval(?:a)?|Autor(?:ka)?|Student(?:ka)?)\s*[:=]?\s*\n\s*([^\n\r,]+)', page_text, re.I)
    if m_name and m_name.group(1).strip():
        detected = m_name.group(1).strip()
        detected = re.sub(r'[\(\[\{].*?[\)\]\}]', '', detected).strip()
        detected = re.sub(r'\s+(?:datum|krou[zž]ek|skupina|obor|ro[cč]n[ií]k|spolupr[aá]ce|kolega).*$', '', detected, flags=re.I).strip()
        if len(detected) >= 3 and not any(k in detected.lower() for k in ["úloha", "datum", "skupina", "obor", "mereni", "meranie"]):
            student_name = detected
    if not student_name:
        clean = Path(filename).stem
        for s in ['_opravene', '_opraveno', '-opravene', 'FPRA1_', 'FPRA2_', 'ZFM2_', 'FPRA_']:
            clean = clean.replace(s, '')
        parts = [p for p in clean.split('_') if not any(k in p.lower() for k in ["uloha", "meranie", "opraven", "fpra", "zfm"])]
        student_name = parts[-1].capitalize() if parts else "Student"

    # 3. Task Number & Measurement ID
    measurement_id = None
    task_number = None

    cur.execute("SELECT id, number, name FROM measurements WHERE course_code = ? ORDER BY number", (course_code,))
    course_meas = cur.fetchall()

    # Check filename first (e.g. FPRA1_1_..., uloha1, 06 Kalorimetria...)
    m_fn = re.search(r'(?:FPRA[12]|ZFM2)[_\s]+(\d{1,2})(?:[_\s\-.]|$)', filename, re.I)
    if not m_fn:
        m_fn = re.search(r'(?:uloha|meranie)[_\s]*(\d{1,2})(?:[_\s\-.]|$)', filename, re.I)
    if not m_fn:
        m_fn = re.search(r'^(\d{1,2})[_\s\-.]', filename)
    if m_fn:
        fn_num = int(m_fn.group(1))
        for m in course_meas:
            if m["number"] == fn_num:
                task_number = fn_num
                measurement_id = m["id"]
                break

    # If not found or to corroborate, check title/content keyword matching
    if task_number is None or measurement_id is None:
        for m in course_meas:
            m_name_words = [w.lower() for w in re.split(r'[\s\-,\.]+', m["name"]) if len(w) >= 5]
            matching_words = [w for w in m_name_words if w[:5] in page_text[:1000].lower()]
            if len(matching_words) >= 2 or (len(m_name_words) == 1 and len(matching_words) == 1):
                task_number = m["number"]
                measurement_id = m["id"]
                break

    # If still not found, check regex in text
    if task_number is None:
        m_task = re.search(r'(?:Úloha|Meranie|Uloha|číslo\s*úlohy)\s*[:=]?\s*(?:č\.?)?\s*(\d+)', page_text, re.I)
        if m_task:
            task_number = int(m_task.group(1))
        else:
            m_task2 = re.search(r'(?:^|\n)\s*(\d{1,2})\s*-\s*[A-Z]', page_text)
            if m_task2:
                task_number = int(m_task2.group(1))

        if task_number is not None:
            for m in course_meas:
                if m["number"] == task_number:
                    measurement_id = m["id"]
                    break

    # 4. Slot ID
    slot_id = None
    day_map = {
        'po': 'Pondělí', 'pondělí': 'Pondělí', 'pondelok': 'Pondělí',
        'út': 'Úterý', 'ut': 'Úterý', 'úterý': 'Úterý', 'utorok': 'Úterý',
        'st': 'Středa', 'středa': 'Středa', 'streda': 'Středa',
        'čt': 'Čtvrtek', 'ct': 'Čtvrtek', 'čtvrtek': 'Čtvrtek', 'štvrtok': 'Čtvrtek',
        'pá': 'Pátek', 'pa': 'Pátek', 'pátek': 'Pátek', 'piatok': 'Pátek'
    }
    m_day = re.search(r'\b(pondělí|pondelok|úterý|utorok|středa|streda|čtvrtek|štvrtok|pátek|piatok|po|út|st|čt|pá)\b', page_text[:800], re.I)
    m_time = re.search(r'\b(\d{1,2}[:.]\d{2})\b', page_text[:800])
    detected_day = day_map.get(m_day.group(1).lower()) if m_day else None
    detected_time = m_time.group(1).replace('.', ':') if m_time else None

    if detected_day:
        cur.execute("SELECT id, time_start FROM slots WHERE course_code = ? AND day_of_week = ?", (course_code, detected_day))
        rows = cur.fetchall()
        if rows:
            slot_id = rows[0]["id"]
            if detected_time and len(rows) > 1:
                for r in rows:
                    if detected_time in str(r["time_start"] or ""):
                        slot_id = r["id"]
                        break
        else:
            cur.execute("SELECT id FROM slots WHERE day_of_week = ? LIMIT 1", (detected_day,))
            r = cur.fetchone()
            if r:
                slot_id = r["id"]

    # 5. Semester ID
    cur.execute("SELECT id FROM semesters ORDER BY id DESC LIMIT 1")
    sem_row = cur.fetchone()
    semester_id = sem_row["id"] if sem_row else 1

    conn.close()

    return AutodetectResponse(
        student_name=student_name,
        course_code=course_code,
        task_number=task_number,
        measurement_number=task_number,
        measurement_id=measurement_id,
        slot_id=slot_id,
        semester_id=semester_id,
        raw_text_preview=preview
    )

# AI Assisted Protocol Analysis
@app.post("/api/protocols/{proto_id}/ai-analyze")
async def ai_analyze_protocol_endpoint(
    proto_id: int, 
    mode: str = "merge",
    language: Optional[str] = None,
    thinking_level: Optional[str] = None,
    model: Optional[str] = None,
    background: bool = True,
    user: dict = Depends(get_current_user)
):
    try:
        # Let get_key_tiers_to_try(user) resolve user/global free+paid keys according to gemini_key_mode
        custom_key = None
        custom_model = (model or "").strip() or None

        # Verify protocol exists
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id FROM protocols WHERE id = ?", (proto_id,))
        if not cur.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Protokol nenalezen")

        if background:
            cur.execute("UPDATE protocols SET ai_status = 'analyzing' WHERE id = ?", (proto_id,))
            conn.commit()
            conn.close()
            init_model = custom_model or get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")
            init_thinking = (thinking_level or get_gemini_thinking_level("analysis")).strip().upper()
            set_ai_progress(
                proto_id,
                "preparing",
                f"Spouštím AI analýzu ({init_model}, {init_thinking})...",
                model=init_model,
                thinking_level=init_thinking,
                reset_timer=True
            )

            # Run in background to prevent Cloudflare 524 timeouts
            asyncio.create_task(run_background_ai_analysis(
                proto_id=proto_id,
                mode=mode,
                custom_key=custom_key,
                custom_model=custom_model,
                language=language,
                thinking_level=thinking_level,
                user=user
            ))
            return {
                "status": "analyzing",
                "message": "AI analýza byla spuštěna na pozadí.",
                "protocol_id": proto_id
            }

        conn.close()

        result = await analyze_protocol(proto_id, custom_key=custom_key, custom_model=custom_model, language=language, user=user, thinking_level=thinking_level)
        
        # Persist to database so proposals are never lost on reload
        conn = get_db()
        cur = conn.cursor()
        
        # If mode == 'merge', combine with existing unapproved proposals if any
        if mode == "merge":
            cur.execute("SELECT ai_proposals_json FROM protocols WHERE id = ?", (proto_id,))
            existing_row = cur.fetchone()
            if existing_row and existing_row["ai_proposals_json"]:
                try:
                    existing_data = json.loads(existing_row["ai_proposals_json"])
                    result = merge_ai_results(existing_data, result)
                except Exception as ex:
                    print("Error merging AI proposals:", ex)

        dumped = result.model_dump() if hasattr(result, "model_dump") else result.dict()
        cur.execute(
            "UPDATE protocols SET ai_proposals_json = ?, ai_status = 'ready' WHERE id = ?",
            (json.dumps(dumped, ensure_ascii=False), proto_id)
        )
        conn.commit()
        conn.close()

        log_event(
            level="INFO",
            category="ai",
            user_id=user["id"],
            user_name=user["username"],
            action="ai_analysis",
            details=f"Dokončena AI analýza pro protokol #{proto_id}"
        )

        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/protocols/{proto_id}/ai-status")
def get_ai_status_endpoint(proto_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, ai_status, ai_proposals_json FROM protocols WHERE id = ?", (proto_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Protokol nenalezen")
    
    status = row["ai_status"] or "idle"
    proposals = None
    error = None
    if row["ai_proposals_json"]:
        try:
            parsed = json.loads(row["ai_proposals_json"])
            if status == "failed" and isinstance(parsed, dict) and "error" in parsed:
                error = parsed["error"]
            elif status == "ready":
                proposals = parsed
            elif isinstance(parsed, dict) and "error" in parsed:
                error = parsed["error"]
            else:
                proposals = parsed
        except Exception:
            pass

    progress = get_ai_progress(proto_id) if status == "analyzing" else None

    return {
        "status": status,
        "proposals": proposals,
        "error": error,
        "progress": progress
    }

def calculate_grade_mark(points: float, manual_override: Optional[str] = None) -> str:
    if manual_override:
        return manual_override
    if points >= 9.00 - 1e-6:
        return "A"
    if points >= 8.00 - 1e-6:
        return "B"
    if points >= 6.00 - 1e-6:
        return "C"
    if points >= 4.00 - 1e-6:
        return "D"
    if points >= 2.00 - 1e-6:
        return "E"
    return "F"

@app.post("/api/protocols/{proto_id}/ai-proposals/action")
def ai_proposal_action(
    proto_id: int, 
    req: AIProposalActionRequest, 
    user: dict = Depends(get_current_user)
):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, ai_proposals_json, evaluator_id FROM protocols WHERE id = ?", (proto_id,))
        p_row = cur.fetchone()
        if not p_row:
            raise HTTPException(status_code=404, detail="Protokol nenalezen")

        ai_proposals = json.loads(p_row["ai_proposals_json"]) if p_row["ai_proposals_json"] else {"deductions": [], "annotations": []}
        if not isinstance(ai_proposals, dict):
            ai_proposals = {"deductions": [], "annotations": []}
        if "deductions" not in ai_proposals:
            ai_proposals["deductions"] = []
        if "annotations" not in ai_proposals:
            ai_proposals["annotations"] = []

        now = datetime.now().isoformat()
        action = req.action
        target_id = req.proposal_id
        created_annotation = None
        created_annotations = []
        deduction_added = None
        deductions_added = []

        if action == "approve_annotation":
            found_idx = -1
            found_item = None
            tid = str(target_id or "")
            for idx, a in enumerate(ai_proposals["annotations"]):
                p_id = str(a.get("proposal_id") or "")
                if (p_id and p_id == tid) or f"annot_{proto_id}_{idx+1}" == tid or f"ai_prop_{idx}" == tid or f"annot_{idx}" == tid:
                    found_idx = idx
                    found_item = a
                    break

            if found_item:
                ai_proposals["annotations"].pop(found_idx)
                raw_rect = found_item.get("rect")
                raw_point = found_item.get("point")
                created_annotation = req.annotation_data or {
                    "id": f"annot_{proto_id}_{int(time.time()*1000)}",
                    "page": int(found_item.get("page", 1)),
                    "type": "highlight",
                    "rect": raw_rect,
                    "rects": [raw_rect] if raw_rect else [],
                    "point": raw_point or ([raw_rect[0], raw_rect[1]] if raw_rect else [80, 80]),
                    "content": found_item.get("comment", ""),
                    "author": user.get("full_name") or "Vyučující",
                    "color": "#ef4444",
                    "created_at": now
                }
                cur.execute("SELECT annotations_json FROM annotations WHERE protocol_id = ?", (proto_id,))
                annot_row = cur.fetchone()
                existing_annots = json.loads(annot_row[0]) if annot_row and annot_row[0] else []
                # Check duplicate by ID
                if not any(ea.get("id") == created_annotation.get("id") for ea in existing_annots):
                    existing_annots.append(created_annotation)

                cur.execute("""
                INSERT INTO annotations (protocol_id, annotations_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(protocol_id) DO UPDATE SET
                    annotations_json = excluded.annotations_json,
                    updated_at = excluded.updated_at
                """, (proto_id, json.dumps(existing_annots, ensure_ascii=False), now))

        elif action == "reject_annotation":
            found_idx = -1
            tid = str(target_id or "")
            for idx, a in enumerate(ai_proposals["annotations"]):
                p_id = str(a.get("proposal_id") or "")
                if (p_id and p_id == tid) or f"annot_{proto_id}_{idx+1}" == tid or f"ai_prop_{idx}" == tid or f"annot_{idx}" == tid:
                    found_idx = idx
                    break
            if found_idx != -1:
                ai_proposals["annotations"].pop(found_idx)

        elif action == "approve_deduction":
            found_idx = -1
            found_d = None
            tid = str(target_id or "")
            for idx, d in enumerate(ai_proposals["deductions"]):
                p_id = str(d.get("proposal_id") or "")
                if (p_id and p_id == tid) or f"ded_{proto_id}_{idx+1}" == tid or f"ded_{idx}" == tid:
                    found_idx = idx
                    found_d = d
                    break

            if found_d:
                ai_proposals["deductions"].pop(found_idx)
                pts = float(found_d.get("pts", found_d.get("points", 0.25)))
                cat = found_d.get("category", "format")
                reason = found_d.get("reason", "Chyba v protokolu")
                deduction_added = {"category": cat, "pts": pts, "reason": reason}

                cur.execute("SELECT * FROM evaluations WHERE protocol_id = ?", (proto_id,))
                eval_row = cur.fetchone()
                existing_deds = json.loads(eval_row["deductions_json"]) if eval_row and eval_row["deductions_json"] else []
                existing_deds.append(deduction_added)

                v_score = max(0.0, 3.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "vysledky"))
                d_score = max(0.0, 3.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "diskuze"))
                f_score = max(0.0, 2.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "format"))
                c_score = max(0.0, 2.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "chyby"))
                tot = round(v_score + d_score + f_score + c_score, 3)
                grade_mark = calculate_grade_mark(tot)

                cur.execute("""
                INSERT INTO evaluations (
                    protocol_id, vysledky_score, diskuze_score, format_score, chyby_score,
                    total_points, grade, deductions_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(protocol_id) DO UPDATE SET
                    vysledky_score = excluded.vysledky_score,
                    diskuze_score = excluded.diskuze_score,
                    format_score = excluded.format_score,
                    chyby_score = excluded.chyby_score,
                    total_points = excluded.total_points,
                    grade = excluded.grade,
                    deductions_json = excluded.deductions_json,
                    updated_at = excluded.updated_at
                """, (proto_id, v_score, d_score, f_score, c_score, tot, grade_mark, json.dumps(existing_deds, ensure_ascii=False), now))

                cur.execute("UPDATE protocols SET total_points = ?, grade = ?, updated_at = ? WHERE id = ?",
                            (tot, grade_mark, now, proto_id))

        elif action == "reject_deduction":
            found_idx = -1
            for idx, d in enumerate(ai_proposals["deductions"]):
                p_id = d.get("proposal_id") or f"ded_{proto_id}_{idx+1}"
                if p_id == target_id or f"ded_{idx}" == target_id:
                    found_idx = idx
                    break
            if found_idx != -1:
                ai_proposals["deductions"].pop(found_idx)

        elif action == "approve_all_annotations":
            cur.execute("SELECT annotations_json FROM annotations WHERE protocol_id = ?", (proto_id,))
            annot_row = cur.fetchone()
            existing_annots = json.loads(annot_row[0]) if annot_row and annot_row[0] else []
            for idx, a in enumerate(ai_proposals["annotations"]):
                raw_rect = a.get("rect")
                raw_point = a.get("point")
                c_ann = {
                    "id": f"annot_{proto_id}_{int(time.time()*1000)}_{idx}",
                    "page": int(a.get("page", 1)),
                    "type": "highlight",
                    "rect": raw_rect,
                    "rects": [raw_rect] if raw_rect else [],
                    "point": raw_point or ([raw_rect[0], raw_rect[1]] if raw_rect else [80, 80]),
                    "content": a.get("comment", ""),
                    "author": user.get("full_name") or "Vyučující",
                    "color": "#ef4444",
                    "created_at": now
                }
                existing_annots.append(c_ann)
                created_annotations.append(c_ann)

            ai_proposals["annotations"] = []
            cur.execute("""
            INSERT INTO annotations (protocol_id, annotations_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(protocol_id) DO UPDATE SET
                annotations_json = excluded.annotations_json,
                updated_at = excluded.updated_at
            """, (proto_id, json.dumps(existing_annots, ensure_ascii=False), now))

        elif action == "approve_all_deductions":
            cur.execute("SELECT * FROM evaluations WHERE protocol_id = ?", (proto_id,))
            eval_row = cur.fetchone()
            existing_deds = json.loads(eval_row["deductions_json"]) if eval_row and eval_row["deductions_json"] else []

            for d in ai_proposals["deductions"]:
                pts = float(d.get("pts", d.get("points", 0.25)))
                cat = d.get("category", "format")
                reason = d.get("reason", "Chyba v protokolu")
                item = {"category": cat, "pts": pts, "reason": reason}
                existing_deds.append(item)
                deductions_added.append(item)

            ai_proposals["deductions"] = []
            v_score = max(0.0, 3.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "vysledky"))
            d_score = max(0.0, 3.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "diskuze"))
            f_score = max(0.0, 2.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "format"))
            c_score = max(0.0, 2.0 - sum(d["pts"] for d in existing_deds if d.get("category") == "chyby"))
            tot = round(v_score + d_score + f_score + c_score, 3)
            grade_mark = calculate_grade_mark(tot)

            cur.execute("""
            INSERT INTO evaluations (
                protocol_id, vysledky_score, diskuze_score, format_score, chyby_score,
                total_points, grade, deductions_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(protocol_id) DO UPDATE SET
                vysledky_score = excluded.vysledky_score,
                diskuze_score = excluded.diskuze_score,
                format_score = excluded.format_score,
                chyby_score = excluded.chyby_score,
                total_points = excluded.total_points,
                grade = excluded.grade,
                deductions_json = excluded.deductions_json,
                updated_at = excluded.updated_at
            """, (proto_id, v_score, d_score, f_score, c_score, tot, grade_mark, json.dumps(existing_deds, ensure_ascii=False), now))

            cur.execute("UPDATE protocols SET total_points = ?, grade = ?, updated_at = ? WHERE id = ?",
                        (tot, grade_mark, now, proto_id))

        cur.execute("UPDATE protocols SET ai_proposals_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(ai_proposals, ensure_ascii=False), now, proto_id))
        conn.commit()

        return {
            "status": "ok",
            "action": action,
            "proposal_id": target_id,
            "created_annotation": created_annotation,
            "created_annotations": created_annotations,
            "deduction": deduction_added,
            "deductions": deductions_added,
            "ai_proposals": ai_proposals
        }
    finally:
        conn.close()

# Interactive AI Chat Endpoints
@app.post("/api/protocols/{proto_id}/ai/chat", response_model=AIChatResponse)
async def ai_chat_endpoint(
    proto_id: int,
    req: AIChatRequest,
    user: dict = Depends(get_current_user)
):
    try:
        # Let get_key_tiers_to_try(user) resolve user/global free+paid keys according to gemini_key_mode
        custom_key = None
        custom_model = (req.model or "").strip() or user.get("custom_gemini_model")
        model_info = f" [model={custom_model}]" if custom_model else ""
        think_info = f" [thinking={req.thinking_level}]" if req.thinking_level else ""
        log_event(
            level="INFO",
            category="ai",
            user_id=user["id"],
            user_name=user["username"],
            action="ai_chat_query",
            details=f"Dotaz v chatu pro protokol #{proto_id}{model_info}{think_info}: {req.message[:120]}"
        )
        resp = await chat_with_ai(
            proto_id,
            user_message=req.message,
            custom_key=custom_key,
            custom_model=custom_model,
            language=req.language,
            user=user,
            thinking_level=req.thinking_level
        )
        return resp
    except Exception as e:
        err_msg = str(e)
        log_event(
            level="ERROR",
            category="ai",
            user_id=user.get("id"),
            user_name=user.get("username"),
            action="ai_chat_error",
            details=f"Chyba AI chatu pro protokol #{proto_id}: {err_msg}"
        )
        raise HTTPException(status_code=500, detail=err_msg)

@app.get("/api/protocols/{proto_id}/ai/chat", response_model=List[AIChatMessage])
def get_ai_chat_endpoint(
    proto_id: int,
    user: dict = Depends(get_current_user)
):
    return get_protocol_chat_history(proto_id)

@app.delete("/api/protocols/{proto_id}/ai/chat")
def clear_ai_chat_endpoint(
    proto_id: int,
    user: dict = Depends(get_current_user)
):
    clear_protocol_chat_history(proto_id)
    log_event(
        level="INFO",
        category="ai",
        user_id=user["id"],
        user_name=user["username"],
        action="ai_chat_clear",
        details=f"Vymazána historie chatu pro protokol #{proto_id}"
    )
    return {"status": "ok", "message": "Historie chatu byla vymazána."}



@app.get("/api/settings/ai")
def get_ai_settings(user: dict = Depends(get_current_user)):
    global_free_key = get_gemini_api_key()
    personal_free_key = user.get("custom_gemini_api_key") or ""
    active_free_key = personal_free_key or global_free_key
    masked_free_key = f"{active_free_key[:6]}...{active_free_key[-4:]}" if len(active_free_key) > 10 else ("***" if active_free_key else "")

    global_paid_key = get_gemini_paid_key()
    personal_paid_key = user.get("custom_gemini_api_key_paid") or ""
    active_paid_key = personal_paid_key or global_paid_key
    masked_paid_key = f"{active_paid_key[:6]}...{active_paid_key[-4:]}" if len(active_paid_key) > 10 else ("***" if active_paid_key else "")

    gemini_key_mode = get_gemini_key_mode()
    gemini_thinking_level = get_gemini_thinking_level("analysis")

    model_name = get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")
    auto_analyze = get_ai_setting("auto_analyze_on_upload", "true").lower() in ("true", "1", "yes")
    ai_language = get_ai_setting("ai_language", "cs")

    ai_provider = user.get("custom_ai_provider") or get_ai_setting("ai_provider", "gemini")
    global_openai_key = get_ai_setting("openai_api_key", "")
    personal_openai_key = user.get("custom_openai_api_key") or ""
    active_openai_key = personal_openai_key or global_openai_key
    masked_openai_key = f"{active_openai_key[:6]}...{active_openai_key[-4:]}" if len(active_openai_key) > 10 else ("***" if active_openai_key else "")
    openai_base_url = user.get("custom_openai_base_url") or get_ai_setting("openai_base_url", "https://api.groq.com/openai/v1")
    openai_model = user.get("custom_openai_model") or get_ai_setting("openai_model", "llama-3.3-70b-versatile")

    has_active_key = (bool(active_free_key) or bool(active_paid_key)) if ai_provider == "gemini" else bool(active_openai_key)

    return {
        "has_key": has_active_key,
        "has_free_key": bool(active_free_key),
        "has_paid_key": bool(active_paid_key),
        "masked_key": masked_free_key,
        "masked_free_key": masked_free_key,
        "masked_paid_key": masked_paid_key,
        "gemini_api_key": global_free_key if user["role"] == "admin" else personal_free_key,
        "gemini_api_key_paid": global_paid_key if user["role"] == "admin" else personal_paid_key,
        "personal_gemini_api_key": personal_free_key,
        "personal_gemini_api_key_paid": personal_paid_key,
        "gemini_key_mode": gemini_key_mode,
        "gemini_thinking_level": gemini_thinking_level,
        "has_openai_key": bool(active_openai_key),
        "model_name": model_name,
        "ai_provider": ai_provider,
        "openai_base_url": openai_base_url,
        "openai_api_key": global_openai_key if user["role"] == "admin" else personal_openai_key,
        "personal_openai_api_key": personal_openai_key,
        "masked_openai_key": masked_openai_key,
        "openai_model": openai_model,
        "auto_analyze_on_upload": auto_analyze,
        "ai_language": ai_language,
        "ai_enabled": True,
        "is_admin": user["role"] == "admin"
    }

def _is_valid_new_key(val: Optional[str]) -> bool:
    if val is None:
        return False
    s = val.strip()
    if not s:
        return False
    if "..." in s or s.startswith("***") or "••••" in s:
        return False
    return True

@app.post("/api/settings/ai")
def set_ai_settings(req: AISettingsRequest, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    # Personal keys can be updated by assistant
    if user["role"] == "assistant":
        raw_personal = req.personal_gemini_api_key if req.personal_gemini_api_key is not None else req.gemini_api_key
        if _is_valid_new_key(raw_personal):
            cur.execute("UPDATE users SET custom_gemini_api_key = ? WHERE id = ?", (raw_personal.strip(), user["id"]))
            conn.commit()

        raw_personal_paid = req.personal_gemini_api_key_paid if req.personal_gemini_api_key_paid is not None else req.gemini_api_key_paid
        if _is_valid_new_key(raw_personal_paid):
            cur.execute("UPDATE users SET custom_gemini_api_key_paid = ? WHERE id = ?", (raw_personal_paid.strip(), user["id"]))
            conn.commit()

        raw_personal_openai = req.personal_openai_api_key if req.personal_openai_api_key is not None else req.openai_api_key
        if _is_valid_new_key(raw_personal_openai):
            cur.execute("UPDATE users SET custom_openai_api_key = ? WHERE id = ?", (raw_personal_openai.strip(), user["id"]))
            conn.commit()

        if req.ai_provider is not None:
            cur.execute("UPDATE users SET custom_ai_provider = ? WHERE id = ?", (req.ai_provider.strip().lower(), user["id"]))
        if req.openai_base_url is not None:
            cur.execute("UPDATE users SET custom_openai_base_url = ? WHERE id = ?", (req.openai_base_url.strip(), user["id"]))
        if req.openai_model is not None:
            cur.execute("UPDATE users SET custom_openai_model = ? WHERE id = ?", (req.openai_model.strip(), user["id"]))
        conn.commit()

    # Admin can update global keys and model settings
    if user["role"] == "admin":
        key = req.gemini_api_key if req.gemini_api_key is not None else (req.api_key if req.api_key is not None else None)
        if _is_valid_new_key(key):
            save_gemini_api_key(key.strip())
        if _is_valid_new_key(req.gemini_api_key_paid):
            save_gemini_paid_key(req.gemini_api_key_paid.strip())
        if req.gemini_key_mode is not None:
            save_gemini_key_mode(req.gemini_key_mode)
        if req.gemini_thinking_level is not None:
            save_gemini_thinking_level(req.gemini_thinking_level)

        if req.model_name is not None:
            m_name = req.model_name.strip()
            save_ai_setting("gemini_model", m_name)
            save_ai_setting("ai_model", m_name)
        if req.ai_provider is not None:
            save_ai_setting("ai_provider", req.ai_provider.strip().lower())
        if req.openai_base_url is not None:
            save_ai_setting("openai_base_url", req.openai_base_url.strip())
        if _is_valid_new_key(req.openai_api_key):
            save_ai_setting("openai_api_key", req.openai_api_key.strip())
        if req.openai_model is not None:
            save_ai_setting("openai_model", req.openai_model.strip())
        if req.auto_analyze_on_upload is not None:
            save_ai_setting("auto_analyze_on_upload", "true" if req.auto_analyze_on_upload else "false")
        if req.ai_language is not None:
            save_ai_setting("ai_language", req.ai_language.strip().lower())
    else:
        if req.gemini_key_mode is not None:
            save_gemini_key_mode(req.gemini_key_mode)
        if req.gemini_thinking_level is not None:
            save_gemini_thinking_level(req.gemini_thinking_level)
        if req.ai_language is not None:
            save_ai_setting("ai_language", req.ai_language.strip().lower())
    conn.close()

    return {
        "status": "ok",
        "message": "Nastavení AI asistenta bylo uloženo",
        "is_admin": user["role"] == "admin"
    }

# Changelog API
@app.get("/api/changelog")
def get_changelog():
    candidates = [
        BASE_DIR / "CHANGELOG.md",
        BASE_DIR / "docs" / "changelog.md",
        Path(__file__).resolve().parent.parent / "CHANGELOG.md",
        Path(__file__).resolve().parent / "CHANGELOG.md",
        Path("/app/CHANGELOG.md"),
        Path("/app/docs/changelog.md")
    ]
    for p in candidates:
        if p.is_file():
            try:
                return {"content": p.read_text(encoding="utf-8")}
            except Exception:
                pass
    return {"content": "# Changelog\nSoubor changelogu nebyl nalezen."}

# Bulk ZIP Export of corrected PDFs and bodovani.txt
@app.get("/api/export/zip")
def export_protocols_zip(
    semester_id: Optional[int] = None,
    slot_id: Optional[int] = None,
    measurement_id: Optional[int] = None,
    status: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    conn = get_db()
    cur = conn.cursor()
    query = """
    SELECT p.id, p.student_name, p.status, p.corrected_path, p.source_path,
           p.source_filename, p.corrected_filename,
           s.code AS semester_code, sl.name AS slot_name, sl.day_of_week, sl.time_start,
           m.code AS measurement_code, m.number AS measurement_number
    FROM protocols p
    JOIN semesters s ON p.semester_id = s.id
    JOIN slots sl ON p.slot_id = sl.id
    JOIN measurements m ON p.measurement_id = m.id
    WHERE 1=1
    """
    params = []
    if semester_id:
        query += " AND p.semester_id = ?"
        params.append(semester_id)
    if slot_id:
        query += " AND p.slot_id = ?"
        params.append(slot_id)
    if measurement_id:
        query += " AND p.measurement_id = ?"
        params.append(measurement_id)
    if status:
        query += " AND p.status = ?"
        params.append(status)
    if user["role"] != "admin":
        query += " AND (p.evaluator_id = ? OR p.evaluator_id IS NULL)"
        params.append(user["id"])

    cur.execute(query, tuple(params))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    zip_buffer = io.BytesIO()
    added_arcnames = set()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for r in rows:
            student_slug = slugify(r["student_name"])
            prefix = f"{student_slug}_Uloha_{r['measurement_number']}"
            
            # 1. Corrected PDF if available
            if r["corrected_path"] and os.path.isfile(r["corrected_path"]):
                std_c_fname = build_standard_export_filename(
                    course_code="FPRA1",
                    meas_num=r["measurement_number"],
                    student_name=r["student_name"]
                )
                c_fname = std_c_fname
                arc = f"{prefix}/{c_fname}"
                if arc in added_arcnames:
                    arc = f"{prefix}_{r['id']}/{c_fname}"
                zf.write(r["corrected_path"], arcname=arc)
                added_arcnames.add(arc)
            # 2. bodovani.txt in corrected folder
            if r["corrected_path"]:
                bodovani_path = Path(r["corrected_path"]).parent / "bodovani.txt"
                if bodovani_path.is_file():
                    arc = f"{prefix}/bodovani.txt"
                    if arc in added_arcnames:
                        arc = f"{prefix}_{r['id']}/bodovani.txt"
                    zf.write(bodovani_path, arcname=arc)
                    added_arcnames.add(arc)
            # 3. Source PDF fallback if not yet corrected
            if not r["corrected_path"] and r["source_path"] and os.path.isfile(r["source_path"]):
                s_fname = r["source_filename"] or f"{prefix}_original.pdf"
                arc = f"{prefix}/{s_fname}"
                if arc in added_arcnames:
                    arc = f"{prefix}_{r['id']}/{s_fname}"
                zf.write(r["source_path"], arcname=arc)
                added_arcnames.add(arc)

    zip_buffer.seek(0)
    filename = f"praktika_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# CSV Export for University IS / Excel
@app.get("/api/export/csv")
def export_protocols_csv(
    semester_id: Optional[int] = None,
    slot_id: Optional[int] = None,
    measurement_id: Optional[int] = None,
    status: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    conn = get_db()
    cur = conn.cursor()
    query = """
    SELECT p.student_name, m.number AS meas_num, m.name AS meas_name,
           sl.day_of_week, sl.time_start, sl.time_end, sl.room,
           p.status, p.total_points, p.grade,
           e.vysledky_score, e.diskuze_score, e.format_score, e.chyby_score,
           u.full_name AS evaluator_name
    FROM protocols p
    JOIN semesters s ON p.semester_id = s.id
    JOIN slots sl ON p.slot_id = sl.id
    JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN evaluations e ON e.protocol_id = p.id
    LEFT JOIN users u ON p.evaluator_id = u.id
    WHERE 1=1
    """
    params = []
    if semester_id:
        query += " AND p.semester_id = ?"
        params.append(semester_id)
    if slot_id:
        query += " AND p.slot_id = ?"
        params.append(slot_id)
    if measurement_id:
        query += " AND p.measurement_id = ?"
        params.append(measurement_id)
    if status:
        query += " AND p.status = ?"
        params.append(status)
    if user["role"] != "admin":
        query += " AND (p.evaluator_id = ? OR p.evaluator_id IS NULL)"
        params.append(user["id"])

    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    conn.close()

    output = io.StringIO()
    # Write UTF-8 BOM for Microsoft Excel
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=";")
    writer.writerow([
        "Student", "Úloha", "Termín", "Místnost", "Stav",
        "Výsledky (max 3)", "Diskuze (max 3)", "Formát (max 2)", "Chyby (max 2)",
        "Celkem bodů (max 10)", "Známka", "Opravil"
    ])

    for r in rows:
        st_text = "Opraveno" if r[7] == "graded" else ("K přepracování" if r[7] == "revision" else ("Rozpracováno" if r[7] == "in_progress" else "Nový"))
        slot_text = f"{r[3]} {r[4]}–{r[5]}"
        writer.writerow([
            r[0],
            f"Úloha {r[1]}: {r[2]}",
            slot_text,
            r[6] or "",
            st_text,
            format_points(r[10]).replace(".", ",") if r[10] is not None else "",
            format_points(r[11]).replace(".", ",") if r[11] is not None else "",
            format_points(r[12]).replace(".", ",") if r[12] is not None else "",
            format_points(r[13]).replace(".", ",") if r[13] is not None else "",
            format_points(r[8]).replace(".", ",") if r[8] is not None else "",
            r[9] or "",
            r[14] or "Nepřiřazeno"
        ])

    csv_data = output.getvalue().encode("utf-8")
    filename = f"praktika_vysledky_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ==========================================
# DATABASE MANAGEMENT & BACKUPS (ADMIN ONLY)
# ==========================================

@app.get("/api/database/stats")
def get_database_stats(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor má přístup k databázi.")
    
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM protocols")
    protocols_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM evaluations")
    evaluations_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM annotations")
    annotations_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM users")
    users_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM measurements")
    measurements_cnt = cur.fetchone()[0]
    cur.execute("PRAGMA journal_mode")
    journal_mode = cur.fetchone()[0]
    conn.close()

    db_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    wal_path = DB_PATH.parent / f"{DB_PATH.name}-wal"
    wal_size = wal_path.stat().st_size if wal_path.exists() else 0

    backups = sorted(BACKUPS_DIR.glob("*.sqlite"), key=lambda p: p.stat().st_mtime, reverse=True)
    latest_backup = None
    if backups:
        b = backups[0]
        latest_backup = {
            "filename": b.name,
            "size_bytes": b.stat().st_size,
            "created_at": datetime.fromtimestamp(b.stat().st_mtime).isoformat()
        }

    return {
        "db_size_bytes": db_size,
        "wal_size_bytes": wal_size,
        "total_size_bytes": db_size + wal_size,
        "journal_mode": str(journal_mode).upper(),
        "protocols_count": protocols_cnt,
        "evaluations_count": evaluations_cnt,
        "annotations_count": annotations_cnt,
        "users_count": users_cnt,
        "measurements_count": measurements_cnt,
        "backups_count": len(backups),
        "latest_backup": latest_backup
    }

@app.get("/api/database/backup")
def download_database_backup(background_tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může stahovat zálohu databázi.")
    
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"Praktika_backup_{now_str}.sqlite"
    temp_target = BACKUPS_DIR / f"download_{backup_filename}"
    try:
        create_sqlite_backup(temp_target)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba při vytváření zálohy: {str(e)}")
    
    background_tasks.add_task(temp_target.unlink, missing_ok=True)
    log_event(
        level="INFO",
        category="database",
        user_id=user["id"],
        user_name=user["username"],
        action="backup_download",
        details=f"Stažena záloha databáze {backup_filename}"
    )
    return FileResponse(
        path=str(temp_target),
        filename=backup_filename,
        media_type="application/x-sqlite3"
    )

@app.post("/api/database/optimize")
def optimize_database(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může optimalizovat databázi.")
    
    conn = get_db()
    before_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        conn.execute("VACUUM;")
        conn.execute("ANALYZE;")
        conn.commit()
    finally:
        conn.close()

    after_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    freed = max(0, before_size - after_size)
    log_event(
        level="INFO",
        category="database",
        user_id=user["id"],
        user_name=user["username"],
        action="database_optimize",
        details=f"Optimalizace databáze: uvolněno {freed} bajtů (velikost před: {before_size}, po: {after_size})"
    )
    return {
        "status": "ok",
        "before_bytes": before_size,
        "after_bytes": after_size,
        "freed_bytes": freed,
        "message": "Databáze byla úspěšně optimalizována (VACUUM & ANALYZE provedeno)."
    }

@app.post("/api/database/restore")
async def restore_database(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může obnovovat databázi.")
    
    content = await file.read()
    if len(content) < 100 or not content.startswith(b"SQLite format 3\x00"):
        raise HTTPException(status_code=400, detail="Nahraný soubor není platnou SQLite databází.")
    
    # Safety: create pre-restore backup first!
    safety_name = f"safety_pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sqlite"
    try:
        create_sqlite_backup(BACKUPS_DIR / safety_name)
    except Exception as ex:
        print("Safety backup warning:", ex)

    # Write restored content to temp file first
    temp_restored = BACKUPS_DIR / "temp_restored.sqlite"
    with open(temp_restored, "wb") as f:
        f.write(content)

    # Verify temp file can be opened and queried
    try:
        import sqlite3
        t_conn = sqlite3.connect(str(temp_restored))
        t_cur = t_conn.cursor()
        t_cur.execute("SELECT COUNT(*) FROM users")
        u_cnt = t_cur.fetchone()[0]
        t_conn.close()
        if u_cnt == 0:
            raise ValueError("V nahrané databázi chybí uživatelé.")
    except Exception as e:
        if temp_restored.exists():
            temp_restored.unlink()
        raise HTTPException(status_code=400, detail=f"Nahraná databáze je neplatná nebo poškozená: {str(e)}")

    # Overwrite DB_PATH with safe online backup from temp
    try:
        src_conn = sqlite3.connect(str(temp_restored))
        dest_conn = get_db()
        with dest_conn:
            src_conn.backup(dest_conn)
        src_conn.close()
        dest_conn.close()
        if temp_restored.exists():
            temp_restored.unlink()
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f"Chyba při obnově databáze: {str(ex)}")

    log_event(
        level="WARNING",
        category="database",
        user_id=user["id"],
        user_name=user["username"],
        action="database_restore",
        details=f"Databáze obnovena ze souboru {file.filename} (bezpečnostní záloha: {safety_name})"
    )

    return {"status": "ok", "message": "Databáze byla úspěšně obnovena ze zálohy.", "safety_backup": safety_name}

# ==========================================
# SYSTEM DIAGNOSTICS & GEMINI TEST (ADMIN ONLY)
# ==========================================

@app.get("/api/system/diagnostics")
def get_system_diagnostics(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor má přístup k diagnostice.")
    
    import platform
    import sys
    import sqlite3

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT sqlite_version()")
    sqlite_ver = cur.fetchone()[0]
    cur.execute("PRAGMA journal_mode")
    j_mode = cur.fetchone()[0]
    conn.close()

    provider = get_ai_provider(user)
    if provider == "openai_compatible":
        cfg = get_openai_settings(user)
        key = cfg["api_key"]
        masked_key = f"{key[:6]}...{key[-4:]}" if len(key) > 10 else ("Nastaven" if key else "Není nastaven")
        preferred_model = cfg["model"]
    else:
        api_key = (user.get("custom_gemini_api_key") or get_gemini_api_key()).strip()
        masked_key = f"{api_key[:6]}...{api_key[-4:]}" if len(api_key) > 10 else ("Nastaven" if api_key else "Není nastaven")
        preferred_model = get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")

    return {
        "python_version": sys.version.split(" ")[0],
        "python_full": sys.version,
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "pymupdf_version": getattr(pymupdf, "__version__", "N/A"),
        "sqlite_version": sqlite_ver,
        "journal_mode": str(j_mode).upper(),
        "ai_provider": "OpenAI-kompatibilní" if provider == "openai_compatible" else "Google Gemini",
        "gemini_api_key_status": masked_key,
        "gemini_preferred_model": preferred_model,
        "db_path": str(DB_PATH),
        "backups_path": str(BACKUPS_DIR)
    }

@app.post("/api/system/test-ai")
@app.post("/api/system/test-gemini")
async def test_ai_connection(user: dict = Depends(get_current_user)):
    t0 = time.time()
    provider = get_ai_provider(user)
    
    if provider == "openai_compatible":
        cfg = get_openai_settings(user)
        b_url = cfg["base_url"]
        key = cfg["api_key"]
        mdl = cfg["model"]
        
        if not key:
            raise HTTPException(status_code=400, detail="Není zadán API klíč pro OpenAI/Groq providera.")
            
        messages = [{"role": "user", "content": "Odpověz jedním slovem: OK"}]
        try:
            res = await call_openai_compatible(
                messages=messages,
                temperature=0.0,
                base_url=b_url,
                api_key=key,
                model=mdl,
                timeout=25.0
            )
            latency_ms = int((time.time() - t0) * 1000)
            return {
                "success": True,
                "status_code": 200,
                "provider": "openai_compatible",
                "model": res["model"],
                "latency_ms": latency_ms,
                "reply": res["content"][:40].strip(),
                "message": f"Spojení s {res['model']} je plně funkční (odezva {latency_ms} ms)."
            }
        except Exception as e:
            latency_ms = int((time.time() - t0) * 1000)
            return {
                "success": False,
                "latency_ms": latency_ms,
                "provider": "openai_compatible",
                "model": mdl,
                "error": str(e),
                "message": f"Chyba spojení s {b_url}: {str(e)}"
            }
            
    else: # gemini
        key_tiers = get_key_tiers_to_try(user)
        if not key_tiers:
            raise HTTPException(status_code=400, detail="Není nastaven platný Gemini API klíč (ani bezplatný, ani placený).")

        model_name = get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")
        if is_paid_only_gemini_model(model_name):
            paid_tiers = [(t, k) for t, k in key_tiers if t in ("paid", "custom")]
            if not paid_tiers:
                return {
                    "success": False,
                    "status_code": 400,
                    "latency_ms": int((time.time() - t0) * 1000),
                    "provider": "gemini",
                    "model": model_name,
                    "error": "Model vyžaduje placený (Paid) Gemini API klíč.",
                    "message": f"Model {model_name} je dostupný pouze na placeném (Paid) Gemini API klíči. Zadejte prosím Paid klíč v Nastavení AI."
                }
            tier_name, api_key = paid_tiers[0]
        else:
            tier_name, api_key = key_tiers[0]

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        cfg = build_gemini_generation_config(model_name, "LOW", "text/plain", max_output_tokens=256)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json={
                    "contents": [{"parts": [{"text": "Odpověz jedním slovem: OK"}]}],
                    "generationConfig": cfg
                })
                if resp.status_code == 400 and "thinkingConfig" in cfg:
                    resp = await client.post(url, json={
                        "contents": [{"parts": [{"text": "Odpověz jedním slovem: OK"}]}],
                        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 32}
                    })
                latency_ms = int((time.time() - t0) * 1000)
                if resp.status_code == 200:
                    data = resp.json()
                    reply, _ = extract_gemini_response_text(data)
                    reply = (reply or "").strip()
                    return {
                        "success": True,
                        "status_code": 200,
                        "provider": "gemini",
                        "model": model_name,
                        "key_tier": tier_name,
                        "latency_ms": latency_ms,
                        "reply": reply,
                        "message": f"Spojení s Google Gemini ({model_name}, {tier_name} klíč) je plně funkční (odezva {latency_ms} ms)."
                    }
                else:
                    err_msg = ""
                    try:
                        err_msg = resp.json().get("error", {}).get("message", "")
                    except Exception:
                        pass
                    if not err_msg:
                        err_msg = resp.text[:150]
                    
                    if resp.status_code == 503:
                        user_hint = f"Model {model_name} je dočasně přetížen (HTTP 503 Service Unavailable). Zkuste to za okamžik nebo zvolte jiný model."
                    elif resp.status_code == 429:
                        user_hint = "Byl vyčerpán limit požadavků / kvóta (HTTP 429 Too Many Requests)."
                    elif resp.status_code in (400, 403):
                        user_hint = f"Neplatný API klíč nebo model {model_name} není pro tento klíč dostupný (HTTP {resp.status_code})."
                    else:
                        user_hint = f"HTTP {resp.status_code} ({err_msg})"

                    return {
                        "success": False,
                        "status_code": resp.status_code,
                        "latency_ms": latency_ms,
                        "provider": "gemini",
                        "model": model_name,
                        "error": err_msg or user_hint,
                        "message": f"Chyba od Gemini API: {user_hint}"
                    }
        except Exception as e:
            latency_ms = int((time.time() - t0) * 1000)
            err_desc = str(e).strip()
            if not err_desc:
                if isinstance(e, httpx.TimeoutException):
                    err_desc = "Vypršel časový limit spojení (timeout po 25 s). Model neodpověděl včas."
                elif isinstance(e, httpx.ConnectError):
                    err_desc = "Nelze navázat síťové spojení se serverem Google API (ConnectError). Zkontrolujte připojení k internetu."
                else:
                    err_desc = type(e).__name__
            return {
                "success": False,
                "latency_ms": latency_ms,
                "provider": "gemini",
                "model": model_name,
                "error": err_desc,
                "message": f"Chyba spojení s Gemini: {err_desc}"
            }

# ==========================================
# SYSTEM AUDIT LOGS (ADMIN ONLY)
# ==========================================

@app.get("/api/system/logs")
def get_system_logs(
    level: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: dict = Depends(get_current_user)
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor má přístup k systémovým logům.")

    conn = get_db()
    cur = conn.cursor()

    conditions = []
    params = []

    if level and level.strip():
        conditions.append("level = ?")
        params.append(level.strip().upper())
    if category and category.strip():
        conditions.append("category = ?")
        params.append(category.strip().lower())
    if search and search.strip():
        s = f"%{search.strip()}%"
        conditions.append("(action LIKE ? OR details LIKE ? OR user_name LIKE ?)")
        params.extend([s, s, s])

    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    cur.execute(f"SELECT COUNT(*) FROM system_logs{where_clause}", params)
    total_count = cur.fetchone()[0]

    cur.execute(
        f"SELECT id, timestamp, level, category, user_id, user_name, action, details, ip_address FROM system_logs{where_clause} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
        params + [limit, offset]
    )
    rows = cur.fetchall()
    conn.close()

    logs = [dict(r) for r in rows]
    return {
        "logs": logs,
        "total": total_count,
        "limit": limit,
        "offset": offset
    }


@app.get("/api/system/logs/export")
def export_system_logs(
    format: str = Query("csv", pattern="^(csv|json)$"),
    level: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může exportovat systémové logy.")

    conn = get_db()
    cur = conn.cursor()

    conditions = []
    params = []

    if level and level.strip():
        conditions.append("level = ?")
        params.append(level.strip().upper())
    if category and category.strip():
        conditions.append("category = ?")
        params.append(category.strip().lower())
    if search and search.strip():
        s = f"%{search.strip()}%"
        conditions.append("(action LIKE ? OR details LIKE ? OR user_name LIKE ?)")
        params.extend([s, s, s])

    where_clause = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    cur.execute(
        f"SELECT id, timestamp, level, category, user_id, user_name, action, details, ip_address FROM system_logs{where_clause} ORDER BY timestamp DESC LIMIT 5000",
        params
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    if format == "json":
        json_data = json.dumps(rows, indent=2, ensure_ascii=False)
        return Response(
            content=json_data,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="system_logs_{now_str}.json"'}
        )
    else:
        # CSV with UTF-8 BOM
        output = io.StringIO()
        output.write("\ufeff")  # BOM for Excel Czech diacritics
        writer = csv.writer(output)
        writer.writerow(["ID", "Čas", "Úroveň", "Kategorie", "ID Uživatele", "Uživatel", "Akce", "Detaily", "IP adresa"])
        for r in rows:
            writer.writerow([
                r["id"],
                r["timestamp"],
                r["level"],
                r["category"],
                r["user_id"] or "",
                r["user_name"] or "",
                r["action"],
                r["details"] or "",
                r["ip_address"] or ""
            ])
        csv_data = output.getvalue()
        return Response(
            content=csv_data.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="system_logs_{now_str}.csv"'}
        )


@app.delete("/api/system/logs")
def clear_system_logs(
    days: int = Query(30, ge=0),
    user: dict = Depends(get_current_user)
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Pouze administrátor může promazávat systémové logy.")

    conn = get_db()
    cur = conn.cursor()

    if days == 0:
        cur.execute("DELETE FROM system_logs")
        deleted_count = cur.rowcount
    else:
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        cur.execute("DELETE FROM system_logs WHERE timestamp < ?", (cutoff,))
        deleted_count = cur.rowcount

    conn.commit()
    conn.close()

    log_event(
        level="WARNING",
        category="system",
        user_id=user["id"],
        user_name=user["username"],
        action="clear_logs",
        details=f"Promazány logy starší než {days} dní (smazáno {deleted_count} záznamů)"
    )

    return {
        "status": "ok",
        "deleted_count": deleted_count,
        "message": f"Bylo smazáno {deleted_count} záznamů logů."
    }

# Client-side JavaScript Error Logging Endpoint
@app.post("/api/system/client-log")
async def log_client_error(request: Request):
    try:
        data = await request.json()
        client_ip = request.client.host if request.client else None
        msg = data.get("message", "Neznámá JS chyba")
        src = data.get("source", "")
        line = data.get("lineno", 0)
        col = data.get("colno", 0)

        user_name = None
        try:
            token = request.cookies.get("access_token")
            if token and token.startswith("Bearer "):
                raw_token = token.split(" ")[1]
                from jose import jwt
                from app.config import SECRET_KEY, ALGORITHM
                payload = jwt.decode(raw_token, SECRET_KEY, algorithms=[ALGORITHM])
                user_name = payload.get("sub")
        except Exception:
            pass

        loc = f" ({src}:{line}:{col})" if src else ""
        details = f"{msg}{loc}"[:250]

        log_event(
            level="ERROR",
            category="frontend",
            user_name=user_name,
            action="js_error",
            details=details,
            ip_address=client_ip
        )
        return {"status": "ok"}
    except Exception:
        return {"status": "error"}

# ==========================================
# PUBLIC STUDENT VIEW (SECURE SHARE TOKEN)
# ==========================================

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

@app.get("/student/{share_token}")
def redirect_student_protocol(share_token: str):
    """Redirect alternative /student/{share_token} URL to the canonical /v/{share_token} public view."""
    return RedirectResponse(url=f"/v/{share_token}", status_code=307)

@app.get("/v/{share_token}", response_class=HTMLResponse)
def view_student_protocol(share_token: str, request: Request):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.*, s.name as semester_name, sl.name as slot_name,
           m.code as measurement_code, m.name as measurement_name,
           u.full_name as evaluator_name,
           e.vysledky_score, e.diskuze_score, e.format_score, e.chyby_score,
           e.total_points as eval_total_points, e.grade as eval_grade,
           e.deductions_json, e.general_comment, e.updated_at as eval_updated_at,
           a.annotations_json
    FROM protocols p
    LEFT JOIN semesters s ON p.semester_id = s.id
    LEFT JOIN slots sl ON p.slot_id = sl.id
    LEFT JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN users u ON p.evaluator_id = u.id
    LEFT JOIN evaluations e ON p.id = e.protocol_id
    LEFT JOIN annotations a ON p.id = a.protocol_id
    WHERE p.share_token = ?
    """, (share_token,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Protokol nebyl nalezen nebo odkaz není platný.")

    proto_dict = dict(row)
    
    # Parse deductions
    raw_deds = []
    try:
        raw_deds = json.loads(proto_dict.get("deductions_json") or "[]")
    except Exception:
        raw_deds = []

    # Parse annotations to build indexed notes list
    raw_annots = []
    try:
        raw_annots = json.loads(proto_dict.get("annotations_json") or "[]")
    except Exception:
        raw_annots = []

    indexed_notes = []
    for item in raw_annots:
        content = (item.get("content") or item.get("comment") or "").strip()
        if content:
            item_type = item.get("type", "highlight")
            type_label = "Zvýrazněný text" if item_type == "highlight" else ("Volná poznámka" if item_type == "note" else "Anotace v textu")
            p_num = int(item.get("page", 1))
            rect_c = item.get("rect") or (item.get("rects")[0] if item.get("rects") else None)
            pt_c = item.get("point")
            y_pos = float(rect_c[1]) if rect_c and len(rect_c) >= 2 else (float(pt_c[1]) if pt_c and len(pt_c) >= 2 else 0.0)
            x_pos = float(rect_c[0]) if rect_c and len(rect_c) >= 1 else (float(pt_c[0]) if pt_c and len(pt_c) >= 1 else 0.0)

            indexed_notes.append({
                "page_num": p_num,
                "x": x_pos,
                "y": y_pos,
                "type_label": type_label,
                "author": item.get("author") or proto_dict.get("evaluator_name") or "Asistent",
                "content": content,
                "color": item.get("color", "#ef4444"),
                "context_snippet": ""
            })

    indexed_notes.sort(key=lambda n: (n["page_num"], n["y"], n["x"]))
    for i, n in enumerate(indexed_notes):
        n["index"] = i + 1

    total_pts = float(proto_dict.get("eval_total_points") or proto_dict.get("total_points") or 10.0)
    grade = proto_dict.get("eval_grade") or proto_dict.get("grade") or calculate_grade_letter(total_pts)
    eval_date_str = datetime.now().strftime("%d.%m.%Y")
    if proto_dict.get("eval_updated_at"):
        try:
            eval_date_str = datetime.fromisoformat(proto_dict["eval_updated_at"]).strftime("%d.%m.%Y")
        except Exception:
            pass

    return templates.TemplateResponse(
        request=request,
        name="student_view.html",
        context={
            "share_token": share_token,
            "student_name": proto_dict.get("student_name", "Student"),
            "measurement_code": proto_dict.get("measurement_code", "Úloha"),
            "measurement_name": proto_dict.get("measurement_name", "Měření"),
            "semester_name": proto_dict.get("semester_name", "Semestr"),
            "slot_name": proto_dict.get("slot_name", ""),
            "evaluator_name": proto_dict.get("evaluator_name", "Cvičící"),
            "eval_date": eval_date_str,
            "grade": grade,
            "total_points": format_points(total_pts),
            "vysledky_score": format_points(proto_dict.get("vysledky_score", 0.0)),
            "diskuze_score": format_points(proto_dict.get("diskuze_score", 0.0)),
            "format_score": format_points(proto_dict.get("format_score", 0.0)),
            "chyby_score": format_points(proto_dict.get("chyby_score", 0.0)),
            "general_comment": (proto_dict.get("general_comment") or "").strip(),
            "deductions": raw_deds,
            "indexed_notes": indexed_notes,
            "annotations_json": proto_dict.get("annotations_json") or "[]",
            "has_exported": bool(proto_dict.get("corrected_path") and Path(proto_dict["corrected_path"]).exists()),
            "has_source": bool(proto_dict.get("source_path") and Path(proto_dict["source_path"]).exists())
        }
    )

@app.get("/api/public/protocol/{share_token}/pdf")
def get_public_pdf(share_token: str, mode: str = "source"):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT corrected_path, corrected_filename, source_path, source_filename FROM protocols WHERE share_token = ?", (share_token,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Protokol nebyl nalezen")

    if mode == "exported":
        pdf_path = row["corrected_path"] if (row["corrected_path"] and Path(row["corrected_path"]).exists()) else row["source_path"]
        filename = row["corrected_filename"] or row["source_filename"] or "opraveny_protokol.pdf"
    else:
        pdf_path = row["source_path"] if (row["source_path"] and Path(row["source_path"]).exists()) else row["corrected_path"]
        filename = row["source_filename"] or row["corrected_filename"] or "protokol.pdf"

    if not pdf_path or not Path(pdf_path).exists():
        raise HTTPException(status_code=404, detail="PDF soubor nebyl na serveru nalezen")

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=filename,
        headers={"Content-Disposition": f'inline; filename="{filename}"'}
    )

@app.get("/api/public/protocol/{share_token}")
def get_public_protocol_data(share_token: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.student_name, p.status, m.code as measurement_code, m.name as measurement_name,
           u.full_name as evaluator_name, e.total_points, e.grade, e.deductions_json, e.updated_at
    FROM protocols p
    JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN users u ON p.evaluator_id = u.id
    LEFT JOIN evaluations e ON p.id = e.protocol_id
    WHERE p.share_token = ?
    """, (share_token,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Protokol nenalezen")
    d = dict(row)
    try:
        d["deductions"] = json.loads(d.get("deductions_json") or "[]")
    except Exception:
        d["deductions"] = []
    return d

# ==========================================
# STUDENT ANALYTICS & HEARTBEAT ENDPOINTS
# ==========================================

@app.post("/api/public/protocol/{share_token}/heartbeat")
async def record_student_heartbeat(share_token: str, req: StudentHeartbeatRequest, request: Request):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, student_name, student_view_count, student_view_total_seconds FROM protocols WHERE share_token = ?", (share_token,))
    prow = cur.fetchone()
    if not prow:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    proto_id = prow[0]
    # Clamp duration delta: minimum 0, maximum 30 seconds per ping
    delta = max(0, min(int(req.duration_delta or 0), 30))
    now = datetime.now().isoformat()

    user_agent = request.headers.get("user-agent", "")[:250]
    ip_addr = request.client.host if request.client else ""

    # Check if this session already exists in protocol_views
    cur.execute(
        "SELECT id, duration_seconds FROM protocol_views WHERE protocol_id = ? AND session_id = ?",
        (proto_id, req.session_id)
    )
    vrow = cur.fetchone()
    if vrow:
        new_dur = vrow[1] + delta
        cur.execute(
            "UPDATE protocol_views SET duration_seconds = ?, last_seen_at = ? WHERE id = ?",
            (new_dur, now, vrow[0])
        )
    else:
        new_dur = delta
        cur.execute("""
        INSERT INTO protocol_views (protocol_id, session_id, ip_hash, user_agent, started_at, last_seen_at, duration_seconds, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (proto_id, req.session_id, ip_addr, user_agent, now, now, delta, now))

    # Update summary aggregates in protocols table
    cur.execute("""
    UPDATE protocols SET
        student_view_count = (SELECT COUNT(DISTINCT session_id) FROM protocol_views WHERE protocol_id = ?),
        student_view_total_seconds = (SELECT COALESCE(SUM(duration_seconds), 0) FROM protocol_views WHERE protocol_id = ?),
        student_view_first_at = COALESCE(student_view_first_at, ?),
        student_view_last_at = ?
    WHERE id = ?
    """, (proto_id, proto_id, now, now, proto_id))

    conn.commit()
    conn.close()
    return {"status": "ok", "duration_seconds": new_dur}


@app.get("/api/protocols/{proto_id}/views", response_model=ProtocolViewsResponse)
def get_protocol_views_endpoint(proto_id: int, user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, student_name, student_view_count, student_view_total_seconds, student_view_first_at, student_view_last_at FROM protocols WHERE id = ?", (proto_id,))
    prow = cur.fetchone()
    if not prow:
        conn.close()
        raise HTTPException(status_code=404, detail="Protokol nenalezen")

    cur.execute("""
    SELECT id, session_id, started_at, last_seen_at, duration_seconds, user_agent
    FROM protocol_views
    WHERE protocol_id = ?
    ORDER BY id DESC
    """, (proto_id,))
    vrows = cur.fetchall()
    conn.close()

    sessions = []
    for r in vrows:
        ua = (r["user_agent"] or "").lower()
        dev = "Mobil" if ("mobi" in ua or "android" in ua or "iphone" in ua) else ("Tablet" if "ipad" in ua else "Desktop")
        sessions.append(StudentViewSession(
            id=r["id"],
            session_id=r["session_id"],
            started_at=r["started_at"],
            last_seen_at=r["last_seen_at"],
            duration_seconds=r["duration_seconds"],
            device_type=dev
        ))

    return ProtocolViewsResponse(
        protocol_id=prow["id"],
        student_name=prow["student_name"],
        view_count=prow["student_view_count"] or 0,
        total_seconds=prow["student_view_total_seconds"] or 0,
        first_viewed_at=prow["student_view_first_at"],
        last_viewed_at=prow["student_view_last_at"],
        sessions=sessions
    )

# ==========================================
# MOODLE INTEGRATION ENDPOINTS
# ==========================================

@app.get("/api/moodle/config")
def get_moodle_config_endpoint(user: dict = Depends(get_current_user)):
    cfg = get_moodle_config()
    raw_cookie = cfg.get("moodle_session", "")
    masked_cookie = f"{raw_cookie[:6]}...{raw_cookie[-4:]}" if len(raw_cookie) > 12 else ("Nastavena" if raw_cookie else "")
    return {
        "moodle_url": cfg["moodle_url"],
        "course_id": cfg["course_id"],
        "has_cookie": bool(raw_cookie),
        "masked_cookie": masked_cookie
    }


@app.post("/api/moodle/config")
def save_moodle_config_endpoint(cfg: MoodleConfig, user: dict = Depends(get_current_user)):
    if cfg.moodle_url:
        save_moodle_setting("moodle_url", cfg.moodle_url.rstrip("/"))
    if cfg.course_id:
        save_moodle_setting("moodle_course_id", cfg.course_id.strip())
    if cfg.moodle_session and cfg.moodle_session.strip():
        save_moodle_setting("moodle_session_cookie", cfg.moodle_session.strip())

    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="moodle_config_update",
        details=f"Aktualizace Moodle konfigurace pro kurz #{cfg.course_id or 'default'}"
    )
    return {"status": "ok", "message": "Konfigurace Moodle byla uložena."}


@app.post("/api/moodle/test-connection")
async def test_moodle_connection_endpoint(user: dict = Depends(get_current_user)):
    cfg = get_moodle_config()
    is_valid, msg = await check_moodle_session_validity(cfg["moodle_url"], cfg["course_id"], cfg["moodle_session"])
    if not is_valid:
        raise HTTPException(status_code=400, detail=msg)
    return {"status": "ok", "course_title": msg, "message": f"Spojení s kurzem '{msg}' je plně funkční."}


@app.post("/api/moodle/interactive-login/credentials")
def start_credential_moodle_login(req: MoodleCredentialLoginRequest, user: dict = Depends(get_current_user)):
    mgr = MoodleInteractiveLoginManager.get_instance()
    result = mgr.start_credential_login(
        username=req.username,
        password=req.password,
        moodle_url=req.moodle_url,
        course_id=req.course_id
    )
    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="moodle_credential_login_started",
        details="Spuštěno přihlášení do ČVUT Moodle přes formulář"
    )
    return result


@app.post("/api/moodle/interactive-login/submit-2fa")
def submit_moodle_2fa_code(req: Moodle2FACodeRequest, user: dict = Depends(get_current_user)):
    mgr = MoodleInteractiveLoginManager.get_instance()
    result = mgr.submit_2fa_code(req.code)
    return result


@app.post("/api/moodle/interactive-login/start")
def start_interactive_moodle_login(user: dict = Depends(get_current_user)):
    mgr = MoodleInteractiveLoginManager.get_instance()
    result = mgr.start_login()
    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="interactive_login_started",
        details="Spuštěn proces interaktivního přihlašování do Moodle"
    )
    return result


@app.get("/api/moodle/interactive-login/status")
def get_interactive_moodle_login_status(user: dict = Depends(get_current_user)):
    mgr = MoodleInteractiveLoginManager.get_instance()
    return mgr.get_status()


@app.post("/api/moodle/interactive-login/cancel")
def cancel_interactive_moodle_login(user: dict = Depends(get_current_user)):
    mgr = MoodleInteractiveLoginManager.get_instance()
    result = mgr.cancel()
    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="interactive_login_cancelled",
        details="Zrušen proces interaktivního přihlašování do Moodle"
    )
    return result


@app.post("/api/moodle/keepalive")
async def trigger_moodle_keepalive(user: dict = Depends(get_current_user)):
    alive, msg = await moodle_keepalive_ping()
    return {
        "status": "ok" if alive else "expired",
        "alive": alive,
        "message": msg
    }


@app.get("/api/moodle/course-structure", response_model=MoodleCourseStructureResponse)
async def get_moodle_course_structure_endpoint(user: dict = Depends(get_current_user)):
    try:
        data = await fetch_course_structure()
        return MoodleCourseStructureResponse(
            course_id=data["course_id"],
            course_title=data.get("course_title", ""),
            sesskey=data.get("sesskey", ""),
            assignments=data.get("assignments", []),
            groups=data.get("groups", [])
        )
    except MoodleAuthError as ae:
        raise HTTPException(status_code=401, detail=str(ae))
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f"Chyba při načítání kurzu: {str(ex)}")


@app.get("/api/moodle/pending-submissions", response_model=List[MoodlePendingSubmissionItem])
async def get_moodle_pending_submissions_endpoint(
    cmid: Optional[str] = None,
    group: Optional[str] = None,
    force_refresh: bool = False,
    user: dict = Depends(get_current_user)
):
    try:
        assigned_ids = None
        if cmid == "my_tasks":
            conn = get_db()
            cur = conn.cursor()
            cur.execute("SELECT assigned_tasks FROM users WHERE id = ?", (user["id"],))
            urow = cur.fetchone()
            conn.close()
            if urow and urow["assigned_tasks"]:
                try:
                    assigned_ids = json.loads(urow["assigned_tasks"])
                except Exception:
                    assigned_ids = []
            else:
                assigned_ids = []

        items = await fetch_pending_submissions(cmid=cmid, group=group, assigned_task_ids=assigned_ids, force_refresh=force_refresh)
        return [MoodlePendingSubmissionItem(**it) for it in items]
    except MoodleAuthError as ae:
        raise HTTPException(status_code=401, detail=str(ae))
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f"Chyba při vyhledávání neohodnocených prací: {str(ex)}")


@app.post("/api/moodle/download-selected")
async def download_selected_moodle_submissions_endpoint(
    req: MoodleDownloadSelectedRequest,
    user: dict = Depends(get_current_user)
):
    cfg = get_moodle_config()
    s_cookie = cfg.get("moodle_session", "")
    if not s_cookie:
        raise HTTPException(status_code=401, detail="Chybí cookie MoodleSession.")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT id, code, name FROM semesters WHERE is_active = 1 LIMIT 1")
    sem_row = cur.fetchone()
    if not sem_row:
        cur.execute("SELECT id, code, name FROM semesters ORDER BY id DESC LIMIT 1")
        sem_row = cur.fetchone()
    if not sem_row:
        conn.close()
        raise HTTPException(status_code=400, detail="V aplikaci neexistuje žádný aktivní semestr.")

    active_semester_id = sem_row["id"]
    active_semester_code = sem_row["code"]

    imported_items = []
    cookies = {"MoodleSession": s_cookie}
    headers = {"User-Agent": "Mozilla/5.0"}

    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True, cookies=cookies) as client:
        for it in req.items:
            # 1. Resolve slot
            slot_id = it.slot_id
            if (not slot_id or it.auto_create_slot) and it.group_name:
                cur.execute("SELECT id FROM slots WHERE semester_id = ? AND name = ?", (active_semester_id, it.group_name))
                existing_slot = cur.fetchone()
                if existing_slot:
                    slot_id = existing_slot["id"]
                else:
                    # Auto-create slot
                    day_guess = "Středa"
                    for d in ["Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek"]:
                        if d.lower() in it.group_name.lower():
                            day_guess = d
                            break
                    time_guess = "08:00"
                    t_m = re.search(r'(\d{1,2}[:.]\d{2})', it.group_name)
                    if t_m:
                        time_guess = t_m.group(1).replace(".", ":")
                    cur.execute("""
                    INSERT INTO slots (semester_id, name, day_of_week, time_start, time_end, room, course_code, created_at)
                    VALUES (?, ?, ?, ?, ?, '', 'FPRA1', datetime('now'))
                    """, (active_semester_id, it.group_name, day_guess, time_guess, "12:00"))
                    slot_id = cur.lastrowid
                    conn.commit()

            if not slot_id:
                cur.execute("SELECT id FROM slots WHERE semester_id = ? LIMIT 1", (active_semester_id,))
                first_s = cur.fetchone()
                slot_id = first_s["id"] if first_s else None

            if not slot_id:
                continue

            # Get slot details
            cur.execute("SELECT name, day_of_week, time_start, room FROM slots WHERE id = ?", (slot_id,))
            s_row = cur.fetchone()
            slot_folder = format_slot_folder(
                day_of_week=s_row["day_of_week"] if s_row else "Termin",
                time_start=s_row["time_start"] if s_row else "08:00",
                room=s_row["room"] if s_row else "",
                raw_name=s_row["name"] if s_row else it.group_name
            )

            # Get measurement details
            cur.execute("SELECT code, number, name FROM measurements WHERE id = ?", (it.measurement_id,))
            m_row = cur.fetchone()
            meas_code = m_row["code"] if m_row else "01"

            # Download file from Moodle
            try:
                resp = await client.get(it.file_url)
                if resp.status_code != 200:
                    continue
                file_bytes = resp.content
            except Exception:
                continue

            clean_fn = Path(it.filename).name
            saved_path = save_source_file(
                file_bytes=file_bytes,
                filename=clean_fn,
                semester_code=active_semester_code,
                slot_name=slot_folder,
                measurement_code=meas_code,
                student_name=it.student_name
            )

            now_iso = datetime.now().isoformat()
            share_tok = secrets.token_urlsafe(16)

            # Determine submission date from Moodle item or fallback to now_iso
            sub_date = getattr(it, "submission_iso", None) or getattr(it, "submission_date", None) or now_iso
            # Extract measured date from the downloaded PDF
            meas_date = None
            try:
                doc = pymupdf.open(stream=file_bytes, filetype="pdf")
                if len(doc) > 0:
                    parsed_meas, parsed_sub = extract_dates_from_pdf_text(doc[0].get_text())
                    meas_date = parsed_meas
                    if not getattr(it, "submission_iso", None) and parsed_sub:
                        sub_date = parsed_sub
                doc.close()
            except Exception:
                pass

            cur.execute("""
            SELECT id FROM protocols 
            WHERE semester_id = ? AND measurement_id = ? AND student_name = ?
            """, (active_semester_id, it.measurement_id, it.student_name))
            existing_p = cur.fetchone()

            if existing_p:
                proto_id = existing_p[0]
                cur.execute("""
                UPDATE protocols SET 
                    slot_id = ?, source_filename = ?, source_path = ?,
                    submitted_at = COALESCE(?, submitted_at),
                    measured_at = COALESCE(?, measured_at),
                    updated_at = ?
                WHERE id = ?
                """, (slot_id, clean_fn, str(saved_path), sub_date, meas_date, now_iso, proto_id))
            else:
                cur.execute("""
                INSERT INTO protocols (
                    semester_id, slot_id, measurement_id, student_name, status,
                    source_filename, source_path, evaluator_id, share_token,
                    submitted_at, measured_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'new', ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    active_semester_id, slot_id, it.measurement_id, it.student_name,
                    clean_fn, str(saved_path), user["id"], share_tok,
                    sub_date, meas_date, now_iso, now_iso
                ))
                proto_id = cur.lastrowid

            # Mark in cache as already downloaded
            moodle_pending_cache.mark_downloaded(cfg.get("course_id", "16880"), it.student_name, it.measurement_id)

            imported_items.append({
                "protocol_id": proto_id,
                "student_name": it.student_name,
                "filename": clean_fn,
                "task_name": m_row["name"] if m_row else ""
            })

    conn.commit()
    conn.close()

    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="moodle_submissions_imported",
        details=f"Přímo staženo a naimportováno {len(imported_items)} neohodnocených prací z Moodle."
    )

    return {
        "status": "ok",
        "imported_count": len(imported_items),
        "items": imported_items,
        "message": f"Úspěšně staženo a naimportováno {len(imported_items)} protokolů."
    }


@app.get("/api/moodle/gradable-protocols", response_model=List[MoodleGradableProtocolItem])
async def get_moodle_gradable_protocols_endpoint(
    cmid: Optional[str] = None,
    group: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    cfg = get_moodle_config()
    m_url = cfg["moodle_url"]
    c_id = cfg["course_id"]
    s_cookie = cfg["moodle_session"]

    user_maps = {"by_name": {}, "by_id": {}}
    course_struct = {"assignments": [], "groups": []}
    if s_cookie:
        try:
            user_maps = await fetch_course_user_groups_map(m_url, c_id, s_cookie)
        except Exception:
            user_maps = {"by_name": {}, "by_id": {}}
        try:
            course_struct = await fetch_course_structure(m_url, c_id, s_cookie)
        except Exception:
            course_struct = {"assignments": [], "groups": []}
    by_name = user_maps.get("by_name", {})

    # Build mapping task_number -> cmid and cmid -> task_number
    task_num_to_cmid = {}
    cmid_to_task_num = {}
    for a in course_struct.get("assignments", []):
        t_num = a.get("task_number")
        c_val = str(a.get("cmid"))
        if t_num is not None:
            if a.get("is_protocol") or t_num not in task_num_to_cmid:
                task_num_to_cmid[t_num] = c_val
            cmid_to_task_num[c_val] = t_num

    # Determine filter constraints
    assigned_meas_ids = None
    target_task_number = None

    if cmid == "my_tasks":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT assigned_tasks FROM users WHERE id = ?", (user["id"],))
        urow = cur.fetchone()
        conn.close()
        if urow and urow["assigned_tasks"]:
            try:
                assigned_meas_ids = set(json.loads(urow["assigned_tasks"]))
            except Exception:
                assigned_meas_ids = set()
        else:
            assigned_meas_ids = set()
    elif cmid and cmid != "all":
        target_task_number = cmid_to_task_num.get(str(cmid))

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT p.id as protocol_id, p.student_name, p.status, p.corrected_path, p.measurement_id,
           p.moodle_uploaded_at,
           m.name as task_name, m.number as task_number,
           s.name as slot_name,
           e.total_points, e.general_comment, e.raw_output_2
    FROM protocols p
    JOIN measurements m ON p.measurement_id = m.id
    LEFT JOIN slots s ON p.slot_id = s.id
    LEFT JOIN evaluations e ON p.id = e.protocol_id
    WHERE p.status IN ('graded', 'reviewed', 'evaluated', 'completed')
    ORDER BY p.student_name ASC
    """)
    rows = cur.fetchall()
    conn.close()

    items = []
    for r in rows:
        # Check task filtering
        if assigned_meas_ids is not None:
            if r["measurement_id"] not in assigned_meas_ids:
                continue
        elif target_task_number is not None:
            if r["task_number"] != target_task_number:
                continue

        s_name = r["student_name"]
        norm_key = s_name.strip().lower()
        m_info = by_name.get(norm_key)
        if not m_info:
            tokens_key = " ".join(sorted(norm_key.split()))
            m_info = by_name.get(tokens_key)

        moodle_uid = m_info["moodle_user_id"] if m_info else None
        student_grp = m_info["group"] if m_info else ""

        if group and group != "all" and student_grp != group:
            continue

        tot_pts = float(r["total_points"]) if r["total_points"] is not None else 0.0
        max_pts = 10.0

        calc_letter, _ = calculate_cvut_grade(tot_pts, max_pts)
        comment_text = r["general_comment"] or r["raw_output_2"] or f"Hodnocení: {tot_pts}/{max_pts} b."

        matched_cmid = task_num_to_cmid.get(r["task_number"])

        items.append(MoodleGradableProtocolItem(
            protocol_id=r["protocol_id"],
            student_name=s_name,
            task_name=r["task_name"],
            measurement_id=r["measurement_id"],
            task_number=r["task_number"],
            cmid=matched_cmid,
            slot_name=r["slot_name"] or student_grp or "",
            points=tot_pts,
            max_points=max_pts,
            grade_letter=calc_letter,
            comment=comment_text,
            moodle_user_id=moodle_uid,
            in_moodle=bool(moodle_uid),
            upload_pdf=True,
            upload_grade=True,
            upload_comment=True,
            moodle_uploaded_at=r["moodle_uploaded_at"]
        ))

    return items


@app.post("/api/moodle/download-submissions")
async def download_moodle_submissions_endpoint(req: MoodleDownloadRequest, user: dict = Depends(get_current_user)):
    try:
        zip_bytes = await download_moodle_assignment_zip(req.cmid, req.group_id)
        submissions = extract_submissions_from_zip(zip_bytes)
    except MoodleAuthError as ae:
        raise HTTPException(status_code=401, detail=str(ae))
    except Exception as ex:
        raise HTTPException(status_code=400, detail=str(ex))

    if not submissions:
        raise HTTPException(status_code=404, detail="V balíku z Moodle nebyly nalezeny žádné PDF soubory.")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT s.name, s.day_of_week, s.time_start, s.room, sem.code as semester_code FROM slots s JOIN semesters sem ON s.semester_id = sem.id WHERE s.id = ?", (req.slot_id,))
    srow = cur.fetchone()
    cur.execute("SELECT code, number, name, course_code FROM measurements WHERE id = ?", (req.measurement_id,))
    mrow = cur.fetchone()

    if not srow or not mrow:
        conn.close()
        raise HTTPException(status_code=400, detail="Neplatný termín nebo úloha.")

    slot_folder = format_slot_folder(day_of_week=srow["day_of_week"], time_start=srow["time_start"], room=srow["room"], raw_name=srow["name"])
    semester_code = srow["semester_code"]
    meas_code = mrow["code"]

    imported_students = []
    now = datetime.now().isoformat()

    for item in submissions:
        s_name = (item.get("student_name") or "").strip()
        if not s_name:
            s_name = item["clean_filename"].replace(".pdf", "").replace("_", " ").strip()

        saved_path = save_source_file(
            file_bytes=item["file_bytes"],
            filename=item["clean_filename"],
            semester_code=semester_code,
            slot_name=slot_folder,
            measurement_code=meas_code,
            student_name=s_name
        )

        share_tok = secrets.token_urlsafe(16)

        cur.execute("""
        SELECT id FROM protocols 
        WHERE semester_id = ? AND slot_id = ? AND measurement_id = ? AND student_name = ?
        """, (req.semester_id, req.slot_id, req.measurement_id, s_name))
        existing_p = cur.fetchone()

        if existing_p:
            proto_id = existing_p[0]
            cur.execute("""
            UPDATE protocols SET 
                source_filename = ?, source_path = ?, updated_at = ?
            WHERE id = ?
            """, (item["clean_filename"], str(saved_path), now, proto_id))
        else:
            cur.execute("""
            INSERT INTO protocols (
                semester_id, slot_id, measurement_id, student_name, status,
                source_filename, source_path, evaluator_id, share_token, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'new', ?, ?, ?, ?, ?, ?)
            """, (
                req.semester_id, req.slot_id, req.measurement_id, s_name,
                item["clean_filename"], str(saved_path), user["id"], share_tok, now, now
            ))
            proto_id = cur.lastrowid

        imported_students.append({
            "protocol_id": proto_id,
            "student_name": s_name,
            "filename": item["clean_filename"]
        })

    conn.commit()
    conn.close()

    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="moodle_submissions_imported",
        details=f"Staženo {len(imported_students)} protokolů z Moodle (úloha cmid={req.cmid}) do termínu {srow['day_of_week']} {srow['time_start']}."
    )

    return {
        "status": "ok",
        "imported_count": len(imported_students),
        "students": imported_students,
        "message": f"Úspěšně importováno {len(imported_students)} protokolů z Moodle."
    }


@app.post("/api/moodle/upload-feedback")
async def upload_moodle_feedback_endpoint(req: MoodleUploadRequest, user: dict = Depends(get_current_user)):
    cfg = get_moodle_config()
    m_url = cfg["moodle_url"]
    c_id = cfg["course_id"]
    s_cookie = cfg["moodle_session"]

    if not s_cookie:
        raise HTTPException(status_code=401, detail="Chybí cookie MoodleSession.")

    user_maps = {"by_name": {}, "by_id": {}}
    course_struct = {"assignments": []}
    try:
        user_maps = await fetch_course_user_groups_map(m_url, c_id, s_cookie)
    except Exception:
        user_maps = {"by_name": {}, "by_id": {}}
    try:
        course_struct = await fetch_course_structure(m_url, c_id, s_cookie)
    except Exception:
        course_struct = {"assignments": []}
    by_name = user_maps.get("by_name", {})

    task_num_to_cmid = {}
    for a in course_struct.get("assignments", []):
        t_num = a.get("task_number")
        c_val = str(a.get("cmid"))
        if t_num is not None:
            if a.get("is_protocol") or t_num not in task_num_to_cmid:
                task_num_to_cmid[t_num] = c_val

    conn = get_db()
    cur = conn.cursor()

    feedback_items = []
    grade_submission_results = []
    now_iso = datetime.now().isoformat()

    for item in req.students:
        cur.execute("""
        SELECT p.id, p.student_name, p.corrected_filename, p.corrected_path, p.source_filename,
               m.number as task_number,
               e.total_points, e.general_comment, e.raw_output_2
        FROM protocols p
        JOIN measurements m ON p.measurement_id = m.id
        LEFT JOIN evaluations e ON p.id = e.protocol_id
        WHERE p.id = ?
        """, (item.protocol_id,))
        row = cur.fetchone()
        if not row:
            continue

        s_name = row["student_name"]
        norm_key = s_name.strip().lower()
        m_info = by_name.get(norm_key)
        if not m_info:
            tokens_key = " ".join(sorted(norm_key.split()))
            m_info = by_name.get(tokens_key)

        moodle_uid = m_info["moodle_user_id"] if m_info else None
        if not moodle_uid:
            parsed = parse_moodle_submission_filename(row["source_filename"] or "")
            if parsed.get("moodle_user_id"):
                moodle_uid = int(parsed["moodle_user_id"])

        c_path = row["corrected_path"]
        pdf_bytes = None
        if (req.upload_pdf or item.upload_pdf) and c_path and Path(c_path).exists():
            pdf_bytes = Path(c_path).read_bytes()

        tot_pts = float(row["total_points"]) if row["total_points"] is not None else 0.0
        max_pts = 10.0
        auto_letter, _ = calculate_cvut_grade(tot_pts, max_pts)
        grade_letter = item.grade_letter or auto_letter

        comment_text = item.comment or row["general_comment"] or row["raw_output_2"] or f"Hodnocení: {tot_pts}/{max_pts} b."

        # Determine target cmid for this student
        student_cmid = item.cmid
        if not student_cmid or str(student_cmid) in ("all", "my_tasks"):
            student_cmid = task_num_to_cmid.get(row["task_number"])
        if not student_cmid or str(student_cmid) in ("all", "my_tasks"):
            student_cmid = req.cmid

        # Submit grade, comment and feedback PDF via AJAX if requested and student found
        grade_success = False
        error_msg = None
        should_submit = (req.upload_grade or req.upload_comment or (req.upload_pdf and pdf_bytes))
        if should_submit and moodle_uid and student_cmid and str(student_cmid) not in ("all", "my_tasks"):
            try:
                sub_res = await submit_moodle_grade(
                    cmid=str(student_cmid),
                    userid=moodle_uid,
                    grade_letter=grade_letter if req.upload_grade else "",
                    comment_text=comment_text if req.upload_comment else "",
                    pdf_bytes=pdf_bytes if (req.upload_pdf or item.upload_pdf) else None,
                    pdf_filename=row["corrected_filename"] or f"{s_name}_opraveno.pdf",
                    lock_submission=True,
                    send_notifications=False
                )
                grade_success = sub_res.get("success", False)
            except Exception as e:
                error_msg = str(e)
                print(f"Warning: could not submit grade for {s_name} (uid={moodle_uid}, cmid={student_cmid}):", e)

        # Update moodle_uploaded_at if grade/comment/pdf was submitted
        if grade_success or (req.upload_pdf and pdf_bytes):
            cur.execute("UPDATE protocols SET moodle_uploaded_at = ? WHERE id = ?", (now_iso, row["id"]))

        feedback_items.append({
            "protocol_id": row["id"],
            "student_name": s_name,
            "moodle_user_id": str(moodle_uid) if moodle_uid else "",
            "cmid": str(student_cmid) if student_cmid else "",
            "filename": row["corrected_filename"] or f"{s_name}_opraveno.pdf",
            "pdf_bytes": pdf_bytes,
            "grade_letter": grade_letter,
            "grade_submitted": grade_success,
            "error": error_msg
        })

    conn.commit()
    conn.close()

    if not feedback_items:
        raise HTTPException(status_code=400, detail="Nebyly vybrány žádné platné protokoly k nahrání.")

    # Build feedback ZIP and save archive
    zip_path = None
    if req.upload_pdf and any(it.get("pdf_bytes") for it in feedback_items):
        feedback_zip = build_moodle_feedback_zip(feedback_items)
        export_dir = PROTOCOLS_DIR / "_moodle_exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_cmid = re.sub(r'[^a-zA-Z0-9_-]', '_', str(req.cmid))
        zip_path = export_dir / f"moodle_feedback_{safe_cmid}_{ts}.zip"
        zip_path.write_bytes(feedback_zip)

    log_event(
        level="INFO",
        category="moodle",
        user_id=user["id"],
        user_name=user["username"],
        action="moodle_feedback_uploaded",
        details=f"Odesláno hodnocení do Moodle (cmid={req.cmid}, {len(feedback_items)} studentů, známky odeslány: {req.upload_grade}, PDF: {req.upload_pdf})."
    )

    client_students = [
        {
            "protocol_id": it["protocol_id"],
            "student_name": it["student_name"],
            "moodle_user_id": it["moodle_user_id"],
            "cmid": it["cmid"],
            "filename": it["filename"],
            "grade_letter": it["grade_letter"],
            "grade_submitted": it["grade_submitted"],
            "error": it.get("error")
        }
        for it in feedback_items
    ]

    return {
        "status": "ok",
        "uploaded_count": len(feedback_items),
        "archive_path": str(zip_path.name) if zip_path else "",
        "students": client_students,
        "message": f"Úspěšně zpracováno {len(feedback_items)} hodnocení pro Moodle."
    }

# ==========================================
# FRONTEND SPA ENTRY POINT & VERSION
# ==========================================

@app.get("/api/version")
def get_version():
    return {"version": VERSION}

@app.get("/{full_path:path}", response_class=HTMLResponse)
def serve_spa(request: Request, full_path: str):
    template_path = BASE_DIR / "app" / "templates" / "index.html"
    if template_path.exists():
        with open(template_path, "r", encoding="utf-8") as f:
            content = f.read()
            rendered = content.replace("{{ version }}", VERSION).replace("{{version}}", VERSION)
            return HTMLResponse(
                content=rendered,
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Pragma": "no-cache",
                    "Expires": "0"
                }
            )
    return HTMLResponse("<h1>Aplikace se načítá...</h1>", status_code=503)
