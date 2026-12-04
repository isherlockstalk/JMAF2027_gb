import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Charge les variables depuis le fichier .env
load_dotenv()

def get_db_connection():
    """
    Ouvre une connexion à la base de données PostgreSQL.
    Retourne un objet 'connection' qu'on utilise dans main.py
    """
    try:
        conn = psycopg2.connect(
            dbname="gestion_billets",
            user="postgres",
            password="fervent3",
            host="localhost",
            port="5432",
            cursor_factory=RealDictCursor  # <--- TRÈS IMPORTANT
        )
        return conn
    except Exception as e:
        print(f"  Erreur de connexion à la BDD : {e}")
        raise e

