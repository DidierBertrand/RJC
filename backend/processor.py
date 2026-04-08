import fitz  # PyMuPDF
import json
import sqlite3
from datetime import datetime
import os
import easyocr
import numpy as np
from PIL import Image
import io

class PDFProcessor:
    def __init__(self, config_path, db_path="splitter.db"):
        self.config_path = config_path
        self.db_path = db_path
        self.reader = None # Lazy load EasyOCR
        self.coords = {}
        self.load_config()

    def load_config(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                self.coords = json.load(f)
        else:
            self.coords = {}

    def get_reader(self):
        if self.reader is None:
            self.reader = easyocr.Reader(['fr'])
        return self.reader

    def extract_text_from_zone(self, page, zone_coords):
        """
        Extract text from a specific zone on a PDF page.
        Uses PyMuPDF first, fallbacks to EasyOCR if no text found.
        """
        # Scale coordinates (1.0 because frontend uses 1x zoom rendering)
        scale = 1.0
        rect = fitz.Rect(
            zone_coords['x1'] / scale, 
            zone_coords['y1'] / scale, 
            zone_coords['x2'] / scale, 
            zone_coords['y2'] / scale
        )
        text = page.get_text("text", clip=rect).strip()

        if not text:
            # Fallback to OCR
            pix = page.get_pixmap(clip=rect)
            img = Image.open(io.BytesIO(pix.tobytes()))
            img_np = np.array(img)
            results = self.get_reader().readtext(img_np)
            text = " ".join([res[1] for res in results]).strip()
        
        return text

    def process_pdf(self, input_path, output_dir, callback=None):
        doc = fitz.open(input_path)
        output_files = []
        total_pages = len(doc)

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        last_mois = "Inconnu"
        last_annee = "Inconnu"

        for page_num in range(total_pages):
            if callback:
                callback(page_num + 1, total_pages, f"Traitement de la page {page_num + 1}...")
            
            page = doc[page_num]
            
            # Extract fields with safety checks
            def safe_extract(key):
                coords = self.coords.get(key)
                if not coords or not all(k in coords for k in ['x1', 'y1', 'x2', 'y2']):
                    return "Inconnu"
                return self.extract_text_from_zone(page, coords)

            matricule = safe_extract('matricule')
            nom = safe_extract('nom')
            date_str = safe_extract('date')
            etablissement = safe_extract('etablissement')

            # Clean fields for filename
            matricule_clean = "".join(c for c in matricule if c.isalnum())
            nom_clean = "".join(c for c in nom if c.isalnum() or c == ' ').strip().replace(' ', '_')
            etablissement_clean = "".join(c for c in etablissement if c.isalnum() or c == ' ').strip().replace(' ', '_')
            
            # Extract Mois and Annee for directory structure
            date_parts = date_str.replace('/', ' ').split()
            
            mois = "Inconnu"
            annee = "Inconnu"
            
            if len(date_parts) >= 3:
                # Format 31 03 2026 -> mois is second part
                mois = date_parts[1]
                annee = date_parts[2]
            elif len(date_parts) == 2:
                # Format Janvier 2024
                mois = date_parts[0]
                annee = date_parts[1]
            
            # Persistence fallback
            if mois == "Inconnu" and last_mois != "Inconnu":
                mois = last_mois
            if annee == "Inconnu" and last_annee != "Inconnu":
                annee = last_annee

            if mois != "Inconnu": last_mois = mois
            if annee != "Inconnu": last_annee = annee
            
            mois = "".join(c for c in mois if c.isalnum())
            annee = "".join(c for c in annee if c.isalnum())
            
            if len(annee) == 2:
                annee = "20" + annee
            
            # Change UD to RJC as requested
            dynamic_path = os.path.join(output_dir, "RJC", mois, etablissement_clean, "Bulletin Paie")
            if not os.path.exists(dynamic_path):
                os.makedirs(dynamic_path, exist_ok=True)

            # Fallback for empty fields to avoid invalid filenames
            etab_tag = etablissement_clean or "E"
            mat_tag = matricule_clean or "Inconnu"
            nom_tag = nom_clean or "Inconnu"
            
            filename = f"{etab_tag}_{mat_tag}_{nom_tag}_{mois}_{annee}.pdf"
            pdf_output_path = os.path.join(dynamic_path, filename)
            
            # Check for name collisions in THIS batch to avoid overwriting before sync
            if any(f['path'] == pdf_output_path for f in output_files):
                timestamp = datetime.now().strftime("%H%M%S_%f")[:10]
                filename = f"{etab_tag}_{mat_tag}_{nom_tag}_{mois}_{annee}_{timestamp}.pdf"
                pdf_output_path = os.path.join(dynamic_path, filename)

            dropbox_path = f"/RJC/{mois}/{etablissement_clean or 'E'}/Bulletin Paie/{filename}"

            new_doc = fitz.open()
            try:
                new_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
                
                password = self._get_employee_password(matricule_clean)
                try:
                    if password:
                        perm = fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY | fitz.PDF_PERM_ANNOTATE
                        new_doc.save(pdf_output_path, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="admin", user_pw=password, permissions=perm)
                    else:
                        new_doc.save(pdf_output_path)
                except Exception as save_err:
                    # If permission denied (file locked), try with a unique timestamp
                    if "Permission denied" in str(save_err) or "code=2" in str(save_err):
                        unique_id = datetime.now().strftime("%H%M%S_%f")
                        filename = f"{etab_tag}_{mat_tag}_{nom_tag}_{mois}_{annee}_{unique_id}.pdf"
                        pdf_output_path = os.path.join(dynamic_path, filename)
                        new_doc.save(pdf_output_path)
                    else:
                        raise save_err
            finally:
                new_doc.close()

            self._log_document(filename, pdf_output_path, matricule_clean, f"{mois} {annee}", mois, annee, dropbox_path)
            self._update_employee_structure(matricule_clean, etablissement)

            output_files.append({
                "original_page": page_num + 1,
                "filename": filename,
                "path": pdf_output_path,
                "matricule": matricule_clean,
                "nom": nom_clean,
                "mois": mois,
                "annee": annee,
                "etablissement": etablissement
            })


        doc.close()
        return output_files

    def _update_employee_structure(self, matricule, etablissement_raw):
        """Updates the employee's establishment info in the database based on extraction."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 1. Try to find a matching CodeETablissement in the Etablissement table
            # We use LIKE or direct match if etablissement_raw is the short code
            etab_code = etablissement_raw.strip().split()[0] # e.g., "ENSET" from "ENSET ECOLE..."
            
            cursor.execute("SELECT IdEtablissement, CodeETablissement FROM Etablissement WHERE CodeETablissement = ? OR ? LIKE CodeETablissement || '%'", (etab_code, etablissement_raw))
            row_etab = cursor.fetchone()
            
            if row_etab:
                etab_id = row_etab[0]
                actual_code = row_etab[1]
                cursor.execute("""
                    UPDATE Employe 
                    SET etablissement = ?, etablissement_id = ? 
                    WHERE matricule = ?
                """, (actual_code, etab_id, matricule))
            else:
                # Fallback: update just the text if no structured establishment found
                cursor.execute("""
                    UPDATE Employe 
                    SET etablissement = ?
                    WHERE matricule = ?
                """, (etablissement_raw, matricule))
                
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error updating employee structure for {matricule}: {e}")

    def _get_employee_password(self, matricule):
        """Retrieves the PDF encryption password for an employee from the DB."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT mot_de_passe_pdf FROM Employe WHERE matricule = ?", (matricule,))
            row = cursor.fetchone()
            conn.close()
            return row[0] if row and row[0] else None
        except Exception as e:
            print(f"Error fetching password for {matricule}: {e}")
            return None

    def _log_document(self, filename, path, matricule, periode, mois=None, annee=None, dropbox_path=None):
        """Logs the processed document into the database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO Document (nom_fichier, chemin_fichier, matricule_employe, periode, mois, annee, dropbox_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (filename, path, matricule, periode, mois, annee, dropbox_path))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error logging document {filename}: {e}")

if __name__ == "__main__":
    # Test script
    processor = PDFProcessor()
    # result = processor.process_pdf("sample.pdf", "output")
    # print(result)
