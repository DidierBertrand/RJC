import os
import sys
import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from PIL import Image

def get_application_path():
    """Obtient le chemin d'accès du script ou de l'exécutable."""
    if getattr(sys, 'frozen', False):
        # Si l'application est 'gelée' (exécutable), le chemin est celui de l'exécutable
        return os.path.dirname(sys.executable)
    else:
        # Sinon, c'est le chemin du script .py
        return os.path.dirname(os.path.abspath(__file__))

def create_watermark_pdf(image_path, page_width, page_height):
    """Crée un PDF d'une page avec l'image en filigrane."""
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=(page_width, page_height))
    
    try:
        with Image.open(image_path) as img:
            img_w, img_h = img.size
    except Exception as e:
        print(f"Erreur à l'ouverture de l'image {image_path}: {e}")
        return None

    aspect = img_h / float(img_w)
    display_width = float(page_width) * 0.8
    display_height = display_width * aspect
    
    x = (float(page_width) - display_width) / 2
    y = (float(page_height) - display_height) / 2
    
    can.saveState()
    can.setFillAlpha(0.2)
    can.drawImage(image_path, x, y, width=display_width, height=display_height, mask='auto')
    can.restoreState()
    can.save()
    
    packet.seek(0)
    return PdfReader(packet)

def apply_watermark_to_all_pdfs(source_folder, watermark_image_path, output_folder):
    """Applique le filigrane à tous les PDFs d'un dossier."""
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
        print(f"Dossier de sortie créé : '{output_folder}'")

    pdf_files = [f for f in os.listdir(source_folder) if f.lower().endswith('.pdf')]
    total_files = len(pdf_files)
    
    if total_files == 0:
        print("Aucun fichier PDF trouvé dans ce dossier.")
        return

    print(f"{total_files} fichier(s) PDF à traiter.")

    for i, filename in enumerate(pdf_files):
        pdf_path = os.path.join(source_folder, filename)
        print(f"({i+1}/{total_files}) Traitement de '{filename}'...")

        try:
            with open(pdf_path, "rb") as file_handle:
                input_pdf = PdfReader(file_handle)
                output_pdf = PdfWriter()

                first_page_dims = input_pdf.pages[0].mediabox
                watermark_pdf = create_watermark_pdf(
                    watermark_image_path,
                    first_page_dims.width,
                    first_page_dims.height
                )
                if watermark_pdf is None:
                    print(f"  -> ERREUR : N'a pas pu créer le filigrane, fichier sauté.")
                    continue
                
                watermark_page = watermark_pdf.pages[0]

                for page in input_pdf.pages:
                    page.merge_page(watermark_page)
                    output_pdf.add_page(page)

                output_filename = os.path.join(output_folder, filename)
                with open(output_filename, "wb") as output_file:
                    output_pdf.write(output_file)
                
        except Exception as e:
            print(f"  -> ERREUR lors du traitement de {filename}: {e}")

if __name__ == "__main__":
    try:
        app_path = get_application_path()
        
        WATERMARK_IMAGE = os.path.join(app_path, 'filigrane.jpg')
        SOURCE_DIRECTORY = app_path
        OUTPUT_DIRECTORY = os.path.join(app_path, 'output_watermarked')

        if not os.path.exists(WATERMARK_IMAGE):
            print(f"ERREUR : L'image filigrane 'filigrane.jpg' est introuvable.")
            print("Veuillez copier votre image dans le même dossier que l'application et la renommer.")
        else:
            apply_watermark_to_all_pdfs(SOURCE_DIRECTORY, WATERMARK_IMAGE, OUTPUT_DIRECTORY)
            print("\nOpération terminée.")
            
    except Exception as e:
        print(f"Une erreur inattendue est survenue: {e}")
    
    print("\nAppuyez sur Entrée pour fermer cette fenêtre.")
    input()