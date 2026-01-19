import mysql.connector
from mysql.connector import Error
import sys

def create_database():
    """Script principal pour créer la base de données bdaax"""
    try:
        # Connexion sans spécifier de base de données
        connection = mysql.connector.connect(
            host="localhost",
            user="root",  # Modifier selon votre configuration
            password=""   # Modifier selon votre configuration
        )
        
        if connection.is_connected():
            cursor = connection.cursor()
            
            print("Connexion établie avec MySQL")
            
            # Créer la base de données
            cursor.execute("DROP DATABASE IF EXISTS bdaax")
            cursor.execute("CREATE DATABASE bdaax CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            cursor.execute("USE bdaax")
            print("Base de données 'bdaax' créée avec succès")
            
            # Tables avec contraintes
            tables = [
                """
                CREATE TABLE departements (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(100) NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE formations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(200) NOT NULL,
                    dept_id INT NOT NULL,
                    nb_modules INT DEFAULT 8,
                    FOREIGN KEY (dept_id) REFERENCES departements(id) ON DELETE CASCADE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE etudiants (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(100) NOT NULL,
                    prenom VARCHAR(100) NOT NULL,
                    formation_id INT NOT NULL,
                    promo YEAR NOT NULL,
                    email VARCHAR(200) UNIQUE,
                    FOREIGN KEY (formation_id) REFERENCES formations(id) ON DELETE CASCADE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE modules (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(200) NOT NULL,
                    credits INT DEFAULT 3,
                    formation_id INT NOT NULL,
                    pre_req_id INT NULL,
                    FOREIGN KEY (formation_id) REFERENCES formations(id) ON DELETE CASCADE,
                    FOREIGN KEY (pre_req_id) REFERENCES modules(id) ON DELETE SET NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE lieu_examen (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(100) NOT NULL,
                    capacite INT NOT NULL,
                    type VARCHAR(50) NOT NULL CHECK (type IN ('Amphi', 'Salle', 'Labo')),
                    batiment VARCHAR(100) NOT NULL,
                    disponible BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE professeurs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    nom VARCHAR(100) NOT NULL,
                    prenom VARCHAR(100) NOT NULL,
                    dept_id INT NOT NULL,
                    specialite VARCHAR(200),
                    email VARCHAR(200) UNIQUE,
                    telephone VARCHAR(20),
                    FOREIGN KEY (dept_id) REFERENCES departements(id) ON DELETE CASCADE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE inscriptions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    etudiant_id INT NOT NULL,
                    module_id INT NOT NULL,
                    note DECIMAL(4,2) NULL,
                    annee_scolaire YEAR NOT NULL,
                    FOREIGN KEY (etudiant_id) REFERENCES etudiants(id) ON DELETE CASCADE,
                    FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE,
                    UNIQUE KEY unique_inscription (etudiant_id, module_id, annee_scolaire),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE examens (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    module_id INT NOT NULL,
                    prof_id INT NOT NULL,
                    salle_id INT NOT NULL,
                    date_heure DATETIME NOT NULL,
                    duree_minutes INT NOT NULL CHECK (duree_minutes BETWEEN 60 AND 240),
                    statut VARCHAR(50) DEFAULT 'planifié' 
                        CHECK (statut IN ('planifié', 'validé_chef', 'validé_vice_doyen', 'annulé')),
                    FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE,
                    FOREIGN KEY (prof_id) REFERENCES professeurs(id) ON DELETE CASCADE,
                    FOREIGN KEY (salle_id) REFERENCES lieu_examen(id) ON DELETE CASCADE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE surveillance (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    examen_id INT NOT NULL,
                    prof_id INT NOT NULL,
                    role_surveillance VARCHAR(50) DEFAULT 'surveillant' 
                        CHECK (role_surveillance IN ('responsable', 'surveillant')),
                    FOREIGN KEY (examen_id) REFERENCES examens(id) ON DELETE CASCADE,
                    FOREIGN KEY (prof_id) REFERENCES professeurs(id) ON DELETE CASCADE,
                    UNIQUE KEY unique_surveillance (examen_id, prof_id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
                """
                CREATE TABLE validation_chef (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    examen_id INT NOT NULL,
                    dept_id INT NOT NULL,
                    valide_par INT NULL,
                    date_validation DATETIME NULL,
                    commentaire TEXT,
                    FOREIGN KEY (examen_id) REFERENCES examens(id) ON DELETE CASCADE,
                    FOREIGN KEY (dept_id) REFERENCES departements(id) ON DELETE CASCADE,
                    FOREIGN KEY (valide_par) REFERENCES professeurs(id) ON DELETE SET NULL,
                    UNIQUE KEY unique_validation (examen_id, dept_id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            ]
            
            for i, table_sql in enumerate(tables, 1):
                cursor.execute(table_sql)
                print(f"Table {i} créée avec succès")
            
            # Créer les index pour l'optimisation
            indexes = [
                "CREATE INDEX idx_examens_date ON examens(date_heure)",
                "CREATE INDEX idx_examens_statut ON examens(statut)",
                "CREATE INDEX idx_inscriptions_etudiant ON inscriptions(etudiant_id)",
                "CREATE INDEX idx_inscriptions_module ON inscriptions(module_id)",
                "CREATE INDEX idx_surveillance_prof ON surveillance(prof_id)",
                "CREATE INDEX idx_lieu_capacite ON lieu_examen(capacite, type)",
                "CREATE INDEX idx_prof_dept ON professeurs(dept_id)",
                "CREATE INDEX idx_modules_formation ON modules(formation_id)"
            ]
            
            for index_sql in indexes:
                cursor.execute(index_sql)
            
            print("Index créés avec succès")
            
            # Insérer des données d'exemple
            insert_sample_data(cursor, connection)
            
            connection.commit()
            print("Base de données 'bdaax' complètement initialisée avec données d'exemple")
            
    except Error as e:
        print(f"Erreur: {e}")
        sys.exit(1)
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()
            print("Connexion MySQL fermée")

def insert_sample_data(cursor, connection):
    """Insérer des données d'exemple dans les tables"""
    
    # Insertion des départements
    departements = [
        ('Informatique',),
        ('Mathématiques',),
        ('Physique',),
        ('Chimie',),
        ('Biologie',),
        ('Sciences de la Terre',),
        ('Ingénierie',)
    ]
    
    cursor.executemany("INSERT INTO departements (nom) VALUES (%s)", departements)
    print(f"{len(departements)} départements insérés")
    
    # Récupérer les IDs des départements
    cursor.execute("SELECT id, nom FROM departements")
    depts = cursor.fetchall()
    dept_dict = {dept[1]: dept[0] for dept in depts}
    
    # Insertion des formations
    formations = []
    formations_list = [
        ('Licence Informatique', 'Informatique', 8),
        ('Master Data Science', 'Informatique', 9),
        ('Licence Mathématiques', 'Mathématiques', 8),
        ('Master Mathématiques Appliquées', 'Mathématiques', 9),
        ('Licence Physique', 'Physique', 8),
        ('Master Physique Quantique', 'Physique', 9),
        ('Licence Chimie', 'Chimie', 8),
        ('Master Chimie Organique', 'Chimie', 9),
        ('Licence Biologie', 'Biologie', 8),
        ('Master Biologie Moléculaire', 'Biologie', 9),
    ]
    
    for nom, dept_nom, nb_modules in formations_list:
        formations.append((nom, dept_dict[dept_nom], nb_modules))
    
    cursor.executemany("INSERT INTO formations (nom, dept_id, nb_modules) VALUES (%s, %s, %s)", formations)
    print(f"{len(formations)} formations insérées")
    
    # Récupérer les IDs des formations
    cursor.execute("SELECT id, nom FROM formations")
    forms = cursor.fetchall()
    form_dict = {form[1]: form[0] for form in forms}
    
    # Insertion des étudiants (100 étudiants par formation)
    etudiants = []
    for formation_nom, formation_id in form_dict.items():
        for i in range(100):  # 100 étudiants par formation
            etudiants.append((
                f"Etudiant_{formation_nom}_{i+1}",
                f"Prenom_{i+1}",
                formation_id,
                2025,
                f"etudiant_{formation_nom}_{i+1}@univ.fr"
            ))
    
    cursor.executemany("""
        INSERT INTO etudiants (nom, prenom, formation_id, promo, email) 
        VALUES (%s, %s, %s, %s, %s)
    """, etudiants[:100])  # Limiter à 100 étudiants pour l'exemple
    print(f"100 étudiants insérés")
    
    # Insertion des modules
    modules_data = []
    modules_list = [
        ('Algorithmique', 4, 'Licence Informatique'),
        ('Base de données', 4, 'Licence Informatique'),
        ('Réseaux', 3, 'Licence Informatique'),
        ('IA', 4, 'Master Data Science'),
        ('Programmation', 3, 'Licence Informatique'),
        ('Analyse', 4, 'Licence Mathématiques'),
        ('Algèbre', 4, 'Licence Mathématiques'),
        ('Statistiques', 3, 'Master Mathématiques Appliquées'),
        ('Probabilités', 3, 'Master Mathématiques Appliquées'),
        ('Mécanique', 4, 'Licence Physique'),
        ('Électromagnétisme', 4, 'Licence Physique'),
        ('Optique', 3, 'Master Physique Quantique'),
        ('Thermodynamique', 3, 'Master Physique Quantique'),
        ('Chimie organique', 4, 'Licence Chimie'),
        ('Chimie analytique', 4, 'Licence Chimie'),
        ('Biochimie', 3, 'Master Chimie Organique'),
        ('Biologie cellulaire', 4, 'Licence Biologie'),
        ('Génétique', 4, 'Licence Biologie'),
        ('Écologie', 3, 'Master Biologie Moléculaire'),
    ]
    
    for nom, credits, formation_nom in modules_list:
        modules_data.append((nom, credits, form_dict[formation_nom], None))
    
    cursor.executemany("""
        INSERT INTO modules (nom, credits, formation_id, pre_req_id) 
        VALUES (%s, %s, %s, %s)
    """, modules_data)
    print(f"{len(modules_data)} modules insérés")
    
    # Récupérer les IDs des modules
    cursor.execute("SELECT id, nom FROM modules")
    mods = cursor.fetchall()
    mod_dict = {mod[1]: mod[0] for mod in mods}
    
    # Insertion des lieux d'examen
    lieux = [
        ('Amphi A', 300, 'Amphi', 'Bâtiment Principal'),
        ('Amphi B', 250, 'Amphi', 'Bâtiment Principal'),
        ('Amphi C', 200, 'Amphi', 'Bâtiment Sciences'),
        ('Salle Info 101', 80, 'Salle', 'Bâtiment Informatique'),
        ('Salle Info 102', 80, 'Salle', 'Bâtiment Informatique'),
        ('Labo Info 1', 40, 'Labo', 'Bâtiment Informatique'),
        ('Labo Info 2', 40, 'Labo', 'Bâtiment Informatique'),
        ('Salle Maths 201', 60, 'Salle', 'Bâtiment Mathématiques'),
        ('Salle Maths 202', 60, 'Salle', 'Bâtiment Mathématiques'),
        ('Salle Physique 301', 50, 'Salle', 'Bâtiment Physique'),
        ('Labo Physique 1', 30, 'Labo', 'Bâtiment Physique'),
        ('Salle Chimie 401', 40, 'Salle', 'Bâtiment Chimie'),
        ('Labo Chimie 1', 20, 'Labo', 'Bâtiment Chimie'),
        ('Salle Bio 501', 50, 'Salle', 'Bâtiment Biologie'),
        ('Labo Bio 1', 25, 'Labo', 'Bâtiment Biologie'),
    ]
    
    cursor.executemany("""
        INSERT INTO lieu_examen (nom, capacite, type, batiment) 
        VALUES (%s, %s, %s, %s)
    """, lieux)
    print(f"{len(lieux)} lieux d'examen insérés")
    
    # Récupérer les IDs des lieux
    cursor.execute("SELECT id, nom FROM lieu_examen")
    salles = cursor.fetchall()
    salle_dict = {salle[1]: salle[0] for salle in salles}
    
    # Insertion des professeurs
    profs = [
        ('Durand', 'Pierre', 'Informatique', 'Intelligence Artificielle'),
        ('Martin', 'Marie', 'Informatique', 'Base de données'),
        ('Leroy', 'Jean', 'Mathématiques', 'Analyse'),
        ('Petit', 'Sophie', 'Mathématiques', 'Algèbre'),
        ('Moreau', 'Luc', 'Physique', 'Mécanique'),
        ('Simon', 'Julie', 'Physique', 'Électromagnétisme'),
        ('Laurent', 'Paul', 'Chimie', 'Chimie organique'),
        ('Michel', 'Claire', 'Chimie', 'Chimie analytique'),
        ('Bernard', 'Antoine', 'Biologie', 'Biologie cellulaire'),
        ('Thomas', 'Elise', 'Biologie', 'Génétique'),
    ]
    
    profs_data = []
    for nom, prenom, dept_nom, specialite in profs:
        profs_data.append((nom, prenom, dept_dict[dept_nom], specialite))
    
    cursor.executemany("""
        INSERT INTO professeurs (nom, prenom, dept_id, specialite) 
        VALUES (%s, %s, %s, %s)
    """, profs_data)
    print(f"{len(profs_data)} professeurs insérés")
    
    # Récupérer les IDs des professeurs
    cursor.execute("SELECT id, nom FROM professeurs")
    teachers = cursor.fetchall()
    prof_dict = {teacher[1]: teacher[0] for teacher in teachers}
    
    # Insertion des inscriptions (chaque étudiant est inscrit à tous les modules de sa formation)
    inscriptions = []
    cursor.execute("SELECT id, formation_id FROM etudiants LIMIT 50")  # Limiter pour l'exemple
    students = cursor.fetchall()
    
    cursor.execute("SELECT id, formation_id FROM modules")
    all_modules = cursor.fetchall()
    
    for student_id, formation_id in students:
        for module_id, module_form_id in all_modules:
            if module_form_id == formation_id:
                inscriptions.append((student_id, module_id, 2025))
    
    cursor.executemany("""
        INSERT INTO inscriptions (etudiant_id, module_id, annee_scolaire) 
        VALUES (%s, %s, %s)
    """, inscriptions[:500])  # Limiter à 500 inscriptions
    print(f"{len(inscriptions[:500])} inscriptions créées")
    
    # Insertion d'examens d'exemple
    examens = []
    from datetime import datetime, timedelta
    
    base_date = datetime(2025, 1, 20, 8, 0, 0)
    
    for i, (module_nom, module_id) in enumerate(mod_dict.items()):
        # Trouver le département du module via la formation
        cursor.execute("""
            SELECT f.dept_id 
            FROM modules m 
            JOIN formations f ON m.formation_id = f.id 
            WHERE m.id = %s
        """, (module_id,))
        dept_id = cursor.fetchone()[0]
        
        # Trouver un professeur du même département
        cursor.execute("SELECT id FROM professeurs WHERE dept_id = %s LIMIT 1", (dept_id,))
        prof_result = cursor.fetchone()
        prof_id = prof_result[0] if prof_result else 1
        
        # Trouver une salle appropriée
        cursor.execute("""
            SELECT id FROM lieu_examen 
            WHERE type = 'Salle' 
            ORDER BY RAND() 
            LIMIT 1
        """)
        salle_result = cursor.fetchone()
        salle_id = salle_result[0] if salle_result else 1
        
        date_examen = base_date + timedelta(days=i//3, hours=(i%3)*3)
        
        examens.append((
            module_id,
            prof_id,
            salle_id,
            date_examen,
            120,
            'planifié'
        ))
    
    cursor.executemany("""
        INSERT INTO examens (module_id, prof_id, salle_id, date_heure, duree_minutes, statut) 
        VALUES (%s, %s, %s, %s, %s, %s)
    """, examens[:20])  # Limiter à 20 examens pour l'exemple
    print(f"{len(examens[:20])} examens planifiés")
    
    connection.commit()

if __name__ == "__main__":
    create_database()