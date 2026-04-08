from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Body, Request, BackgroundTasks, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
import os
import sqlite3
import shutil
import json
import base64
import io
import pandas as pd
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
from fpdf import FPDF
from docxtpl import DocxTemplate
import fitz # PyMuPDF
import qrcode
import tempfile
from docx2pdf import convert
from processor import PDFProcessor
from services.dropbox import DropboxGateway
from services.whatsapp import WhatsAppGateway
from database import SessionLocal, engine, Base
import models, schemas
from schemas import Employee, EmployeeCreate, EmployeeUpdate

app = FastAPI(title="Sage 100 PDF Splitter API")

# Ensure all database tables exist
models.Base.metadata.create_all(bind=engine)

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
OUTPUT_DIR = "output"
CONFIG_PATH = "config/coordinates.json"

# Ensure directories exist
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

processor = PDFProcessor(CONFIG_PATH)
dropbox_gateway = DropboxGateway()

# Global state for processing progress
processing_jobs = {}

def run_splitting_task(job_id: str, file_path: str):
    def progress_callback(current, total, message):
        processing_jobs[job_id]["current"] = current
        processing_jobs[job_id]["total"] = total
        processing_jobs[job_id]["message"] = message
        processing_jobs[job_id]["percentage"] = int((current / total) * 100)

    try:
        processing_jobs[job_id]["status"] = "running"
        results = processor.process_pdf(file_path, OUTPUT_DIR, callback=progress_callback)
        processing_jobs[job_id]["status"] = "completed"
        processing_jobs[job_id]["results"] = results
    except Exception as e:
        processing_jobs[job_id]["status"] = "error"
        processing_jobs[job_id]["error"] = str(e)
        import traceback
        traceback.print_exc()

# --- PDF Processing & Calibration Endpoints ---

@app.get("/config")
def get_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

@app.post("/config/save")
def save_config(coords: dict = Body(...)):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(coords, f, indent=4)
    # Reload processor config
    processor.load_config()
    return {"message": "Configuration enregistrée avec succès"}

@app.post("/render-specimen")
async def render_specimen(file: UploadFile = File(...)):
    try:
        content = await file.read()
        doc = fitz.open(stream=content, filetype="pdf")
        if len(doc) == 0:
            raise HTTPException(status_code=400, detail="PDF vide")
        
        page = doc[0]
        # Standard resolution (1x zoom) for calibration
        pix = page.get_pixmap(matrix=fitz.Matrix(1, 1))
        img_bytes = pix.tobytes("png")
        base64_img = base64.b64encode(img_bytes).decode('utf-8')
        doc.close()
        
        return {"image": f"data:image/png;base64,{base64_img}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de rendu: {str(e)}")

@app.post("/extract-test")
async def extract_test(file: UploadFile = File(...), coords: str = Form(...)):
    try:
        coords_dict = json.loads(coords)
        content = await file.read()
        doc = fitz.open(stream=content, filetype="pdf")
        if len(doc) == 0:
            raise HTTPException(status_code=400, detail="PDF vide")
        
        page = doc[0]
        results = {}
        
        # Mapping frontend keys to extraction
        keys_to_extract = ['matricule', 'nom', 'date', 'etablissement']
        
        for key in keys_to_extract:
            zone = coords_dict.get(key)
            if zone and all(k in zone for k in ['x1', 'y1', 'x2', 'y2']):
                results[key] = processor.extract_text_from_zone(page, zone)
            else:
                results[key] = "Non défini"
        
        # Simulate Filename
        mat = "".join(c for c in results.get('matricule', '') if c.isalnum()) or "INCONNU"
        nom = "".join(c for c in results.get('nom', '') if c.isalnum() or c == ' ').strip().replace(' ', '_') or "INCONNU"
        etab = "".join(c for c in results.get('etablissement', '') if c.isalnum() or c == ' ').strip().replace(' ', '_') or "E"
        
        # Date logic simulation
        date_str = results.get('date', 'Inconnu')
        date_parts = date_str.replace('/', ' ').split()
        mois, annee = "Inconnu", "Inconnu"
        if len(date_parts) >= 3:
            mois, annee = date_parts[1], date_parts[2]
        elif len(date_parts) == 2:
            mois, annee = date_parts[0], date_parts[1]
        
        simulated_filename = f"{etab}_{mat}_{nom}_{mois}_{annee}.pdf"
        
        doc.close()
        return {
            "fields": results,
            "filename": simulated_filename
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur d'extraction: {str(e)}")

@app.post("/process")
async def process_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    # Save the file temporarily
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    processing_jobs[job_id] = {
        "status": "pending",
        "current": 0,
        "total": 0,
        "percentage": 0,
        "message": "En attente...",
        "filename": file.filename
    }

    background_tasks.add_task(run_splitting_task, job_id, file_path)
    return {"job_id": job_id}

@app.get("/process/status/{job_id}")
async def get_process_status(job_id: str):
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    return processing_jobs[job_id]

async def upload_job_to_dropbox_task(job_id: str):
    if job_id not in processing_jobs or "results" not in processing_jobs[job_id]:
        return
    
    results = processing_jobs[job_id]["results"]
    total = len(results)
    
    processing_jobs[job_id]["status"] = "running" # Set back to running for progress tracking
    
    for i, file_info in enumerate(results):
        local_path = file_info["path"]
        # Use filename as fallback key for Document update
        filename = file_info["filename"]
        
        # Determine dropbox path if not in file_info
        # Note: In processor.py, it should be in the results now
        dropbox_path = file_info.get("dropbox_path")
        if not dropbox_path:
            mois = file_info.get("mois", "Inconnu")
            etab = file_info.get("etablissement", "Inconnu").strip().replace(' ', '_')
            dropbox_path = f"/RJC/{mois}/{etab}/Bulletin Paie/{filename}"

        processing_jobs[job_id]["message"] = f"Cloud : {filename} ({i+1}/{total})"
        processing_jobs[job_id]["current"] = i + 1
        processing_jobs[job_id]["percentage"] = int(((i + 1) / total) * 100)
        
        # Upload
        upload_result = dropbox_gateway.upload_file(local_path, dropbox_path)
        
        if upload_result["status"] == "success":
            share_result = dropbox_gateway.get_share_link(dropbox_path)
            if share_result["status"] == "success":
                # Direct SQL for speed in this context
                try:
                    conn = sqlite3.connect("splitter.db")
                    cursor = conn.cursor()
                    cursor.execute("UPDATE Document SET dropbox_path = ? WHERE nom_fichier = ?", (share_result["url"], filename))
                    conn.commit()
                    conn.close()
                except Exception: pass

    processing_jobs[job_id]["status"] = "completed"
    processing_jobs[job_id]["message"] = "Traitement et Synchronisation Dropbox terminés."

@app.post("/process/upload/{job_id}")
async def trigger_dropbox_upload(job_id: str, background_tasks: BackgroundTasks):
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    background_tasks.add_task(upload_job_to_dropbox_task, job_id)
    return {"message": "Synchronisation Cloud lancée"}

class StorageRequest(BaseModel):
    local_path: str
    dropbox_path: str

@app.post("/storage/upload")
def upload_to_storage(data: StorageRequest, db: Session = Depends(get_db)):
    res = dropbox_gateway.upload_file(data.local_path, data.dropbox_path)
    if res["status"] == "error":
        raise HTTPException(status_code=500, detail=res["message"])
    
    # Generate and save the share link
    link_res = dropbox_gateway.get_share_link(data.dropbox_path)
    if link_res["status"] == "success":
        share_url = link_res["url"]
        res["share_link"] = share_url
        
        # Update Document record in DB
        # Use both paths for more precision
        doc = db.query(models.Document).filter(
            (models.Document.chemin_fichier == data.local_path) | 
            (models.Document.dropbox_path == data.dropbox_path)
        ).first()
        
        if doc:
            doc.dropbox_path = data.dropbox_path
            doc.dropbox_link = share_url
            db.commit()
            
    return res

class WhatsAppRequest(BaseModel):
    phone: str
    pdf_path: str
    caption: Optional[str] = "Votre bulletin de paie"
    document_id: Optional[int] = None

@app.post("/api/whatsapp/send")
def send_whatsapp_message(data: WhatsAppRequest, db: Session = Depends(get_db)):
    # 1. Initialize Gateway
    whatsapp_gateway = WhatsAppGateway()
    
    # 2. Get Dropbox Link
    doc = db.query(models.Document).filter(models.Document.id == data.document_id).first()
    pdf_url = None
    
    if doc:
        if doc.dropbox_link:
            pdf_url = doc.dropbox_link
        elif doc.dropbox_path:
            print(f"Fetching Dropbox link for {doc.dropbox_path}...", flush=True)
            link_res = dropbox_gateway.get_share_link(doc.dropbox_path)
            if link_res["status"] == "success":
                pdf_url = link_res["url"]
                # Cache it
                doc.dropbox_link = pdf_url
                db.commit()
    
    # Fallback if no dropbox path or link failed
    if not pdf_url:
        # If we have a local path but no dropbox, we can't send it via WAHA url method
        # unless WAHA can reach the local path. 
        # For now, we assume Dropbox is the source for WAHA.
        if doc and doc.dropbox_path:
             raise HTTPException(status_code=500, detail="Impossible de générer le lien de partage Dropbox.")
        else:
             raise HTTPException(status_code=400, detail="Le document n'est pas disponible sur Dropbox.")
    
    # 3. Send Message via WAHA (Text mode with link)
    full_message = f"Bien vouloir trouver votre bulletin de paie a ce lien: {pdf_url}"
    print(f"Sending individual WhatsApp text to {data.phone} via WAHA...", flush=True)
    res = whatsapp_gateway.send_text(data.phone, full_message)
    
    # 4. Log Message to DB
    status = "sent" if res else "failed"
    new_msg = models.Message(
        telephone_destination=data.phone,
        document_id=data.document_id,
        statut=status,
        date_envoi=datetime.now()
    )
    db.add(new_msg)
    db.commit()
    
    if not res:
        raise HTTPException(status_code=500, detail="L'envoi WhatsApp via WAHA a échoué.")
    
    return {"status": "success", "response": res}

class BulkSendRequest(BaseModel):
    departement: str
    mois: str
    annee: str

@app.get("/api/whatsapp/bulk-status")
def get_bulk_whatsapp_status(mois: str, annee: str, db: Session = Depends(get_db)):
    from sqlalchemy import func
    
    # Map month name back to numeric if needed
    month_map = {
        "Janvier": "01", "Février": "02", "Mars": "03", "Avril": "04",
        "Mai": "05", "Juin": "06", "Juillet": "07", "Août": "08",
        "Septembre": "09", "Octobre": "10", "Novembre": "11", "Décembre": "12"
    }
    mois_numeric = month_map.get(mois, mois)
    
    # Get all unique departments
    depts = db.query(models.Employe.departement).filter(models.Employe.departement != None).distinct().all()
    depts = [d[0] for d in depts]
    
    # Fetch all relevant documents to check for file existence
    all_docs = db.query(models.Document).filter(
        (models.Document.mois == mois) | (models.Document.mois == mois_numeric),
        models.Document.annee == annee
    ).all()
    
    # Filter only those that exist on disk
    valid_doc_ids = [doc.id for doc in all_docs if os.path.exists(doc.chemin_fichier)]
    
    if not valid_doc_ids:
        return sorted([{"departement": d, "total": 0, "sent": 0, "pending": 0} for d in depts], key=lambda x: x['departement'])

    # Recount grouped by department for valid docs
    docs_counts = db.query(
        models.Employe.departement,
        func.count(models.Document.id).label('total')
    ).join(models.Document).filter(
        models.Document.id.in_(valid_doc_ids)
    ).group_by(models.Employe.departement).all()
    
    # Sent counts for valid docs
    sent_counts = db.query(
        models.Employe.departement,
        func.count(models.Document.id).label('sent')
    ).join(models.Document).join(models.Message).filter(
        models.Document.id.in_(valid_doc_ids),
        models.Message.statut == 'sent'
    ).group_by(models.Employe.departement).all()
    
    total_map = {d.departement: d.total for d in docs_counts}
    sent_map = {s.departement: s.sent for s in sent_counts}
    
    result = []
    for dept in depts:
        total = total_map.get(dept, 0)
        sent = sent_map.get(dept, 0)
        result.append({
            "departement": dept,
            "total": total,
            "sent": sent,
            "pending": total - sent
        })
    
    return sorted(result, key=lambda x: x['total'], reverse=True)

@app.post("/api/whatsapp/bulk-send")
async def bulk_send_whatsapp(data: BulkSendRequest, db: Session = Depends(get_db)):
    month_map = {
        "Janvier": "01", "Février": "02", "Mars": "03", "Avril": "04",
        "Mai": "05", "Juin": "06", "Juillet": "07", "Août": "08",
        "Septembre": "09", "Octobre": "10", "Novembre": "11", "Décembre": "12"
    }
    mois_numeric = month_map.get(data.mois, data.mois)

    # Filter out documents that already have a 'sent' message
    sent_doc_ids = db.query(models.Message.document_id).filter(models.Message.statut == 'sent').all()
    sent_doc_ids = [r[0] for r in sent_doc_ids]

    docs = db.query(models.Document).join(models.Employe).filter(
        models.Employe.departement == data.departement,
        (models.Document.mois == data.mois) | (models.Document.mois == mois_numeric),
        models.Document.annee == data.annee,
        ~models.Document.id.in_(sent_doc_ids) if sent_doc_ids else True
    ).all()
    
    whatsapp_gateway = WhatsAppGateway()
    success_count = 0
    fail_count = 0
    
    for doc in docs:
        emp = doc.employee
        if not emp or not emp.tel_whatsapp or not doc.dropbox_path:
            continue
            
        # Get shareable link for each doc (WAHA needs a URL for the document)
        pdf_url = None
        if doc.dropbox_link:
            pdf_url = doc.dropbox_link
        else:
            link_res = dropbox_gateway.get_share_link(doc.dropbox_path)
            if link_res["status"] == "success":
                pdf_url = link_res["url"]
                doc.dropbox_link = pdf_url
            else:
                fail_count += 1
                continue
            
        caption = f"Bonjour {emp.nom}, voici votre bulletin de paie pour la période {doc.periode}."
        full_message = f"Bien vouloir trouver votre bulletin de paie a ce lien: {pdf_url}"
        
        # Call WAHA via Gateway (Text mode with link)
        res = whatsapp_gateway.send_text(emp.tel_whatsapp, full_message)
        
        status = "sent" if res else "failed"
        if res: 
            success_count += 1
        else: 
            fail_count += 1
            
        new_msg = models.Message(
            telephone_destination=emp.tel_whatsapp,
            document_id=doc.id,
            statut=status,
            date_envoi=datetime.now()
        )
        db.add(new_msg)
        # Commit periodically to show progress in UI if refreshed
        if (success_count + fail_count) % 5 == 0:
            db.commit()
        
    db.commit()
    return {"success": success_count, "failed": fail_count}

@app.get("/api/whatsapp/individual-docs")
def get_individual_whatsapp_docs(mois: Optional[str] = None, annee: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.Document).join(models.Employe)
    
    if mois:
        month_map = {
            "Janvier": "01", "Février": "02", "Mars": "03", "Avril": "04",
            "Mai": "05", "Juin": "06", "Juillet": "07", "Août": "08",
            "Septembre": "09", "Octobre": "10", "Novembre": "11", "Décembre": "12"
        }
        mois_numeric = month_map.get(mois, mois)
        query = query.filter((models.Document.mois == mois) | (models.Document.mois == mois_numeric))
    if annee:
        query = query.filter(models.Document.annee == annee)
        
    docs = query.all()
    result = []
    for doc in docs:
        # Check if file exists on disk
        if not os.path.exists(doc.chemin_fichier):
            continue

        emp = doc.employee
        # Status of last message
        last_msg = db.query(models.Message).filter(models.Message.document_id == doc.id).order_by(models.Message.date_envoi.desc()).first()
        result.append({
            "id": doc.id,
            "matricule": emp.matricule,
            "nom": f"{emp.nom} {emp.prenom or ''}",
            "phone": emp.tel_whatsapp,
            "etablissement": emp.etablissement,
            "departement": emp.departement,
            "periode": doc.periode,
            "mois": doc.mois,
            "annee": doc.annee,
            "status": last_msg.statut if last_msg else "Non envoyé",
            "path": doc.chemin_fichier
        })
    return result

# --- Auth Endpoints ---

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/api/login")
def login(data: LoginRequest, db: Session = Depends(lambda: SessionLocal())):
    user = db.query(models.Utilisateur).filter(models.Utilisateur.nom_utilisateur == data.username).first()
    if not user or user.mot_de_passe != data.password:
        raise HTTPException(status_code=401, detail="Nom d'utilisateur ou mot de passe incorrect")
    
    # Return user info (excluding password)
    return {
        "id": user.id,
        "username": user.nom_utilisateur,
        "role": user.role.nom if user.role else "Visiteur"
    }


@app.get("/api/employees", response_model=List[Employee])
def get_all_employees(db: Session = Depends(get_db)):
    employees = db.query(models.Employe).all()
    return employees

@app.post("/api/employees", response_model=Employee, status_code=201)
def create_employee(employee: EmployeeCreate, db: Session = Depends(get_db)):
    db_employee = db.query(models.Employe).filter(models.Employe.matricule == employee.matricule).first()
    if db_employee:
        raise HTTPException(status_code=400, detail="Employee with this matricule already exists")
    
    employee_data = employee.dict()
    new_employee = models.Employe(**employee_data)
    
    db.add(new_employee)
    db.commit()
    db.refresh(new_employee)
    return new_employee

@app.post("/api/employees/batch-import")
async def batch_import_employees(file: UploadFile = File(...), db: Session = Depends(get_db)):
    # Support CSV and Excel
    filename = file.filename.lower()
    is_csv = filename.endswith('.csv')
    is_excel = filename.endswith(('.xlsx', '.xls'))
    
    if not (is_csv or is_excel):
        print(f"DEBUG: Rejected file {file.filename} - invalid extension")
        raise HTTPException(status_code=400, detail=f"Format de fichier invalide ({file.filename}). Utilisez CSV ou Excel.")

    try:
        content = await file.read()
        if is_excel:
            df = pd.read_excel(io.BytesIO(content))
        else:
            # Try common CSV encodings
            try:
                df = pd.read_csv(io.BytesIO(content), sep=';', encoding='cp1252')
            except:
                df = pd.read_csv(io.BytesIO(content), sep=';', encoding='utf-8')
        
        # Standardize columns: lowercase and mapping
        df.columns = [str(c).strip().lower() for c in df.columns]
        
        # Column mapping helper
        def find_col(possible_names):
            for name in possible_names:
                if name.lower() in df.columns:
                    return name.lower()
            return None

        imported_count = 0
        updated_count = 0
        skipped_count = 0
        errors = []

        for index, row in df.iterrows():
            matricule_col = find_col(['matricule', 'matricule_agent', 'id'])
            if not matricule_col or pd.isna(row.get(matricule_col)):
                skipped_count += 1
                continue

            matricule = str(row.get(matricule_col)).strip()

            try:
                def get_val(possible_names, default=None):
                    col = find_col(possible_names)
                    if col and pd.notna(row.get(col)):
                        return row.get(col)
                    return default

                def parse_date_val(possible_names):
                    val = get_val(possible_names)
                    if not val: return None
                    try:
                        return pd.to_datetime(val).date()
                    except:
                        return None

                employee_data_dict = {
                    "matricule": matricule, 
                    "civilite": get_val(['civilite', 'civilité'], 'M.'),
                    "nom": str(get_val(['nom'], 'INCONNU')).upper(),
                    "prenom": get_val(['prenom', 'prénom'], ''),
                    "tel_whatsapp": str(get_val(['téléphone', 'telephone', 'tel_whatsapp', 'tel'])) if get_val(['téléphone', 'telephone', 'tel_whatsapp', 'tel']) else None,
                    "departement": get_val(['departement', 'département']),
                    "date_embauche": parse_date_val(['date d\'embauche société', 'date_embauche', 'date d\'entrée']),
                    "date_naissance": parse_date_val(['date de naissance', 'date_naissance']),
                    "statut_marital": get_val(['situation familiale', 'statut_marital'], 'Célibataire'),
                    "libelle_banque": get_val(['nom banque 1', 'libelle_banque', 'banque']),
                    "code_banque": get_val(['code banque 1', 'code_banque']),
                    "code_guichet": get_val(['code guichet 1', 'code_guichet']),
                    "cle_rib": get_val(['clé rib 1', 'cle_rib']),
                    "compte_bancaire": get_val(['numéro de compte 1', 'compte_bancaire', 'compte']),
                    "poste": get_val(['poste']),
                    "fonction": get_val(['fonction']),
                    "echelon": get_val(['echellon', 'echelon']),
                    "categorie": str(get_val(['categorie', 'catégorie'])),
                    "categorie_salarie": str(get_val(['catégorie du salarié', 'categorie_salarie'])),
                }
                
                db_employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()

                if db_employee:
                    for key, value in employee_data_dict.items():
                        if value is not None:
                            setattr(db_employee, key, value)
                    updated_count += 1
                else:
                    new_employee = models.Employe(**employee_data_dict)
                    db.add(new_employee)
                    imported_count += 1
                
                if (imported_count + updated_count) % 50 == 0:
                    db.commit()

            except Exception as e:
                errors.append(f"Ligne {index + 2} (Matricule {matricule}): {str(e)}")
                skipped_count += 1
                
        db.commit()

        return {
            "message": "Importation terminée",
            "imported_count": imported_count,
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "errors": errors[:10]
        }

    except Exception as e:
        print(f"ERREUR d'importation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'importation: {str(e)}")

        return {
            "message": "Batch import completed",
            "imported_count": imported_count,
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "errors": errors
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An error occurred during import: {str(e)}")

@app.get("/api/employees/{matricule}", response_model=Employee)
def get_employee(matricule: str, db: Session = Depends(get_db)):
    employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    return employee

@app.put("/api/employees/{matricule}", response_model=Employee)
def update_employee(matricule: str, employee_update: EmployeeUpdate, db: Session = Depends(get_db)):
    employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    update_data = employee_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(employee, key, value)
    
    db.commit()
    db.refresh(employee)
    return employee

@app.delete("/api/employees/{matricule}", status_code=204)
def delete_employee(matricule: str, db: Session = Depends(get_db)):
    employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    db.delete(employee)
    db.commit()
    return


# --- DB Configuration and SQL Import ---

SETTINGS_FILE = "config/settings.json"

def get_current_config(db: Session):
    # Try to load from file first
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return schemas.DBConfigBase(**json.load(f))
        except Exception:
            pass
            
    config = db.query(models.DBConfig).first()
    if not config:
        return schemas.DBConfigBase()
    return schemas.DBConfigBase(
        server=config.server,
        database=config.database,
        table_name=config.table_name
    )

@app.get("/api/settings/db-connection", response_model=schemas.DBConfigBase)
def get_db_config(db: Session = Depends(get_db)):
    return get_current_config(db)

@app.post("/api/settings/test-connection")
def test_db_connection(config_data: schemas.DBConfigBase):
    try:
        import pyodbc
    except ImportError:
        raise HTTPException(status_code=500, detail="The 'pyodbc' library is not installed.")

    # Using Trusted_Connection=yes for Windows Authentication as requested in UI
    conn_str = f"DRIVER={{SQL Server}};SERVER={config_data.server};DATABASE={config_data.database};Trusted_Connection=yes;Connection Timeout=5;"
    
    try:
        # We don't need a full connection, just try to open it
        conn = pyodbc.connect(conn_str)
        conn.close()
        return {"success": True, "message": "Connexion établie avec succès !"}
    except Exception as e:
        return {"success": False, "message": f"Échec de la connexion : {str(e)}"}

@app.post("/api/settings/db-connection")
def save_db_config(config_data: schemas.DBConfigBase, db: Session = Depends(get_db)):
    # 1. Save to Database
    config = db.query(models.DBConfig).first()
    if not config:
        config = models.DBConfig(**config_data.dict())
        db.add(config)
    else:
        for key, value in config_data.dict().items():
            setattr(config, key, value)
    db.commit()

    # 2. Save to settings file as requested
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w") as f:
            json.dump(config_data.dict(), f, indent=4)
    except Exception as e:
        print(f"Error saving to settings file: {e}")
    
    return {"message": "Configuration saved"}

@app.post("/api/employees/import-sql")
def import_employees_from_sql(db: Session = Depends(get_db)):
    config = get_current_config(db)
    if not config or not config.server or not config.database:
        raise HTTPException(status_code=400, detail="SQL Server configuration is incomplete")
    
    try:
        import pyodbc
    except ImportError:
        raise HTTPException(status_code=500, detail="The 'pyodbc' library is not installed on the server.")

    conn_str = f"DRIVER={{SQL Server}};SERVER={config.server};DATABASE={config.database};Trusted_Connection=yes;"
    
    try:
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()
        
        # Query to fetch employee data
        # Mapping all fields for the new schema
        query = f"SELECT matricule, civilite, nom, prenom, tel_whatsapp, departement, date_embauche, DateNaissance, statut_marital, categorie, echelon, etablissement, poste, departement_origine, libelle_banque, code_banque, code_guichet, cle_rib, compte_bancaire, fonction, categorie_salarie FROM {config.table_name}"
        cursor.execute(query)
        
        columns = [column[0] for column in cursor.description]
        updated_count = 0
        
        for row in cursor.fetchall():
            row_dict = dict(zip(columns, row))
            matricule = str(row_dict.get('matricule'))
            if not matricule: continue
            
            db_employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()
            
            # Map SQL types to Python/SQLAlchemy types
            emp_data = {
                "civilite": str(row_dict.get('civilite', 'M.')),
                "nom": str(row_dict.get('nom', 'Unknown')),
                "prenom": str(row_dict.get('prenom', '')) if row_dict.get('prenom') else None,
                "tel_whatsapp": str(row_dict.get('tel_whatsapp', '')) if row_dict.get('tel_whatsapp') else None,
                "departement": str(row_dict.get('departement', '')) if row_dict.get('departement') else None,
                "date_embauche": row_dict.get('date_embauche'),
                "date_naissance": row_dict.get('DateNaissance'),
                "statut_marital": str(row_dict.get('statut_marital', 'Célibataire')),
                "categorie": str(row_dict.get('categorie')) if row_dict.get('categorie') else None,
                "echelon": str(row_dict.get('echelon', '')) if row_dict.get('echelon') else None,
                "etablissement": str(row_dict.get('etablissement', '')) if row_dict.get('etablissement') else None,
                "poste": str(row_dict.get('poste', '')) if row_dict.get('poste') else None,
                "departement_origine": str(row_dict.get('departement_origine', '')) if row_dict.get('departement_origine') else None,
                "libelle_banque": str(row_dict.get('libelle_banque', '')) if row_dict.get('libelle_banque') else None,
                "code_banque": str(row_dict.get('code_banque', '')) if row_dict.get('code_banque') else None,
                "code_guichet": str(row_dict.get('code_guichet', '')) if row_dict.get('code_guichet') else None,
                "cle_rib": str(row_dict.get('cle_rib', '')) if row_dict.get('cle_rib') else None,
                "compte_bancaire": str(row_dict.get('compte_bancaire', '')) if row_dict.get('compte_bancaire') else None,
                "fonction": str(row_dict.get('fonction', '')) if row_dict.get('fonction') else None,
                "categorie_salarie": str(row_dict.get('categorie_salarie', '')) if row_dict.get('categorie_salarie') else None,
            }

            if db_employee:
                for key, value in emp_data.items():
                    setattr(db_employee, key, value)
            else:
                new_emp = models.Employe(matricule=matricule, **emp_data)
                db.add(new_emp)
            
            updated_count += 1
            if updated_count % 50 == 0:
                db.flush()
        
        db.commit()
        conn.close()
        return {"updated_count": updated_count}
                
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"SQL Import Error: {str(e)}")
        
# --- AVI Generation Module ---

def generate_qr_code(data: str):
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf.getvalue()

def overlay_qr_on_pdf(pdf_bytes, qr_bytes):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    # Add to first page, top right
    page = doc[0]
    # Rect(x0, y0, x1, y1) - Adjust coordinates as needed
    # Top right: x from 170 to 200, y from 10 to 40
    img_rect = fitz.Rect(170, 10, 200, 40)
    page.insert_image(img_rect, stream=qr_bytes)
    output_bytes = doc.tobytes()
    doc.close()
    return output_bytes

class AVIPDF(FPDF):
    def header(self):
        # Left side header (Rectorat)
        self.set_font('helvetica', '', 8)
        self.set_xy(10, 10)
        self.multi_cell(60, 4, "UNIVERSITE DE DOUALA\n**********\nRECTORAT\n*****\nSECRETARIAT GENERAL\n**********\nDIRECTION DES AFFAIRES\nADMINISTRATIVES ET FINANCIERES\n**********\nDIVISION DU BUDGET ET\nDES AFFAIRES FINANCIERES\n**********\nSERVICE DE LA SOLDE\n*******", align='C')
        
        # Right side header (Cameroon)
        self.set_xy(130, 10)
        self.multi_cell(70, 4, "REPUBLIQUE DU CAMEROUN\n*************\nPaix - Travail - Patrie\n***********", align='C')
        
        # Logo placeholder (Center)
        # If we had a logo file, we would use: self.image('path/to/logo.png', 85, 10, 30)
        
        # Space after header
        self.set_y(80)

@app.get("/api/avi/templates")
async def get_avi_templates():
    templates_dir = "config/templates"
    templates = []
    if os.path.exists(templates_dir):
        for filename in os.listdir(templates_dir):
            if filename.endswith(".json"):
                with open(os.path.join(templates_dir, filename), "r", encoding='utf-8') as f:
                    templates.append(json.load(f))
    return templates

@app.get("/api/avi/sample-template")
async def download_sample_template():
    # Generate a very basic docx with instructions/placeholders
    doc = DocxTemplate(io.BytesIO()) # dummy base
    # Actually, it's better to just create a new one using python-docx
    from docx import Document as WordDocument
    doc = WordDocument()
    doc.add_heading('Modèle AVI - Placeholders Disponibles', 0)
    
    p = doc.add_paragraph('Utilisez les balises suivantes dans votre document Word :')
    placeholders = [
        "{{Num_Sequence}}", "{{Initiale}}", "{{Civilite}}", "{{Nom}}", "{{Prenom}}", "{{Matricule}}",
        "{{Direction_Departement}}", "{{Fonction}}", "{{Date_Embauche}}", 
        "{{Numero_Compte}}", "{{Cle_RIB}}", "{{Code_Banque}}", "{{Code_Guichet}}", 
        "{{Intitule_Banque}}", "{{Date_Retraite}}", "{{Annees_Restantes}}"
    ]
    for ph in placeholders:
        doc.add_paragraph(ph, style='List Bullet')
        
    doc.add_paragraph('\nEnregistrez votre fichier sous le nom "avi_autres.docx" ou "avi_sgc.docx" dans le dossier config/templates/')
    
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=model_avi_placeholders.docx"}
    )

@app.post("/api/avi/generate")
async def generate_avi(data: dict, db: Session = Depends(get_db)):
    matricule = data.get("matricule")
    template_id = data.get("template_id")
    num_sequence = data.get("num_sequence", "____")
    overrides = data.get("overrides", {})
    
    if not matricule or not template_id:
        raise HTTPException(status_code=400, detail="Matricule and Template ID are required")
        
    employee = db.query(models.Employe).filter(models.Employe.matricule == matricule).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
        
    # 1. Préparer les données
    today = datetime.now()
    
    # Auto-generate sequence number: DDMMYYYY + daily index
    date_str = today.strftime("%d%m%Y")
    today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
    daily_count = db.query(models.Document).filter(models.Document.date_traitement >= today_start).count()
    index = daily_count + 1
    num_sequence = f"{date_str}{index}"
    
    retirement_date = "____/____/____"
    years_remaining = "__"
    if employee.date_naissance:
        try:
            ret_date = employee.date_naissance.replace(year=employee.date_naissance.year + 60)
        except ValueError: # Handling Feb 29th
            ret_date = employee.date_naissance.replace(year=employee.date_naissance.year + 60, month=2, day=28)
            
        retirement_date = ret_date.strftime("%d %B %Y")
        years_remaining = max(0, ret_date.year - today.year)
    
    def clean_val(val):
        if val is None or pd.isna(val): return ""
        s = str(val).strip()
        return s[:-2] if s.endswith('.0') else s

    def pad_val(val, length=5):
        cleaned = clean_val(val)
        if not cleaned: return "0" * length
        return cleaned.zfill(length)

    code_banque_padded = pad_val(employee.code_banque, 5)
    code_guichet_padded = pad_val(employee.code_guichet, 5)

    initiales = data.get("initiales") or overrides.get("initiales") or ""

    base_data = {
        "Date": today.strftime("%d/%m/%Y"),
        "Num_Sequence": num_sequence,
        "Initiale": initiales,
        "Civilite": overrides.get("civilite") or employee.civilite or "M.",
        "Nom": overrides.get("nom") or employee.nom,
        "Prenom": overrides.get("prenom") or employee.prenom or "",
        "Matricule": employee.matricule,
        "Direction_Departement": overrides.get("departement") or employee.departement or "N/A",
        "Fonction": overrides.get("poste") or employee.poste or "N/A",
        "Date_Embauche": employee.date_embauche.strftime("%d/%m/%Y") if employee.date_embauche else "N/A",
        "Numero_Compte": clean_val(employee.compte_bancaire) or "________________",
        "Numero_Compte_1": clean_val(employee.compte_bancaire) or "________________",
        "Numéro_de_compte_1": clean_val(employee.compte_bancaire) or "________________",
        "Cle_RIB": clean_val(employee.cle_rib) or "__",
        "Cle_RIB_1": clean_val(employee.cle_rib) or "__",
        "Clé_RIB_1": clean_val(employee.cle_rib) or "__",
        "Code_Banque": code_banque_padded,
        "Code_Banque_1": code_banque_padded,
        "code_banque": code_banque_padded,
        "Code_Guichet": code_guichet_padded,
        "Code_Guichet_1": code_guichet_padded,
        "Code_Guichet_": code_guichet_padded,
        "code_guichet": code_guichet_padded,
        "Intitule_Banque": overrides.get("libelle_banque") or employee.libelle_banque or "N/A",
        "Date_Retraite": overrides.get("date_retraite") or retirement_date,
        "Annees_Restantes": str(overrides.get("annees_restantes") or years_remaining)
    }

    # Handling special overrides (date, rib)
    if overrides.get("date_embauche"):
        try:
            base_data["Date_Embauche"] = datetime.strptime(overrides["date_embauche"], "%Y-%m-%d").strftime("%d/%m/%Y")
        except: base_data["Date_Embauche"] = overrides["date_embauche"]
    
    if overrides.get("rib"):
        rib_val = overrides["rib"]
        clean_rib = "".join(c for c in rib_val if c.isdigit())
        if len(clean_rib) >= 13:
            base_data["Numero_Compte"] = clean_rib[-13:-2]
            base_data["Cle_RIB"] = clean_rib[-2:]
        else: base_data["Numero_Compte"] = rib_val

    # 2. Générer le document (Priorité DOCX)
    docx_template_path = f"config/templates/{template_id}.docx"
    final_pdf_bytes = None

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_pdf_path = os.path.join(tmpdir, "initial.pdf")
            
            if os.path.exists(docx_template_path):
                # Rendu DOCX
                doc = DocxTemplate(docx_template_path)
                doc.render(base_data)
                temp_docx_path = os.path.join(tmpdir, "temp.docx")
                doc.save(temp_docx_path)
                
                # Conversion DOCX -> PDF
                convert(temp_docx_path, temp_pdf_path)
            else:
                # Fallback JSON -> PDF si DOCX absent
                json_path = f"config/templates/{template_id}.json"
                if not os.path.exists(json_path):
                    raise FileNotFoundError("Template not found")
                with open(json_path, "r", encoding='utf-8') as f:
                    template = json.load(f)
                content = template["content"]
                for k, v in base_data.items(): content = content.replace(f"{{{k}}}", str(v))
                
                pdf = AVIPDF()
                pdf.add_page()
                pdf.set_y(70)
                pdf.set_font("helvetica", "B", 12)
                pdf.multi_cell(190, 10, content.split('\n')[0], border=1, align='C')
                pdf.ln(5)
                pdf.set_font("helvetica", "", 11)
                pdf.multi_cell(0, 7, '\n'.join(content.split('\n')[1:]).strip(), align='L')
                pdf.output(temp_pdf_path)

            # 3. Dropbox Upload (Initial PDF)
            with open(temp_pdf_path, "rb") as f:
                initial_bytes = f.read()
            
            dropbox_path = f"/AVIs/AVI_{employee.matricule}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
            upload_res = dropbox_gateway.upload_bytes(initial_bytes, dropbox_path)
            
            if upload_res["status"] == "success":
                # 4. Get Share Link & Generate QR
                link_res = dropbox_gateway.get_share_link(dropbox_path)
                if link_res["status"] == "success":
                    # Generate QR Image
                    qr = qrcode.make(link_res["url"])
                    qr_img_path = os.path.join(tmpdir, "qr.png")
                    qr.save(qr_img_path)
                    
                    # 5. "Stamp" QR Code on PDF with fitz
                    doc_pdf = fitz.open(temp_pdf_path)
                    page = doc_pdf[0]
                    
                    # Default Position: Bottom Center
                    # For avi_autres: move 1cm down and 1cm left from current baseline
                    if template_id == "avi_autres":
                        # Original: Rect(257, 683, 337, 763)
                        # New: x-28, y+28
                        rect = fitz.Rect(229, 711, 309, 791)
                    else:
                        # Position: Bottom Center, moved 2cm up from very bottom
                        rect = fitz.Rect(257, 683, 337, 763) 
                        
                    page.insert_image(rect, filename=qr_img_path)
                    
                    final_pdf_path = os.path.join(tmpdir, "final.pdf")
                    doc_pdf.save(final_pdf_path)
                    doc_pdf.close()
                    
                    with open(final_pdf_path, "rb") as f:
                        final_pdf_bytes = f.read()
                    
                    # Update Dropbox with final stamped version
                    dropbox_gateway.upload_bytes(final_pdf_bytes, dropbox_path)

            if final_pdf_bytes is None:
                final_pdf_bytes = initial_bytes
            
            # --- LOCAL STORAGE LOGIC ---
            # Structure: output/UD/Année/Structure/Mois/AVI/filename
            annee_val = today.strftime("%Y")
            mois_val = today.strftime("%m") # Numeric month for AVIs (03, 04, etc.)
            etab_clean = "".join(c for c in (employee.etablissement or "Inconnu") if c.isalnum() or c == ' ').strip().replace(' ', '_')
            
            local_dir = os.path.join(OUTPUT_DIR, "UD", annee_val, etab_clean, mois_val, "AVI")
            os.makedirs(local_dir, exist_ok=True)
            
            local_filename = f"AVI_{employee.matricule}_{today.strftime('%Y%m%d%H%M%S')}.pdf"
            local_path = os.path.join(local_dir, local_filename)
            
            with open(local_path, "wb") as f:
                f.write(final_pdf_bytes)

            # Log to Database to increment daily index
            new_doc = models.Document(
                nom_fichier=local_filename,
                chemin_fichier=local_path,
                dropbox_path=dropbox_path,
                matricule_employe=employee.matricule,
                periode=today.strftime("%B %Y")
            )
            db.add(new_doc)
            db.commit()

    except Exception as e:
        print(f"Error in AVI Generation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    return StreamingResponse(
        io.BytesIO(final_pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=AVI_{employee.matricule}.pdf"}
    )

# --- Messaging Stats Endpoints ---

@app.get("/api/messages/stats")
def get_message_stats(db: Session = Depends(get_db)):
    total = db.query(models.Message).count()
    # Handle different possible status labels
    sent = db.query(models.Message).filter(models.Message.statut.in_(['sent', 'Délivré'])).count()
    failed = db.query(models.Message).filter(models.Message.statut.in_(['failed', 'Échec'])).count()
    pending = db.query(models.Message).filter(models.Message.statut.in_(['pending', 'En attente'])).count()
    
    return {
        "total": str(total),
        "sent": str(sent),
        "failed": str(failed),
        "pending": str(pending)
    }

@app.get("/api/messages/logs")
def get_message_logs(limit: int = 10, db: Session = Depends(get_db)):
    logs = db.query(models.Message).order_by(models.Message.date_envoi.desc()).limit(limit).all()
    
    result = []
    for log in logs:
        # Try to find employee name via document
        name = "Inconnu"
        if log.document and log.document.employee:
            emp = log.document.employee
            name = f"{emp.nom} {emp.prenom or ''}"
            
        result.append({
            "name": name,
            "phone": log.telephone_destination,
            "status": log.statut,
            "time": log.date_envoi.strftime("%H:%M") if log.date_envoi else "--:--"
        })
    return result

@app.get("/api/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    emp_count = db.query(models.Employe).count()
    doc_count = db.query(models.Document).count()
    msg_count = db.query(models.Message).count()
    
    return [
        { "label": 'Employés Actifs', "value": str(emp_count), "change": '+2.4%', "icon": 'Users', "color": 'blue' },
        { "label": 'Bulletins de Paie', "value": str(doc_count), "subtext": 'Total généré', "progress": 100, "icon": 'Receipt', "color": 'orange' },
        { "label": 'Messages Envoyés', "value": str(msg_count), "change": 'WhatsApp', "icon": 'MessageSquare', "color": 'purple', "urgent": False },
        { "label": 'Demandes Validées', "value": '0', "change": '100% succès', "icon": 'BadgeCheck', "color": 'emerald' },
    ]

# Serve Frontend Static Files
from fastapi.staticfiles import StaticFiles
frontend_dist = os.path.join(os.getcwd(), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        # Prevent catching API routes if they were missed
        if full_path.startswith("api/") or full_path.startswith("config"):
            raise HTTPException(status_code=404)
        
        index_path = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "Frontend not build. Run 'npm run build' in frontend directory."}

if __name__ == "__main__":
    import uvicorn
    import webbrowser
    from threading import Timer

    # Ouvre le navigateur après 1.5 seconde
    Timer(1.5, lambda: webbrowser.open("http://localhost:8000")).start()
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
