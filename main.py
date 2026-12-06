from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from database import get_db_connection
from fastapi.middleware.cors import CORSMiddleware
import csv
import io

app = FastAPI(title="Gestion Billets - Jmaf 2027", version="1.0")
templates = Jinja2Templates(directory="templates")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # À restreindre plus tard si besoin
    allow_credentials=False,  # Doit être False si allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 1. MODELES DE DONNÉES (Validation Pydantic)
# ==========================================
class LoginVendeur(BaseModel):
    code_vendeur: str
    pin_code: str

class EnregistrementAcheteur(BaseModel):
    nom_complet: str
    paroisse: str
    table_numero: str = None
    vendeur_id: int


# ==========================================
# 2. ROUTES POUR LES PAGES WEB (Frontend)
# ==========================================
@app.get("/", response_class=HTMLResponse)
def page_login(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

@app.get("/vendeur", response_class=HTMLResponse)
def page_vendeur(request: Request):
    return templates.TemplateResponse(request=request, name="vendeur.html")

@app.get("/protocole", response_class=HTMLResponse)
def page_protocole(request: Request):
    return templates.TemplateResponse(request=request, name="protocole.html")

@app.get("/admin", response_class=HTMLResponse)
def page_admin(request: Request):
    return templates.TemplateResponse(request=request, name="admin.html")

@app.get("/affiche", response_class=HTMLResponse)
def page_affiche(request: Request):
    return templates.TemplateResponse(request=request, name="affiche.html")


# ==========================================
# 3. API VENDEUR (Vente de billets)
# ==========================================
@app.post("/api/auth/seller-login")
def login_vendeur(data: LoginVendeur):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nom_complet, code_vendeur FROM sellers WHERE code_vendeur = %s AND pin_code = %s AND est_actif = TRUE", 
                (data.code_vendeur, data.pin_code)
            )
            vendeur = cur.fetchone()
            
            if not vendeur:
                raise HTTPException(status_code=401, detail="Code vendeur ou PIN incorrect.")
            
            return {"message": "Connexion réussie", "vendeur": vendeur}
    finally:
        conn.close()

@app.get("/api/tickets/{code_qr}")
def scanner_billet(code_qr: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM tickets WHERE code_qr_unique = %s", (code_qr,))
            billet = cur.fetchone()
            
            if not billet:
                raise HTTPException(status_code=404, detail="Billet introuvable. Faux billet ?")
            if billet["statut"] == "VENDU":
                raise HTTPException(status_code=400, detail="  Ce billet a déjà été vendu !")
            if billet["statut"] == "ENTRE":
                raise HTTPException(status_code=400, detail="  Ce billet est déjà entré.")
                
            return {"message": "Billet valide", "ticket": billet}
    finally:
        conn.close()

@app.post("/api/tickets/{code_qr}/vendre")
def vendre_billet(code_qr: str, data: EnregistrementAcheteur):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM tickets WHERE code_qr_unique = %s FOR UPDATE", (code_qr,))
            ticket = cur.fetchone()
            
            if not ticket:
                raise HTTPException(status_code=404, detail="Billet introuvable")
            if ticket["statut"] != "DISPONIBLE":
                raise HTTPException(status_code=400, detail="Billet déjà vendu ou invalide")

            cur.execute(
                "INSERT INTO buyers (ticket_id, nom_complet, paroisse, table_numero) VALUES (%s, %s, %s, %s)",
                (ticket["id"], data.nom_complet, data.paroisse, data.table_numero)
            )
            
            cur.execute(
                "UPDATE tickets SET statut = 'VENDU', seller_id = %s WHERE id = %s",
                (data.vendeur_id, ticket["id"])
            )
            
            conn.commit()
            return {"message": "  Vente enregistrée avec succès !"}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Erreur serveur : {str(e)}")
    finally:
        conn.close()


# ==========================================
# 4. API PROTOCOLE (Contrôle d'entrée)
# ==========================================
@app.get("/api/protocole/tickets/{code_qr}")
def controler_billet(code_qr: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT t.id, t.statut, b.nom_complet, b.paroisse, b.table_numero, b.date_entree 
                FROM tickets t 
                LEFT JOIN buyers b ON t.id = b.ticket_id 
                WHERE t.code_qr_unique = %s
            """, (code_qr,))
            resultat = cur.fetchone()
            
            if not resultat:
                raise HTTPException(status_code=404, detail="  Faux billet. Introuvable.")
            if resultat["statut"] == "DISPONIBLE":
                raise HTTPException(status_code=400, detail="  Billet non vendu. Accès refusé.")
            if resultat["statut"] == "ENTRE":
                date_entree = resultat["date_entree"].strftime("%H:%M") if resultat["date_entree"] else "inconnue"
                raise HTTPException(status_code=400, detail=f"  Déjà entré à {date_entree} !")
                
            return {"message": "Billet valide", "acheteur": resultat}
    finally:
        conn.close()

@app.post("/api/protocole/tickets/{code_qr}/valider")
def valider_entree(code_qr: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM tickets WHERE code_qr_unique = %s FOR UPDATE", (code_qr,))
            ticket = cur.fetchone()
            
            if not ticket or ticket["statut"] != "VENDU":
                raise HTTPException(status_code=400, detail="Billet non valide pour l'entrée")

            cur.execute("UPDATE tickets SET statut = 'ENTRE' WHERE id = %s", (ticket["id"],))
            cur.execute(
                "UPDATE buyers SET entree_validee = TRUE, date_entree = CURRENT_TIMESTAMP WHERE ticket_id = %s", 
                (ticket["id"],)
            )
            
            conn.commit()
            return {"message": "  Entrée validée !"}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Erreur : {str(e)}")
    finally:
        conn.close()


# ==========================================
# 5. API ADMIN (Statistiques et Export)
# ==========================================
@app.get("/api/admin/stats")
def stats_globales():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT statut, COUNT(*) as total FROM tickets GROUP BY statut")
            resultats = cur.fetchall()
            
            total_dispos = 0
            total_vendus = 0
            total_entrees = 0

            for row in resultats:
                if row["statut"] == "DISPONIBLE":
                    total_dispos = row["total"]
                elif row["statut"] == "VENDU":
                    total_vendus += row["total"]
                elif row["statut"] == "ENTRE":
                    total_entrees = row["total"]
                    total_vendus += row["total"]

            return {
                "DISPONIBLE": total_dispos,
                "VENDU": total_vendus,
                "ENTRE": total_entrees
            }
    finally:
        conn.close()

@app.get("/api/admin/vendeurs")
def stats_vendeurs():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT s.code_vendeur, s.nom_complet, COUNT(t.id) as ventes 
                FROM sellers s 
                LEFT JOIN tickets t ON s.id = t.seller_id AND t.statut IN ('VENDU', 'ENTRE')
                GROUP BY s.id, s.code_vendeur, s.nom_complet
                ORDER BY ventes DESC
            """)
            return cur.fetchall()
    finally:
        conn.close()

@app.get("/api/admin/export-csv")
def export_csv():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT b.nom_complet, b.paroisse, b.table_numero, 
                       s.code_vendeur, b.entree_validee, b.date_entree, t.code_qr_unique
                FROM buyers b
                JOIN tickets t ON b.ticket_id = t.id
                LEFT JOIN sellers s ON t.seller_id = s.id
                ORDER BY b.nom_complet ASC
            """)
            acheteurs = cur.fetchall()

            output = io.StringIO()
            writer = csv.writer(output, delimiter=';')
            
            writer.writerow(['Nom Complet', 'Paroisse', 'Table', 'Vendeur', 'Billet', 'Est Entré', 'Heure Entrée'])
            
            for a in acheteurs:
                est_entre = "Oui" if a['entree_validee'] else "Non"
                heure = a['date_entree'].strftime("%H:%M") if a['date_entree'] else "-"
                writer.writerow([
                    a['nom_complet'], 
                    a['paroisse'], 
                    a['table_numero'] or "-", 
                    a['code_vendeur'] or "-",
                    a['code_qr_unique'],
                    est_entre,
                    heure
                ])
            
            output.seek(0)
            
            return StreamingResponse(
                iter([output.getvalue()]), 
                media_type="text/csv", 
                headers={"Content-Disposition": "attachment; filename=participants.csv"}
            )
    finally:
        conn.close()

