-- ==========================================
-- 1. CRÉATION DES TABLES
-- ==========================================

-- Table des Activités (pour gérer plusieurs événements)
CREATE TABLE activities (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(255) NOT NULL,
    date_evenement DATE NOT NULL,
    capacite_totale INT NOT NULL,
    statut VARCHAR(50) DEFAULT 'EN_PREPARATION', -- EN_PREPARATION, EN_VENTE, EN_COURS, TERMINEE
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table des Vendeurs
CREATE TABLE sellers (
    id SERIAL PRIMARY KEY,
    activity_id INT REFERENCES activities(id),
    nom_complet VARCHAR(255) NOT NULL,
    code_vendeur VARCHAR(50) UNIQUE NOT NULL, -- Ex: 'V09'
    pin_code VARCHAR(10) NOT NULL,            -- Ex: '1234'
    est_actif BOOLEAN DEFAULT TRUE
);

-- Table des Billets (Le cœur du système)
CREATE TABLE tickets (
    id SERIAL PRIMARY KEY,
    activity_id INT REFERENCES activities(id),
    code_qr_unique VARCHAR(100) UNIQUE NOT NULL, -- Ex: 'INV-0001'
    statut VARCHAR(50) DEFAULT 'DISPONIBLE',     -- DISPONIBLE, VENDU, ENTRE
    seller_id INT REFERENCES sellers(id) NULL,   -- Rempli au moment de la vente
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table des Acheteurs (Créée au moment de la vente)
CREATE TABLE buyers (
    id SERIAL PRIMARY KEY,
    ticket_id INT UNIQUE REFERENCES tickets(id), -- Un billet = Un seul acheteur
    nom_complet VARCHAR(255) NOT NULL,
    paroisse VARCHAR(255) NOT NULL,
    table_numero VARCHAR(50) NULL,
    date_enregistrement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_entree TIMESTAMP NULL,
    entree_validee BOOLEAN DEFAULT FALSE
);

-- ==========================================
-- 2. INSERTION DES DONNÉES DE TEST
-- ==========================================

-- A. Créer une activité (ID 1)
INSERT INTO activities (nom, date_evenement, capacite_totale) 
VALUES ('Grande Activité Paroissiale 2024', '2024-12-15', 450);

-- B. Créer deux vendeurs de test
INSERT INTO sellers (activity_id, nom_complet, code_vendeur, pin_code) 
VALUES 
(1, 'Vendeur Alpha', 'V09', '1234'),
(1, 'Vendeur Beta', 'V10', '5678');

-- C. Créer 5 billets de test
INSERT INTO tickets (activity_id, code_qr_unique, statut) 
VALUES 
(1, 'INV-0001', 'DISPONIBLE'),
(1, 'INV-0002', 'DISPONIBLE'),
(1, 'INV-0003', 'DISPONIBLE'),
(1, 'INV-0004', 'DISPONIBLE'),
(1, 'INV-0005', 'DISPONIBLE');

