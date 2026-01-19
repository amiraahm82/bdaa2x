# supabase_config.py
import os
from supabase import create_client, Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

# Configuration Supabase depuis .env
SUPABASE_URL = os.getenv("SUPABASE_URL", "https://oxxuwhpaiqmqtuinbnym.supabase.co")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

# Extraire les informations de la DATABASE_URL
def parse_database_url(url):
    """Parse la DATABASE_URL pour extraire les informations de connexion"""
    if not url:
        return None
    
    # Format: postgresql://user:password@host:port/database
    url = url.replace("postgresql://", "")
    
    # Extraire user:password
    credentials_host = url.split("@")
    if len(credentials_host) != 2:
        return None
    
    credentials, host_db = credentials_host
    user_pass = credentials.split(":")
    if len(user_pass) != 2:
        return None
    
    user, password = user_pass
    
    # Extraire host:port/database
    host_port_db = host_db.split("/")
    if len(host_port_db) != 2:
        return None
    
    host_port, database = host_port_db
    host_port_parts = host_port.split(":")
    if len(host_port_parts) == 2:
        host, port = host_port_parts
    else:
        host = host_port_parts[0]
        port = "5432"  # Port par défaut PostgreSQL
    
    return {
        "host": host,
        "port": int(port),
        "database": database,
        "user": user,
        "password": password
    }

# Parser la DATABASE_URL
DB_CONFIG = parse_database_url(DATABASE_URL)

# Initialiser le client Supabase
if SUPABASE_KEY:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    print(f"✅ Client Supabase initialisé: {SUPABASE_URL}")
else:
    supabase = None
    print("⚠️ SUPABASE_KEY non configuré, client Supabase non initialisé")

if DB_CONFIG:
    print(f"✅ Configuration base de données chargée:")
    print(f"   Host: {DB_CONFIG['host']}")
    print(f"   Database: {DB_CONFIG['database']}")
    print(f"   User: {DB_CONFIG['user']}")
else:
    print("❌ DATABASE_URL invalide ou non configurée")