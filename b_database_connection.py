# b_database_connection.py - VERSION CORRIGÉE
import psycopg2
import pandas as pd
import random
from datetime import datetime, timedelta
import hashlib
import warnings
from typing import Optional, List, Dict, Any
import os
from dotenv import load_dotenv

warnings.filterwarnings('ignore')

# Charger les variables d'environnement
load_dotenv()

# ===========================================
# CONFIGURATION SUPABASE SIMPLIFIÉE
# ===========================================

def get_database_config():
    """Récupère la configuration depuis .env"""
    # Essayer d'abord DATABASE_URL (format Supabase)
    database_url = os.getenv("DATABASE_URL")
    
    if database_url:
        # Format Supabase typique: postgresql://postgres:[password]@db.[project_ref].supabase.co:5432/postgres
        return {"connection_string": database_url}
    
    # Sinon, utiliser les variables individuelles
    return {
        "host": os.getenv("DB_HOST", "db.oxxuwhpaiqmqtuinbnym.supabase.co"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "database": os.getenv("DB_NAME", "postgres"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "bdaa12345bdaS1")
    }

# Configuration de la base de données
DB_CONFIG = get_database_config()

print("🔧 Configuration base de données:")
if "connection_string" in DB_CONFIG:
    # Masquer le mot de passe dans l'affichage
    safe_url = DB_CONFIG["connection_string"].replace(
        DB_CONFIG["connection_string"].split("@")[0].split(":")[2],
        "***"
    )
    print(f"   URL: {safe_url}")
else:
    print(f"   Host: {DB_CONFIG['host']}")
    print(f"   Database: {DB_CONFIG['database']}")
    print(f"   User: {DB_CONFIG['user']}")

# ===========================================
# GESTION DE LA BASE DE DONNÉES
# ===========================================

class DatabaseManager:
    def __init__(self):
        """Initialise la connexion à Supabase PostgreSQL"""
        try:
            if "connection_string" in DB_CONFIG:
                print(f"🔗 Connexion avec DATABASE_URL...")
                self.connection = psycopg2.connect(DB_CONFIG["connection_string"])
            else:
                print(f"🔗 Connexion à: {DB_CONFIG['host']}")
                self.connection = psycopg2.connect(**DB_CONFIG)
            
            self.connection.autocommit = False
            self.cursor = self.connection.cursor()
            print("✅ Connexion PostgreSQL établie")
        except psycopg2.OperationalError as e:
            print(f"❌ Erreur de connexion à la base de données: {e}")
            print("⚠️ Vérifiez:")
            print("   1. Que votre projet Supabase est actif")
            print("   2. Que les credentials sont corrects")
            print("   3. Que votre IP est autorisée dans Supabase (Settings -> Database)")
            raise
        except Exception as e:
            print(f"❌ Erreur inattendue: {e}")
            raise

    def execute_query(self, query: str, params: tuple = None, fetch: bool = False):
        """Exécute une requête SQL"""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            
            if fetch and self.cursor.description:
                columns = [desc[0] for desc in self.cursor.description]
                result = self.cursor.fetchall()
                return [dict(zip(columns, row)) for row in result]
            return True
        except Exception as e:
            print(f"❌ Erreur SQL: {e}")
            print(f"Query: {query[:200]}...")
            return []

    def get_dataframe(self, query: str, params: tuple = None) -> pd.DataFrame:
        """Récupère les données sous forme de DataFrame"""
        try:
            if params:
                df = pd.read_sql(query, self.connection, params=params)
            else:
                df = pd.read_sql(query, self.connection)
            return df
        except Exception as e:
            print(f"❌ Erreur DataFrame: {e}")
            return pd.DataFrame()

    def commit(self):
        """Valide les transactions"""
        self.connection.commit()

    def rollback(self):
        """Annule les transactions"""
        self.connection.rollback()

    def close(self):
        """Ferme la connexion"""
        self.cursor.close()
        self.connection.close()

# ===========================================
# TEST DE CONNEXION AMÉLIORÉ
# ===========================================

def test_connection() -> bool:
    """Teste la connexion à la base de données"""
    try:
        db = DatabaseManager()
        result = db.execute_query("SELECT version()", fetch=True)
        if result:
            print(f"✅ Connexion réussie: PostgreSQL {result[0]['version'][:50]}...")
        
        # Tester l'accès aux tables
        try:
            db.execute_query("SELECT 1 FROM pg_tables WHERE schemaname = 'public'", fetch=True)
            print("✅ Schéma public accessible")
        except:
            print("⚠️ Tables non créées - exécutez init_database()")
        
        db.close()
        return True
    except psycopg2.OperationalError as e:
        print(f"❌ Erreur de connexion: {e}")
        print("\n🔧 Conseils de dépannage Supabase:")
        print("1. Allez sur https://supabase.com/dashboard")
        print("2. Sélectionnez votre projet")
        print("3. Allez dans Settings -> Database")
        print("4. Vérifiez/ajoutez votre IP dans 'Connection Pooling'")
        print("5. Copiez le 'Connection String' dans votre .env")
        return False
    except Exception as e:
        print(f"❌ Erreur inattendue: {e}")
        return False

# ===========================================
# FONCTIONS D'INITIALISATION
# ===========================================

def init_database() -> bool:
    """Initialise la base de données"""
    print("🚀 Initialisation de la base de données...")
    
    if not test_connection():
        print("❌ Impossible de se connecter")
        return False
    
    db = DatabaseManager()
    
    try:
        # Créer les tables dans l'ordre logique
        print("📋 Création des tables...")
        
        # 1. Table des départements
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS departements (
                id SERIAL PRIMARY KEY,
                nom VARCHAR(100) NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("  ✅ Table 'departements' créée")
        
        # 2. Table des lieux d'examen
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS lieu_examen (
                id SERIAL PRIMARY KEY,
                nom VARCHAR(100) NOT NULL,
                type VARCHAR(50) DEFAULT 'Salle de classe',
                capacite INTEGER NOT NULL,
                batiment VARCHAR(50),
                equipement TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("  ✅ Table 'lieu_examen' créée")
        
        # 3. Table des utilisateurs
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                role VARCHAR(50) NOT NULL,
                nom VARCHAR(100),
                prenom VARCHAR(100),
                email VARCHAR(100),
                departement_id INTEGER REFERENCES departements(id),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                actif BOOLEAN DEFAULT TRUE
            )
        """)
        print("  ✅ Table 'users' créée")
        
        # 4. Table principale des examens
        db.execute_query("""
            CREATE TABLE IF NOT EXISTS examens (
                id SERIAL PRIMARY KEY,
                specialite VARCHAR(100),
                matiere VARCHAR(100),
                salle VARCHAR(100),
                date_heure TIMESTAMP NOT NULL,
                duree_minutes INTEGER DEFAULT 120,
                professeur VARCHAR(100),
                statut VARCHAR(50) DEFAULT 'planifié',
                emploi_temps_nom VARCHAR(255) DEFAULT 'Emploi du temps par défaut',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("  ✅ Table 'examens' créée")
        
        # Insérer les données initiales
        insert_initial_data(db)
        
        db.commit()
        print("🎉 Base de données initialisée avec succès!")
        return True
        
    except Exception as e:
        print(f"❌ Erreur d'initialisation: {e}")
        db.rollback()
        return False
    finally:
        db.close()

def insert_initial_data(db: DatabaseManager):
    """Insère les données initiales"""
    try:
        print("📥 Insertion des données initiales...")
        
        # Départements
        departements = ['Informatique', 'Mathématiques', 'Physique', 'Chimie', 'Biologie']
        for dept in departements:
            db.execute_query(
                "INSERT INTO departements (nom) VALUES (%s) ON CONFLICT (nom) DO NOTHING",
                (dept,)
            )
        print("  ✅ Départements insérés")
        
        # Utilisateur admin
        admin_password = hashlib.sha256("admin123".encode()).hexdigest()
        db.execute_query(
            """INSERT INTO users (username, password, role, nom, prenom, email, departement_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (username) DO NOTHING""",
            ("admin", admin_password, "Administrateur", "Admin", "System", "admin@univ.fr", 1)
        )
        
        # Autres utilisateurs de test
        test_users = [
            ("vicedoyen", "Vice-doyen", "Sophie", "Martin", "vice@univ.fr", None),
            ("chefinfo", "Chef de département", "Pierre", "Durand", "chef@univ.fr", 1),
            ("prof1", "Professeur", "Jean", "Dupont", "prof@univ.fr", 1),
            ("etud1", "Étudiant", "Marie", "Lefebvre", "etud@univ.fr", 1)
        ]
        
        for username, role, prenom, nom, email, dept_id in test_users:
            password_hash = hashlib.sha256("test123".encode()).hexdigest()
            db.execute_query(
                """INSERT INTO users (username, password, role, nom, prenom, email, departement_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (username) DO NOTHING""",
                (username, password_hash, role, nom, prenom, email, dept_id)
            )
        print("  ✅ Utilisateurs insérés")
        
        # Salles
        salles = [
            ('Amphithéâtre A', 'Amphithéâtre', 300, 'Bâtiment Principal', 'Vidéoprojecteur, Sonorisation'),
            ('Salle 101', 'Salle de classe', 50, 'Bâtiment B', 'Tableau blanc, Rétroprojecteur'),
            ('Labo Informatique 1', 'Laboratoire', 40, 'Bâtiment C', '25 PC, Switch réseau'),
            ('Salle de conférence', 'Salle de classe', 80, 'Bâtiment D', 'Vidéoconférence, Micro')
        ]
        
        for nom, type_salle, capacite, batiment, equipement in salles:
            db.execute_query(
                "INSERT INTO lieu_examen (nom, type, capacite, batiment, equipement) VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (nom, type_salle, capacite, batiment, equipement)
            )
        print("  ✅ Salles insérées")
        
        # Examens de test
        generate_sample_exams(db)
        
        print("✅ Données initiales insérées avec succès")
        
    except Exception as e:
        print(f"❌ Erreur insertion données: {e}")
        raise

# ... (le reste du code reste identique, mais assurez-vous d'avoir les fonctions nécessaires)

# ===========================================
# EXÉCUTION
# ===========================================

if __name__ == "__main__":
    print("=" * 50)
    print("🔧 Script d'initialisation Supabase - VERSION CORRIGÉE")
    print("=" * 50)
    
    # Créer un fichier .env exemple si non existant
    env_file = ".env"
    if not os.path.exists(env_file):
        print("📄 Création du fichier .env.example...")
        with open(".env.example", "w") as f:
            f.write("""# Configuration Supabase
DATABASE_URL=postgresql://postgres:[password]@db.[project_ref].supabase.co:5432/postgres

# OU variables individuelles
DB_HOST=db.oxxuwhpaiqmqtuinbnym.supabase.co
DB_PORT=5432
DB_NAME=postgres
DB_USER=postgres
DB_PASSWORD=votre_mot_de_passe

# Configuration application
SECRET_KEY=votre_secret_key
DEBUG=True
""")
        print("✅ Fichier .env.example créé. Copiez-le en .env et configurez vos credentials")
    
    if test_connection():
        print("\n📊 État de la base de données:")
        if init_database():
            print("\n🎉 Base de données prête! Vous pouvez maintenant exécuter l'application.")
        else:
            print("\n⚠️ Les tables existent peut-être déjà. Vérifiez avec test_connection()")
    else:
        print("\n❌ Impossible de se connecter à Supabase. Vérifiez votre configuration.")