import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
import os
from database import get_db_connection

# Configuration
NOMBRE_BILLETS = 500
DOSSIER_SORTIE = "billets_pdf"
PREFIXE = "JMAF" # Le préfixe des billets (ex: JMAF-0001)
ACTIVITY_ID = 1 

if not os.path.exists(DOSSIER_SORTIE):
    os.makedirs(DOSSIER_SORTIE)

def inserer_billets_en_bdd():
    print(f"  Insertion de {NOMBRE_BILLETS} billets dans la base de données...")
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            for i in range(1, NOMBRE_BILLETS + 1):
                code_qr = f"{PREFIXE}-{i:04d}"
                
                # ON CONFLICT DO NOTHING évite les erreurs si on relance le script
                cur.execute("""
                    INSERT INTO tickets (activity_id, code_qr_unique, statut) 
                    VALUES (%s, %s, 'DISPONIBLE')
                    ON CONFLICT (code_qr_unique) DO NOTHING
                """, (ACTIVITY_ID, code_qr))
        conn.commit()
        print(f"  Billets insérés dans la base avec succès !")
    except Exception as e:
        conn.rollback()
        print(f"  Erreur d'insertion BDD : {e}")
    finally:
        conn.close()

def generer_pdf():
    print("  Génération du PDF en cours...")
    pdf_path = os.path.join(DOSSIER_SORTIE, "billets_JMAF_2027.pdf")
    c = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4

    billets_par_page = 6
    compteur = 1

    for page in range((NOMBRE_BILLETS // billets_par_page) + 1):
        for pos in range(billets_par_page):
            if compteur > NOMBRE_BILLETS:
                break

            code_qr = f"{PREFIXE}-{compteur:04d}"

            # 1. Générer l'image du QR Code
            qr = qrcode.QRCode(version=1, box_size=10, border=2)
            qr.add_data(code_qr)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            
            img_path = f"temp_qr_{compteur}.png"
            img.save(img_path)

            # 2. Position sur la page
            x = (pos % 2) * (width / 2)
            y = height - ((pos // 2) + 1) * (height / 2)

            # 3. Dessin du cadre
            c.setStrokeColorRGB(0.8, 0.8, 0.8)
            c.rect(x + 1*cm, y + 1*cm, (width/2) - 2*cm, (height/2) - 2*cm)

            # 4. Textes du billet
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(x + 2*cm, y + (height/2) - 3*cm, "JMAF 2027 - BIRAVA")
            
            c.setFont("Helvetica-Bold", 12)
            c.drawString(x + 2*cm, y + (height/2) - 4*cm, f"N° {code_qr}")
            
            c.setFont("Helvetica", 10)
            c.drawString(x + 2*cm, y + (height/2) - 5*cm, "Dimanche 17 Janvier 2027 à 06h00")

            # 5. Insertion de l'image QR
            c.drawImage(img_path, x + 2*cm, y + 2*cm, width=4*cm, height=4*cm)

            # 6. Lignes d'écriture au stylo
            c.setFont("Helvetica", 10)
            c.line(x + 7*cm, y + 4*cm, x + 11*cm, y + 4*cm)
            c.drawString(x + 7*cm, y + 4.2*cm, "Nom:")
            
            c.line(x + 7*cm, y + 3*cm, x + 11*cm, y + 3*cm)
            c.drawString(x + 7*cm, y + 3.2*cm, "Paroisse:")

            os.remove(img_path)
            compteur += 1

        c.showPage()

    c.save()
    print(f"  PDF généré avec succès : {pdf_path}")

if __name__ == "__main__":
    inserer_billets_en_bdd()
    generer_pdf()

