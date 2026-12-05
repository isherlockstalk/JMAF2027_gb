from database import get_db_connection

print("  Connexion à la base Render...")
conn = get_db_connection()

try:
    with conn.cursor() as cur:
        print("Création des tables...")
        # Création de la table activities
        cur.execute("""
            CREATE TABLE IF NOT EXISTS activities (
                id SERIAL PRIMARY KEY,
                nom VARCHAR(255) NOT NULL,
                date_evenement DATE NOT NULL,
                capacite_totale INT NOT NULL,
                statut VARCHAR(50) DEFAULT 'EN_PREPARATION',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Création de la table sellers
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sellers (
                id SERIAL PRIMARY KEY,
                activity_id INT REFERENCES activities(id),
                nom_complet VARCHAR(255) NOT NULL,
                code_vendeur VARCHAR(50) UNIQUE NOT NULL,
                pin_code VARCHAR(10) NOT NULL,
                est_actif BOOLEAN DEFAULT TRUE
            );
        """)

        # Création de la table tickets
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id SERIAL PRIMARY KEY,
                activity_id INT REFERENCES activities(id),
                code_qr_unique VARCHAR(100) UNIQUE NOT NULL,
                statut VARCHAR(50) DEFAULT 'DISPONIBLE',
                seller_id INT REFERENCES sellers(id) NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Création de la table buyers
        cur.execute("""
            CREATE TABLE IF NOT EXISTS buyers (
                id SERIAL PRIMARY KEY,
                ticket_id INT UNIQUE REFERENCES tickets(id),
                nom_complet VARCHAR(255) NOT NULL,
                paroisse VARCHAR(255) NOT NULL,
                table_numero VARCHAR(50) NULL,
                date_enregistrement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                date_entree TIMESTAMP NULL,
                entree_validee BOOLEAN DEFAULT FALSE
            );
        """)
        
        print("Insertion de l'activité et du vendeur...")
        cur.execute("""
            INSERT INTO activities (id, nom, date_evenement, capacite_totale) 
            VALUES (1, 'Activité Render', '2024-12-15', 500)
            ON CONFLICT (id) DO NOTHING;
        """)
        
        cur.execute("""
            INSERT INTO sellers (activity_id, nom_complet, code_vendeur, pin_code) 
            VALUES (1, 'Vendeur Alpha', 'V09', '1234')
            ON CONFLICT (code_vendeur) DO UPDATE SET pin_code = '1234';
        """)
        
        conn.commit()
        print("  TABLES CRÉÉES ET VENDEUR INSÉRÉ AVEC SUCCÈS !")
        
        # Vérification
        cur.execute("SELECT * FROM sellers")
        print(f"  Vendeurs dans la base : {cur.fetchall()}")

except Exception as e:
    print(f"  Erreur : {e}")
    conn.rollback()
finally:
    conn.close()

