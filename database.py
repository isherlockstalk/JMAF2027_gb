import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Charge les variables depuis le fichier .env (pour le local)
load_dotenv()

def get_db_connection():
    # Si on est sur Render, la variable DATABASE_URL existe.
    database_url = os.getenv("DATABASE_URL")
    
    if database_url:
        # Render utilise parfois 'postgres://', psycopg2 veut 'postgresql://'
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        conn = psycopg2.connect(database_url, cursor_factory=RealDictCursor)
    else:
        # Sinon, on utilise les identifiants locaux du fichier .env
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            cursor_factory=RealDictCursor
        )
    return conn

