from fastapi import FastAPI, HTTPException, Depends
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from database import get_db_connection

# Initialisation de l'application
app = FastAPI(title="Gestion Billets - Tout-en-un", version="1.0")

# Configuration pour servir les fichiers HTML
templates = Jinja2Templates(directory="templates")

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
    """Page de connexion pour les vendeurs"""
    return templates.TemplateResponse(request= request, name="login.html", context={})

@app.get("/vendeur", response_class=HTMLResponse)
def page_vendeur(request: Request):
    """Interface de scan et de vente pour les vendeurs"""
    return templates.TemplateResponse(request= request, name="vendeur.html", context={})

@app.get("/protocole", response_class=HTMLResponse)
def page_protocole(request: Request):
    """Interface de contrôle d'entrée pour le jour J"""
    return templates.TemplateResponse(request= request, name="protocole.html", context={})

@app.get("/admin", response_class=HTMLResponse)
def page_admin(request: Request):
    """Tableau de bord pour les organisateurs"""
    return templates.TemplateResponse(request= request, name="admin.html", context={})

@app.get("/affiche", response_class=HTMLResponse)
def page_affiche(request: Request):
    """L'affiche de l'activite"""
    return templates.TemplateResponse(request= request, name="affiche.html", context={})


# ==========================================
# 3. API VENDEUR (Vente de billets)
# ==========================================
@app.post("/api/auth/seller-login")
def login_vendeur(data: LoginVendeur):
    """Authentification du vendeur"""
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
    """Vérifie si un billet est valide et prêt à être vendu"""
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
    """Enregistre l'acheteur et passe le billet en statut VENDU"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # On verrouille la ligne pour éviter la double vente
            cur.execute("SELECT id, statut FROM tickets WHERE code_qr_unique = %s FOR UPDATE", (code_qr,))
            ticket = cur.fetchone()
            
            if not ticket:
                raise HTTPException(status_code=404, detail="Billet introuvable")
            if ticket["statut"] != "DISPONIBLE":
                raise HTTPException(status_code=400, detail="Billet déjà vendu ou invalide")

            # Insertion de l'acheteur
            cur.execute(
                "INSERT INTO buyers (ticket_id, nom_complet, paroisse, table_numero) VALUES (%s, %s, %s, %s)",
                (ticket["id"], data.nom_complet, data.paroisse, data.table_numero)
            )
            
            # Mise à jour du billet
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
    """Vérifie les infos de l'acheteur avant l'entrée"""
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
    """Valide définitivement l'entrée (bouton vert)"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM tickets WHERE code_qr_unique = %s FOR UPDATE", (code_qr,))
            ticket = cur.fetchone()
            
            if not ticket or ticket["statut"] != "VENDU":
                raise HTTPException(status_code=400, detail="Billet non valide pour l'entrée")

            # Mise à jour du billet et de l'acheteur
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
# 5. API ADMIN (Statistiques)
# ==========================================
@app.get("/api/admin/stats")
def stats_globales():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # On compte les billets par statut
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
                    total_vendus += row["total"] # Un billet entré est aussi un billet vendu !

            stats = {
                "DISPONIBLE": total_dispos,
                "VENDU": total_vendus, # Le total des ventes réelles
                "ENTRE": total_entrees
            }
            
            return stats
    finally:
        conn.close()


@app.get("/api/admin/vendeurs")
def stats_vendeurs():
    """Classement des vendeurs par nombre de billets vendus"""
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

