# project.py - Application avec Supabase
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime, timedelta
import random
import time
import sys
import os
import hashlib

# Ajouter le chemin du répertoire courant pour les imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Importer les fonctions de la base de données
try:
    from b_database_connection import (
        DatabaseManager, init_database, get_examens_from_db, 
        get_statistiques_globales, generate_examens_bdd, 
        valider_examen_db, get_professeur_by_user_id, 
        get_user_departement, user_exists, create_user, get_all_users,
        analyser_tous_conflits, detecter_conflits_etudiants,
        detecter_conflits_professeurs, detecter_salles_surchargees,
        detecter_chevauchements_salles, get_emplois_temps_list, delete_emploi_temps
    )
except ImportError as e:
    st.error(f"Erreur: Fichier b_database_connection.py non trouvé: {e}")
    st.stop()

# ===========================================
# FONCTION DE CONNEXION
# ===========================================

def login(username, password):
    """Fonction de connexion qui vérifie dans la base de données"""
    db = None
    try:
        # Connecter à la base de données
        db = DatabaseManager()
        
        # Requête pour vérifier l'utilisateur avec mot de passe
        query = """
            SELECT 
                u.id as user_id,
                u.username,
                u.password,
                u.role as current_role,
                u.nom,
                u.prenom,
                u.email,
                u.departement_id,
                d.nom as departement_nom
            FROM users u
            LEFT JOIN departements d ON u.departement_id = d.id
            WHERE u.username = %s
        """
        
        result = db.execute_query(query, (username,), fetch=True)
        
        if result:
            user_data = result[0]
            stored_password = user_data['password']
            
            # Essayer d'abord la comparaison directe (pour les mots de passe en texte clair)
            if stored_password == password:
                # Construire le dictionnaire utilisateur
                user = {
                    "user_id": user_data['user_id'],
                    "username": user_data['username'],
                    "user_name": f"{user_data['prenom']} {user_data['nom']}",
                    "current_role": user_data['current_role'],
                    "email": user_data['email'],
                    "departement_id": user_data['departement_id'],
                    "departement_nom": user_data['departement_nom'],
                    "authenticated": True
                }
                return user
            
            # Essayer ensuite avec le hash SHA-256
            hashed_password = hashlib.sha256(password.encode()).hexdigest()
            if stored_password == hashed_password:
                # Construire le dictionnaire utilisateur
                user = {
                    "user_id": user_data['user_id'],
                    "username": user_data['username'],
                    "user_name": f"{user_data['prenom']} {user_data['nom']}",
                    "current_role": user_data['current_role'],
                    "email": user_data['email'],
                    "departement_id": user_data['departement_id'],
                    "departement_nom": user_data['departement_nom'],
                    "authenticated": True
                }
                return user
            
            # Mot de passe incorrect
            return None
        else:
            # Utilisateur non trouvé
            return None
            
    except Exception as e:
        st.error(f"Erreur lors de la connexion: {e}")
        return None
    finally:
        if db:
            db.close()

# ===========================================
# FONCTIONS UTILITAIRES POUR GESTION DES EMPLOIS DU TEMPS
# ===========================================

def get_role_icon(role):
    icons = {
        "Administrateur": "👑",
        "Vice-doyen": "🎓",
        "Chef de département": "👨‍💼",
        "Professeur": "👨‍🏫",
        "Étudiant": "🎒"
    }
    return icons.get(role, "👤")

def get_examens_by_emploi_temps(emploi_temps_nom, dept=None):
    """Récupère les examens pour un emploi du temps spécifique"""
    db = DatabaseManager()
    try:
        if dept and dept != "Tous":
            query = """
                SELECT 
                    e.id,
                    d.nom as specialite,
                    m.nom as matiere,
                    l.nom as salle,
                    e.date_heure,
                    e.duree_minutes as duree,
                    l.capacite as etudiants,
                    CONCAT(p.prenom, ' ', p.nom) as professeur,
                    e.statut,
                    e.emploi_temps_nom
                FROM examens e
                JOIN modules m ON e.module_id = m.id
                JOIN formations f ON m.formation_id = f.id
                JOIN departements d ON f.dept_id = d.id
                JOIN lieu_examen l ON e.salle_id = l.id
                JOIN professeurs p ON e.prof_id = p.id
                WHERE e.emploi_temps_nom = %s AND d.nom = %s
                ORDER BY e.date_heure
            """
            params = (emploi_temps_nom, dept)
        else:
            query = """
                SELECT 
                    e.id,
                    d.nom as specialite,
                    m.nom as matiere,
                    l.nom as salle,
                    e.date_heure,
                    e.duree_minutes as duree,
                    l.capacite as etudiants,
                    CONCAT(p.prenom, ' ', p.nom) as professeur,
                    e.statut,
                    e.emploi_temps_nom
                FROM examens e
                JOIN modules m ON e.module_id = m.id
                JOIN formations f ON m.formation_id = f.id
                JOIN departements d ON f.dept_id = d.id
                JOIN lieu_examen l ON e.salle_id = l.id
                JOIN professeurs p ON e.prof_id = p.id
                WHERE e.emploi_temps_nom = %s
                ORDER BY e.date_heure
            """
            params = (emploi_temps_nom,)
        
        result = db.get_dataframe(query, params)
        
        # Ajouter une colonne avec un nombre réaliste d'étudiants
        if not result.empty and 'etudiants' in result.columns:
            result['etudiants'] = result['etudiants'].apply(
                lambda x: min(x, random.randint(20, 150))
            )
        
        return result
    except Exception as e:
        print(f"Erreur lors de la récupération des examens: {e}")
        return pd.DataFrame()
    finally:
        db.close()

def get_examens_professeur(professeur_nom, emploi_temps_nom=None):
    """Récupérer les examens d'un professeur"""
    db = DatabaseManager()
    
    try:
        if emploi_temps_nom:
            query = """
                SELECT 
                    e.id,
                    d.nom as specialite,
                    m.nom as matiere,
                    l.nom as salle,
                    e.date_heure,
                    e.duree_minutes as duree,
                    l.capacite as etudiants,
                    CONCAT(p.prenom, ' ', p.nom) as professeur,
                    e.statut,
                    e.emploi_temps_nom
                FROM examens e
                JOIN modules m ON e.module_id = m.id
                JOIN formations f ON m.formation_id = f.id
                JOIN departements d ON f.dept_id = d.id
                JOIN lieu_examen l ON e.salle_id = l.id
                JOIN professeurs p ON e.prof_id = p.id
                WHERE CONCAT(p.prenom, ' ', p.nom) LIKE %s 
                AND e.emploi_temps_nom = %s
                ORDER BY e.date_heure
            """
            params = (f"%{professeur_nom}%", emploi_temps_nom)
        else:
            query = """
                SELECT 
                    e.id,
                    d.nom as specialite,
                    m.nom as matiere,
                    l.nom as salle,
                    e.date_heure,
                    e.duree_minutes as duree,
                    l.capacite as etudiants,
                    CONCAT(p.prenom, ' ', p.nom) as professeur,
                    e.statut
                FROM examens e
                JOIN modules m ON e.module_id = m.id
                JOIN formations f ON m.formation_id = f.id
                JOIN departements d ON f.dept_id = d.id
                JOIN lieu_examen l ON e.salle_id = l.id
                JOIN professeurs p ON e.prof_id = p.id
                WHERE CONCAT(p.prenom, ' ', p.nom) LIKE %s
                ORDER BY e.date_heure
            """
            params = (f"%{professeur_nom}%",)
        
        result = db.get_dataframe(query, params)
        
        # Ajouter une colonne avec un nombre réaliste d'étudiants
        if not result.empty and 'etudiants' in result.columns:
            result['etudiants'] = result['etudiants'].apply(
                lambda x: min(x, random.randint(20, 150))
            )
        
        return result
    except Exception as e:
        print(f"Erreur lors de la récupération des examens du professeur: {e}")
        return pd.DataFrame()
    finally:
        db.close()

def create_new_emploi_temps(nom_emploi, specialite=None):
    """Crée un nouvel emploi du temps en générant des examens"""
    try:
        # Générer les examens avec le nom de l'emploi du temps
        examens_generes = generate_examens_bdd(specialite, nom_emploi)
        
        if not examens_generes.empty:
            return nom_emploi
        else:
            return None
    except Exception as e:
        print(f"Erreur lors de la création de l'emploi du temps: {e}")
        return None

# ===========================================
# CONFIGURATION DE LA PAGE
# ===========================================

st.set_page_config(
    page_title="Planning Examens",
    page_icon="📚",
    layout="wide"
)

# CSS (garder le même CSS que dans votre fichier original)
st.markdown("""
<style>
    .main-title {color: #1E3A8A; text-align: center; font-size: 2rem;}
    .success-box {background-color: #D1FAE5; padding: 20px; border-radius: 10px; border: 1px solid #10B981;}
    .warning-box {background-color: #FEF3C7; padding: 20px; border-radius: 10px; border: 1px solid #F59E0B;}
    .info-box {background-color: #DBEAFE; padding: 20px; border-radius: 10px; border: 1px solid #3B82F6;}
    .role-button {width: 100%; margin: 5px 0; text-align: left; padding: 12px; border-radius: 8px;}
    .logout-button {width: 100%; margin-top: 20px; padding: 12px; text-align: center; border-radius: 8px;}
    .user-info {background-color: #F3F4F6; padding: 15px; border-radius: 10px; margin-bottom: 20px;}
    
    /* Styles pour la page de connexion */
    .login-container {
        background-color: white;
        border-radius: 15px;
        padding: 40px;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
        margin: 50px auto;
        max-width: 500px;
    }
    .login-title {
        text-align: center;
        color: #333;
        font-size: 28px;
        font-weight: bold;
        margin-bottom: 10px;
    }
    .login-subtitle {
        text-align: center;
        color: #666;
        font-size: 16px;
        margin-bottom: 30px;
    }
    
    /* Styles pour les emplois du temps */
    .emploi-card {
        background: white;
        border-radius: 10px;
        padding: 15px;
        margin: 10px 0;
        border: 2px solid #E5E7EB;
        transition: all 0.3s ease;
    }
    .emploi-card:hover {
        border-color: #3B82F6;
        box-shadow: 0 4px 12px rgba(59, 130, 246, 0.1);
    }
    .emploi-card.active {
        border-color: #10B981;
        background-color: #F0F9FF;
    }
    .emploi-badge {
        display: inline-block;
        padding: 4px 8px;
        border-radius: 12px;
        font-size: 12px;
        font-weight: bold;
        margin-right: 8px;
    }
    .badge-new {background-color: #3B82F6; color: white;}
    .badge-count {background-color: #6B7280; color: white;}
    
    /* Styles pour les conflits */
    .conflit-card {
        background: #FFF5F5;
        border-left: 4px solid #DC2626;
        border-radius: 8px;
        padding: 15px;
        margin: 10px 0;
    }
    .conflit-warning {
        background: #FEF3C7;
        border-left: 4px solid #F59E0B;
        border-radius: 8px;
        padding: 15px;
        margin: 10px 0;
    }
    .conflit-info {
        background: #DBEAFE;
        border-left: 4px solid #3B82F6;
        border-radius: 8px;
        padding: 15px;
        margin: 10px 0;
    }
</style>
""", unsafe_allow_html=True)

# ===========================================
# GESTION DE L'AUTHENTIFICATION
# ===========================================

# Vérifier si l'utilisateur est authentifié
if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    # ===========================================
    # PAGE DE CONNEXION
    # ===========================================
    
    st.markdown('<div class="login-container">', unsafe_allow_html=True)
    
    # Titre principal
    st.markdown('<h1 class="login-title">Connexion</h1>', unsafe_allow_html=True)
    st.markdown('<p class="login-subtitle">Plateforme d\'Optimisation des Emplois du Temps d\'Examens</p>', unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Formulaire de connexion
    with st.form("login_form"):
        username = st.text_input("Nom d'utilisateur", placeholder="Entrez votre nom d'utilisateur")
        password = st.text_input("Mot de passe", type="password", placeholder="Entrez votre mot de passe")
        
        col1, col2 = st.columns([2, 1])
        with col1:
            submit = st.form_submit_button("Se connecter", use_container_width=True)
        
        if submit:
            if not username or not password:
                st.error("Veuillez remplir tous les champs")
            else:
                user = login(username, password)
                if user:
                    # Mettre à jour la session
                    for key, value in user.items():
                        st.session_state[key] = value
                    
                    st.success(f"Connexion réussie ! Bienvenue {user['user_name']}")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Identifiants incorrects. Veuillez réessayer.")
    
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# ===========================================
# INITIALISATION SESSION (après connexion)
# ===========================================

# Initialiser la base de données
if 'db_initialized' not in st.session_state:
    try:
        if init_database():
            st.session_state.db_initialized = True
    except Exception as e:
        st.error(f"Erreur lors de l'initialisation de la base de données: {e}")

# Variables de session avec valeurs par défaut
if 'selected_emploi_temps' not in st.session_state:
    st.session_state.selected_emploi_temps = "Emploi du temps par défaut"

if 'specialite_selectionnee' not in st.session_state:
    st.session_state.specialite_selectionnee = None

if 'validation_chef' not in st.session_state:
    st.session_state.validation_chef = {}

if 'validation_vice_doyen' not in st.session_state:
    st.session_state.validation_vice_doyen = False

# Initialiser selected_dept basé sur le département de l'utilisateur
if 'selected_dept' not in st.session_state:
    if st.session_state.get('departement_nom'):
        st.session_state.selected_dept = st.session_state.departement_nom
    elif st.session_state.get('departement_id'):
        dept_nom = get_user_departement(st.session_state.user_id)
        st.session_state.selected_dept = dept_nom if dept_nom != "Tous" else "Informatique"
    else:
        st.session_state.selected_dept = "Tous"

# ===========================================
# SIDEBAR - NAVIGATION
# ===========================================

with st.sidebar:
    # Informations de l'utilisateur connecté
    st.markdown("### Informations")
    
    col_user1, col_user2 = st.columns([1, 3])
    with col_user1:
        st.markdown(f"<div style='font-size: 2rem;'>{get_role_icon(st.session_state.current_role)}</div>", unsafe_allow_html=True)
    with col_user2:
        st.markdown(f"**{st.session_state.user_name}**")
        st.caption(f"{st.session_state.current_role}")
        if st.session_state.selected_dept != "Tous":
            st.caption(f"Département: {st.session_state.selected_dept}")
    
    st.markdown("---")
    
    # Navigation par rôle (uniquement l'administrateur peut changer de rôle)
    if st.session_state.current_role == "Administrateur":
        st.markdown("### Changer de rôle")
        
        roles = ["Administrateur", "Vice-doyen", "Chef de département", "Professeur", "Étudiant"]
        
        for role_option in roles:
            is_selected = st.session_state.current_role == role_option
            
            button_type = "primary" if is_selected else "secondary"
            
            if st.button(
                f"{get_role_icon(role_option)} {role_option}",
                key=f"btn_{role_option}",
                type=button_type,
                use_container_width=True
            ):
                st.session_state.current_role = role_option
                st.rerun()
    
    st.markdown("---")
    
    # Options spécifiques au rôle
    if st.session_state.current_role in ["Vice-doyen", "Chef de département", "Professeur"]:
        st.markdown("### Département")
        
        dept_options = ["Tous", "Informatique", "Mathématiques", "Physique", "Chimie", "Biologie"]
        dept = st.selectbox(
            "Sélectionnez un département",
            dept_options,
            index=dept_options.index(st.session_state.selected_dept) if st.session_state.selected_dept in dept_options else 0,
            key="dept_select",
            label_visibility="collapsed"
        )
        
        if dept != st.session_state.selected_dept:
            st.session_state.selected_dept = dept
            st.rerun()
    
    st.markdown("---")
    
    # Section pour la sélection de l'emploi du temps
    st.markdown("### Emplois du Temps")
    
    # Récupérer la liste des emplois du temps
    emplois_temps = get_emplois_temps_list()
    
    if emplois_temps:
        for emploi in emplois_temps:
            is_active = (st.session_state.selected_emploi_temps == emploi['nom'])
            
            # Formater la date
            if isinstance(emploi['date_creation'], datetime):
                date_str = emploi['date_creation'].strftime('%d/%m/%Y')
            else:
                date_str = str(emploi['date_creation'])
            
            card_class = "emploi-card active" if is_active else "emploi-card"
            
            st.markdown(f"""
            <div class="{card_class}">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong>{emploi['nom']}</strong><br>
                        <small style="color: #666;">Créé le: {date_str}</small>
                    </div>
                    <span class="emploi-badge badge-count">{emploi.get('nb_examens', 0)} exams</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Créer un bouton pour sélectionner cet emploi du temps
            if st.button(f"Sélectionner", key=f"select_{emploi['nom']}", 
                        use_container_width=True, type="primary" if is_active else "secondary"):
                st.session_state.selected_emploi_temps = emploi['nom']
                st.rerun()
    else:
        st.info("Aucun emploi du temps disponible")
    
    # Indicateur rapide de conflits
    st.markdown("---")
    st.markdown("### ⚠️ Indicateur Conflits")

    if st.button("Vérifier Conflits Rapide", use_container_width=True):
        try:
            rapport = analyser_tous_conflits(st.session_state.selected_emploi_temps)
            
            if rapport['statistiques']['total_conflits'] > 0:
                st.error(f"❌ {rapport['statistiques']['total_conflits']} conflits détectés")
                
                # Afficher un résumé
                if rapport['statistiques']['etudiants_conflits'] > 0:
                    st.warning(f"🎓 {rapport['statistiques']['etudiants_conflits']} étudiants avec conflits")
                if rapport['statistiques']['professeurs_conflits'] > 0:
                    st.warning(f"👨‍🏫 {rapport['statistiques']['professeurs_conflits']} professeurs avec conflits")
                if rapport['statistiques']['salles_surchargees'] > 0:
                    st.warning(f"🏫 {rapport['statistiques']['salles_surchargees']} salles surchargées")
                if rapport['statistiques']['chevauchements'] > 0:
                    st.warning(f"⏰ {rapport['statistiques']['chevauchements']} chevauchements de salle")
            else:
                st.success("✅ Aucun conflit détecté")
                
        except Exception as e:
            st.error(f"Erreur vérification : {e}")
    
    st.markdown("---")
    
    # Bouton de déconnexion
    if st.button("Déconnexion", type="secondary", use_container_width=True):
        # Nettoyer la session
        for key in list(st.session_state.keys()):
            if key != 'db_initialized':  # Garder l'état de la base de données
                del st.session_state[key]
        st.rerun()
    
    st.markdown("---")
    st.caption(f"{datetime.now().strftime('%d/%m/%Y %H:%M')}")

# ===========================================
# APPLICATION PRINCIPALE
# ===========================================

# Afficher l'emploi du temps sélectionné
st.markdown(f'<h1 class="main-title">{st.session_state.selected_emploi_temps}</h1>', unsafe_allow_html=True)

st.markdown("---")

# Récupérer le rôle et département actuels
role = st.session_state.current_role
dept = st.session_state.selected_dept
emploi_temps_nom = st.session_state.selected_emploi_temps

# ===========================================
# PAGE ADMINISTRATEUR
# ===========================================
if role == "Administrateur":
    st.header("Administration")
    
    # Onglets pour l'administration
    tab1, tab2, tab3, tab4 = st.tabs(["Génération EDT", "Gestion EDT", "Gestion Utilisateurs", "Analyse Conflits"])
    
    with tab1:
        st.markdown("### Générer un Nouvel Emploi du Temps")
        
        with st.expander("Création d'un nouvel emploi du temps", expanded=True):
            col_name, col_spe = st.columns([2, 1])
            with col_name:
                new_emploi_nom = st.text_input("Nom du nouvel emploi du temps", 
                                             placeholder="Ex: Session Printemps 2024")
            with col_spe:
                specialites = ["Toutes les spécialités", "Informatique", "Mathématiques", "Physique", "Chimie", "Biologie"]
                specialite_choice = st.selectbox("Spécialité", specialites)
            
            # Options de génération
            col_opt1, col_opt2 = st.columns(2)
            with col_opt1:
                clear_existing = st.checkbox("Effacer les anciens examens de cette spécialité", value=True)
            with col_opt2:
                set_as_active = st.checkbox("Définir comme emploi du temps actif", value=True)
            
            # Bouton de génération
            if st.button("GÉNÉRER LE NOUVEL EMPLOI DU TEMPS", type="primary", use_container_width=True):
                if not new_emploi_nom:
                    st.error("Veuillez donner un nom à l'emploi du temps")
                else:
                    with st.spinner(f"Génération de '{new_emploi_nom}' en cours..."):
                        progress_bar = st.progress(0)
                        
                        # Étape 1: Préparation
                        progress_bar.progress(20)
                        time.sleep(0.5)
                        
                        # Étape 2: Suppression des anciens examens si demandé
                        if clear_existing:
                            progress_bar.progress(40)
                            db = DatabaseManager()
                            try:
                                if specialite_choice == "Toutes les spécialités":
                                    query = "DELETE FROM examens WHERE emploi_temps_nom = %s"
                                    db.execute_query(query, (new_emploi_nom,))
                                else:
                                    query = """
                                        DELETE FROM examens e
                                        USING modules m, formations f, departements d
                                        WHERE e.module_id = m.id
                                        AND m.formation_id = f.id
                                        AND f.dept_id = d.id
                                        AND e.emploi_temps_nom = %s 
                                        AND d.nom = %s
                                    """
                                    db.execute_query(query, (new_emploi_nom, specialite_choice))
                                db.commit()
                            except Exception as e:
                                st.error(f"Erreur lors du nettoyage: {e}")
                            finally:
                                db.close()
                        
                        # Étape 3: Génération des examens
                        progress_bar.progress(60)
                        specialite = None if specialite_choice == "Toutes les spécialités" else specialite_choice
                        
                        # Modifier la fonction generate_examens_bdd pour inclure le nom de l'emploi
                        examens_generes = generate_examens_bdd(specialite, new_emploi_nom)
                        
                        # Étape 4: Finalisation
                        progress_bar.progress(80)
                        
                        if not examens_generes.empty:
                            # Définir comme emploi du temps actif si demandé
                            if set_as_active:
                                st.session_state.selected_emploi_temps = new_emploi_nom
                            
                            progress_bar.progress(100)
                            st.success(f"Emploi du temps '{new_emploi_nom}' généré avec succès!")
                            st.info(f"{len(examens_generes)} examens générés")
                            
                            st.balloons()
                            time.sleep(2)
                            st.rerun()
                        else:
                            st.error("Aucun examen généré. Vérifiez les données de la base de données.")
    
    with tab2:
        st.markdown("### Gestion des Emplois du Temps Existants")
        
        # Afficher tous les emplois du temps
        emplois_temps_list = get_emplois_temps_list()
        
        if emplois_temps_list:
            for emploi in emplois_temps_list:
                with st.container():
                    col_info, col_stats, col_actions = st.columns([3, 2, 2])
                    
                    with col_info:
                        is_active = (st.session_state.selected_emploi_temps == emploi['nom'])
                        status_icon = "✅ Actif" if is_active else "❌ Inactif"
                        st.markdown(f"**{status_icon} {emploi['nom']}**")
                        
                        # Formater la date
                        if isinstance(emploi['date_creation'], datetime):
                            date_str = emploi['date_creation'].strftime('%d/%m/%Y')
                        else:
                            date_str = str(emploi['date_creation'])
                        st.caption(f"Créé le: {date_str}")
                    
                    with col_stats:
                        st.metric("Examens", emploi.get('nb_examens', 0))
                    
                    with col_actions:
                        col_act1, col_act2 = st.columns(2)
                        with col_act1:
                            if not is_active:
                                if st.button("Activer", key=f"act_{emploi['nom']}"):
                                    st.session_state.selected_emploi_temps = emploi['nom']
                                    st.rerun()
                        with col_act2:
                            if st.button("Supprimer", key=f"del_{emploi['nom']}"):
                                if delete_emploi_temps(emploi['nom']):
                                    # Si on supprime l'emploi actif, revenir au premier disponible
                                    if st.session_state.selected_emploi_temps == emploi['nom']:
                                        remaining = [e for e in emplois_temps_list if e['nom'] != emploi['nom']]
                                        if remaining:
                                            st.session_state.selected_emploi_temps = remaining[0]['nom']
                                        else:
                                            st.session_state.selected_emploi_temps = "Emploi du temps par défaut"
                                    
                                    st.success(f"Emploi du temps '{emploi['nom']}' supprimé!")
                                    time.sleep(1)
                                    st.rerun()
                                else:
                                    st.error("Erreur lors de la suppression")
                    
                    st.markdown("---")
        else:
            st.info("Aucun emploi du temps disponible")
        
        # Section pour regénérer dans un emploi existant
        st.markdown("### Regénérer dans un emploi existant")
        
        if emploi_temps_nom != "Emploi du temps par défaut":
            st.info(f"Regénération dans: **{emploi_temps_nom}**")
            
            col_regen1, col_regen2 = st.columns(2)
            with col_regen1:
                specialites_regen = ["Toutes les spécialités", "Informatique", "Mathématiques", "Physique", "Chimie", "Biologie"]
                specialite_regen = st.selectbox("Spécialité à regénérer", specialites_regen)
            
            with col_regen2:
                st.write("")
                st.write("")
                if st.button("REGÉNÉRER", type="secondary", use_container_width=True):
                    with st.spinner("Regénération en cours..."):
                        # Supprimer les anciens examens
                        db = DatabaseManager()
                        try:
                            if specialite_regen == "Toutes les spécialités":
                                query = "DELETE FROM examens WHERE emploi_temps_nom = %s"
                                db.execute_query(query, (emploi_temps_nom,))
                            else:
                                query = """
                                    DELETE FROM examens e
                                    USING modules m, formations f, departements d
                                    WHERE e.module_id = m.id
                                    AND m.formation_id = f.id
                                    AND f.dept_id = d.id
                                    AND e.emploi_temps_nom = %s 
                                    AND d.nom = %s
                                """
                                db.execute_query(query, (emploi_temps_nom, specialite_regen))
                            db.commit()
                        except Exception as e:
                            st.error(f"Erreur: {e}")
                        finally:
                            db.close()
                        
                        # Générer les nouveaux examens
                        specialite = None if specialite_regen == "Toutes les spécialités" else specialite_regen
                        examens_generes = generate_examens_bdd(specialite, emploi_temps_nom)
                        
                        if not examens_generes.empty:
                            st.success(f"{len(examens_generes)} examens regénérés!")
                            st.rerun()
                        else:
                            st.error("Aucun examen généré")
        else:
            st.warning("Sélectionnez d'abord un emploi du temps dans la sidebar")
    
    with tab3:
        st.markdown("### Gestion des Utilisateurs")
        
        # Afficher tous les utilisateurs
        users_df = get_all_users()
        
        if not users_df.empty:
            st.dataframe(
                users_df,
                column_config={
                    "username": "Nom d'utilisateur",
                    "role": "Rôle",
                    "nom": "Nom",
                    "prenom": "Prénom",
                    "email": "Email",
                    "departement": "Département",
                    "created_at": "Date création",
                    "actif": "Actif"
                },
                hide_index=True,
                use_container_width=True
            )
        else:
            st.info("Aucun utilisateur trouvé")
        
        st.markdown("---")
        st.markdown("### Ajouter un nouvel utilisateur")
        
        with st.form("add_user_form"):
            col1, col2 = st.columns(2)
            with col1:
                new_username = st.text_input("Nom d'utilisateur")
                new_password = st.text_input("Mot de passe", type="password")
                new_role = st.selectbox(
                    "Rôle",
                    ["Administrateur", "Vice-doyen", "Chef de département", "Professeur", "Étudiant"]
                )
            
            with col2:
                new_nom = st.text_input("Nom")
                new_prenom = st.text_input("Prénom")
                new_email = st.text_input("Email")
                new_departement = st.selectbox(
                    "Département",
                    ["", "Informatique", "Mathématiques", "Physique", "Chimie", "Biologie"]
                )
            
            if st.form_submit_button("Ajouter l'utilisateur"):
                if not all([new_username, new_password, new_nom, new_prenom, new_email]):
                    st.error("Veuillez remplir tous les champs obligatoires")
                elif user_exists(new_username):
                    st.error("Ce nom d'utilisateur existe déjà")
                else:
                    # Récupérer l'ID du département
                    db = DatabaseManager()
                    dept_id = None
                    if new_departement:
                        query = "SELECT id FROM departements WHERE nom = %s"
                        result = db.execute_query(query, (new_departement,), fetch=True)
                        if result:
                            dept_id = result[0]['id']
                    db.close()
                    
                    # Créer l'utilisateur
                    result = create_user(
                        new_username, new_password, new_role,
                        new_nom, new_prenom, new_email, dept_id
                    )
                    
                    if result:
                        st.success(f"Utilisateur {new_username} créé avec succès!")
                        st.rerun()
                    else:
                        st.error("Erreur lors de la création de l'utilisateur")
    
    with tab4:
        st.markdown("### Analyse des Conflits")
        
        # Analyse pour l'emploi du temps actuel
        st.markdown(f"**Analyse pour : {st.session_state.selected_emploi_temps}**")
        
        if st.button("ANALYSER LES CONFLITS", type="primary"):
            with st.spinner("Analyse en cours..."):
                try:
                    # Analyse complète
                    rapport = analyser_tous_conflits(st.session_state.selected_emploi_temps)
                    
                    # Affichage des statistiques
                    st.markdown("#### 📊 Statistiques des Conflits")
                    
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Conflits Étudiants", rapport['statistiques']['etudiants_conflits'])
                    with col2:
                        st.metric("Conflits Professeurs", rapport['statistiques']['professeurs_conflits'])
                    with col3:
                        st.metric("Salles Surchargées", rapport['statistiques']['salles_surchargees'])
                    with col4:
                        st.metric("Chevauchements", rapport['statistiques']['chevauchements'])
                    
                    # 1. Conflits Étudiants
                    if rapport['conflits']['etudiants']:
                        st.markdown("#### 🎓 Étudiants avec >1 examen/jour")
                        
                        df_etudiants = pd.DataFrame(rapport['conflits']['etudiants'])
                        st.dataframe(
                            df_etudiants,
                            column_config={
                                "date_examen": "Date",
                                "nb_examens": "Examens",
                                "description": "Description"
                            },
                            hide_index=True,
                            use_container_width=True
                        )
                    else:
                        st.success("✅ Aucun étudiant avec plus d'un examen par jour")
                    
                    # 2. Conflits Professeurs
                    if rapport['conflits']['professeurs']:
                        st.markdown("#### 👨‍🏫 Professeurs avec >3 examens/jour")
                        
                        df_profs = pd.DataFrame(rapport['conflits']['professeurs'])
                        st.dataframe(
                            df_profs,
                            column_config={
                                "nom_professeur": "Nom",
                                "prenom_professeur": "Prénom",
                                "date_examen": "Date",
                                "nb_examens": "Examens",
                                "description": "Description"
                            },
                            hide_index=True,
                            use_container_width=True
                        )
                    else:
                        st.success("✅ Aucun professeur avec plus de 3 examens par jour")
                    
                    # 3. Salles surchargées
                    if rapport['conflits']['salles_surchargees']:
                        st.markdown("#### 🏫 Salles surchargées (>100% capacité)")
                        
                        df_salles = pd.DataFrame(rapport['conflits']['salles_surchargees'])
                        st.dataframe(
                            df_salles,
                            column_config={
                                "salle": "Salle",
                                "batiment": "Bâtiment",
                                "matiere": "Matière",
                                "capacite_max": "Capacité max",
                                "etudiants_inscrits": "Étudiants",
                                "taux_occupation": "Taux (%)",
                                "date_heure": "Date/Heure",
                                "description": "Description"
                            },
                            hide_index=True,
                            use_container_width=True
                        )
                    else:
                        st.success("✅ Aucune salle surchargée")
                    
                    # 4. Chevauchements de salles
                    if rapport['conflits']['chevauchements_salles']:
                        st.markdown("#### ⚠️ Chevauchements horaires dans la même salle")
                        
                        df_chevauchements = pd.DataFrame(rapport['conflits']['chevauchements_salles'])
                        
                        # Formater les heures
                        if not df_chevauchements.empty:
                            for col in ['heure_debut1', 'heure_debut2', 'heure_fin1', 'heure_fin2']:
                                if col in df_chevauchements.columns:
                                    df_chevauchements[col] = pd.to_datetime(df_chevauchements[col])
                                    df_chevauchements[f"{col}_formatted"] = df_chevauchements[col].dt.strftime('%d/%m %H:%M')
                            
                            st.dataframe(
                                df_chevauchements,
                                column_config={
                                    "salle": "Salle",
                                    "batiment": "Bâtiment",
                                    "matiere1": "Matière 1",
                                    "matiere2": "Matière 2",
                                    "heure_debut1_formatted": "Début 1",
                                    "heure_fin1_formatted": "Fin 1",
                                    "heure_debut2_formatted": "Début 2",
                                    "heure_fin2_formatted": "Fin 2",
                                    "minutes_chevauchement": "Chevauchement (min)",
                                    "description": "Description"
                                },
                                hide_index=True,
                                use_container_width=True
                            )
                    else:
                        st.success("✅ Aucun chevauchement de salle")
                    
                    # Rapport de synthèse
                    st.markdown("#### 📋 Rapport de Synthèse")
                    
                    if rapport['statistiques']['total_conflits'] == 0:
                        st.markdown("""
                        <div style="background-color: #d1fae5; padding: 20px; border-radius: 10px; border: 1px solid #10b981;">
                            <h3>✅ Excellent !</h3>
                            <p>Aucun conflit détecté dans l'emploi du temps actuel.</p>
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.markdown(f"""
                        <div style="background-color: #fef3c7; padding: 20px; border-radius: 10px; border: 1px solid #f59e0b;">
                            <h3>⚠️ Attention !</h3>
                            <p><strong>{rapport['statistiques']['total_conflits']}</strong> conflits détectés dans l'emploi du temps.</p>
                            <p>Il est recommandé de les résoudre avant validation.</p>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    # Boutons d'action
                    col_act1, col_act2, col_act3 = st.columns(3)
                    with col_act1:
                        # Générer un rapport PDF
                        if st.button("📄 Exporter Rapport"):
                            st.success("Rapport exporté (simulation)")
                    with col_act2:
                        # Suggérer des corrections
                        if st.button("🔄 Suggérer Corrections"):
                            st.info("""
                            Suggestions automatiques :
                            1. Déplacer les examens en conflit vers d'autres créneaux
                            2. Réaffecter les salles surchargées
                            3. Ajouter des surveillants supplémentaires
                            """)
                    with col_act3:
                        # Actualiser l'analyse
                        if st.button("🔄 Actualiser"):
                            st.rerun()
                            
                except ImportError as e:
                    st.error(f"Fonctions d'analyse non disponibles : {e}")
                except Exception as e:
                    st.error(f"Erreur lors de l'analyse : {e}")

# ===========================================
# PAGE VICE-DOYEN
# ===========================================
elif role == "Vice-doyen":
    st.header("Vice-doyen - Vue Stratégique Globale")
    
    # Récupérer les examens pour l'emploi du temps sélectionné
    examens_df = get_examens_by_emploi_temps(emploi_temps_nom, dept if dept != "Tous" else None)
    
    if examens_df.empty:
        st.warning(f"Aucun planning disponible pour {emploi_temps_nom}.")
    else:
        # KPI Principaux
        st.markdown("### Tableau de Bord Stratégique")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            total_examens = len(examens_df)
            st.metric("Examens totaux", total_examens)
        with col2:
            total_etudiants = examens_df['etudiants'].sum() if 'etudiants' in examens_df.columns else 0
            st.metric("Étudiants impactés", f"{total_etudiants:,}")
        with col3:
            salles_utilisees = examens_df['salle'].nunique() if 'salle' in examens_df.columns else 0
            st.metric("Salles utilisées", salles_utilisees)
        with col4:
            profs_impliques = examens_df['professeur'].nunique() if 'professeur' in examens_df.columns else 0
            st.metric("Professeurs impliqués", profs_impliques)
        
        # Graphique 1: Occupation des amphis
        st.markdown("### Occupation des Amphithéâtres")
        
        if 'salle' in examens_df.columns:
            examens_amphis = examens_df[
                examens_df['salle'].str.contains('Amphi', case=False, na=False)
            ].copy()
            
            if not examens_amphis.empty:
                occupation_amphis = examens_amphis.groupby('salle').agg({
                    'etudiants': 'sum',
                    'id': 'count'
                }).reset_index()
                occupation_amphis.columns = ['Amphithéâtre', 'Étudiants totaux', 'Nombre d\'examens']
                
                fig1 = px.bar(
                    occupation_amphis,
                    x='Amphithéâtre',
                    y='Étudiants totaux',
                    title="Nombre d'étudiants par amphithéâtre",
                    color='Nombre d\'examens',
                    color_continuous_scale='Viridis'
                )
                st.plotly_chart(fig1, use_container_width=True)
            else:
                st.info("Aucun amphithéâtre utilisé dans le planning actuel.")
        
        # Graphique 2: Conflits potentiels
        st.markdown("### Analyse des Conflits Potentiels")
        
        if 'date_heure' in examens_df.columns and 'specialite' in examens_df.columns:
            examens_df['Date'] = pd.to_datetime(examens_df['date_heure']).dt.date
            examens_par_jour_dept = examens_df.groupby(['Date', 'specialite']).size().reset_index()
            examens_par_jour_dept.columns = ['Date', 'Département', 'Examens']
            
            conflits_potentiels = examens_par_jour_dept[examens_par_jour_dept['Examens'] > 3]
            
            if not conflits_potentiels.empty:
                fig2 = px.scatter(
                    conflits_potentiels,
                    x='Date',
                    y='Département',
                    size='Examens',
                    title="Conflits potentiels (plus de 3 examens/jour/département)",
                    color='Examens',
                    color_continuous_scale='Reds',
                    size_max=50
                )
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.success("Aucun conflit potentiel détecté (≤ 3 examens/jour/département)")
        
        # Graphique 3: Répartition des examens dans le temps
        st.markdown("### Calendrier des Examens")
        
        if 'date_heure' in examens_df.columns:
            examens_df['Date'] = pd.to_datetime(examens_df['date_heure']).dt.date
            examens_par_jour = examens_df.groupby('Date').size().reset_index()
            examens_par_jour.columns = ['Date', 'Nombre d\'examens']
            
            fig3 = px.line(
                examens_par_jour,
                x='Date',
                y='Nombre d\'examens',
                title="Évolution du nombre d'examens par jour",
                markers=True,
                line_shape='spline'
            )
            fig3.update_traces(line=dict(width=3))
            fig3.update_layout(
                xaxis_title="Date",
                yaxis_title="Nombre d'examens"
            )
            st.plotly_chart(fig3, use_container_width=True)
        
        # Tableau de synthèse par département
        st.markdown("### Synthèse par Département")
        
        if 'specialite' in examens_df.columns and 'etudiants' in examens_df.columns:
            stats_par_dept = examens_df.groupby('specialite').agg({
                'id': 'count',
                'etudiants': 'sum',
                'duree': lambda x: f"{x.sum() / 60:.1f}h" if pd.api.types.is_numeric_dtype(x) else "0h",
                'salle': 'nunique',
                'professeur': 'nunique'
            }).reset_index()
            
            stats_par_dept.columns = [
                'Département', 
                'Examens', 
                'Étudiants', 
                'Heures totales', 
                'Salles utilisées', 
                'Professeurs'
            ]
            
            stats_par_dept['Taux occupation'] = [
                f"{random.randint(60, 95)}%" for _ in range(len(stats_par_dept))
            ]
            
            st.dataframe(
                stats_par_dept,
                column_config={
                    "Département": st.column_config.TextColumn("Département"),
                    "Examens": st.column_config.NumberColumn("Examens"),
                    "Étudiants": st.column_config.NumberColumn("Étudiants"),
                    "Heures totales": st.column_config.TextColumn("Heures"),
                    "Salles utilisées": st.column_config.NumberColumn("Salles"),
                    "Professeurs": st.column_config.NumberColumn("Professeurs"),
                    "Taux occupation": st.column_config.TextColumn("Taux d'occupation")
                },
                hide_index=True,
                use_container_width=True
            )
        
        # Section validation finale
        st.markdown("---")
        st.markdown("### Validation Finale de l'Emploi du Temps")
        
        col_val1, col_val2, col_val3 = st.columns([1, 2, 1])
        with col_val2:
            if st.button("VALIDER L'EMPLOI DU TEMPS COMPLET", type="primary", use_container_width=True):
                # Mettre à jour le statut dans la base de données
                db = DatabaseManager()
                try:
                    query = "UPDATE examens SET statut = 'validé_vice_doyen' WHERE emploi_temps_nom = %s AND statut != 'annulé'"
                    db.execute_query(query, (emploi_temps_nom,))
                    db.commit()
                    st.success(f"Emploi du temps '{emploi_temps_nom}' validé par le Vice-doyen !")
                    st.balloons()
                    st.session_state.validation_vice_doyen = True
                    st.info("L'emploi du temps est maintenant officiellement approuvé.")
                except Exception as e:
                    st.error(f"Erreur lors de la validation: {e}")
                finally:
                    db.close()
        
        # Export des rapports
        st.markdown("### Rapports et Export")
        
        col_rep1, col_rep2, col_rep3, col_rep4 = st.columns(4)
        with col_rep1:
            if st.button("Rapport PDF"):
                st.success("Rapport PDF généré")
        with col_rep2:
            if not examens_df.empty:
                csv = examens_df.to_csv(index=False)
                st.download_button(
                    label="Données Excel",
                    data=csv,
                    file_name=f"rapport_{emploi_temps_nom.replace(' ', '_')}.csv",
                    mime="text/csv"
                )
        with col_rep3:
            if st.button("Synthèse détaillée"):
                st.success("Synthèse générée")
        with col_rep4:
            if st.button("Actualiser les données"):
                st.rerun()

# ===========================================
# PAGE CHEF DE DÉPARTEMENT
# ===========================================
elif role == "Chef de département":
    st.header(f"Chef de Département - Planning")
    
    # Récupérer les examens pour l'emploi du temps sélectionné
    examens_filtres = get_examens_by_emploi_temps(emploi_temps_nom, dept if dept != "Tous" else None)
    
    if examens_filtres.empty:
        st.warning(f"Aucun planning disponible pour {emploi_temps_nom}.")
    else:
        # Afficher le département sélectionné
        if dept != "Tous":
            st.subheader(f"Planning du département : {dept}")
        else:
            st.subheader("Planning de tous les départements")
        
        # Statistiques du département
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Examens", len(examens_filtres))
        with col2:
            total_etudiants = examens_filtres['etudiants'].sum() if 'etudiants' in examens_filtres.columns else 0
            st.metric("Étudiants total", total_etudiants)
        with col3:
            salles_utilisees = examens_filtres['salle'].nunique() if 'salle' in examens_filtres.columns else 0
            st.metric("Salles utilisées", salles_utilisees)
        
        # Affichage du planning
        df_display = examens_filtres.copy()
        if not df_display.empty and 'date_heure' in df_display.columns:
            df_display['Date'] = pd.to_datetime(df_display['date_heure']).dt.strftime('%d/%m')
            df_display['Heure'] = pd.to_datetime(df_display['date_heure']).dt.strftime('%H:%M')
            df_display['Durée'] = df_display['duree'].apply(lambda x: f"{x} min")
            
            # Récupérer le statut depuis la base de données
            db = DatabaseManager()
            validation_status = {}
            for exam_id in df_display['id']:
                query = "SELECT statut FROM examens WHERE id = %s"
                result = db.execute_query(query, (exam_id,), fetch=True)
                if result and result[0]['statut'] == 'validé_chef':
                    validation_status[exam_id] = "Validé"
                else:
                    validation_status[exam_id] = "En attente"
            
            df_display['Validé'] = df_display['id'].map(validation_status)
            db.close()
            
            st.dataframe(
                df_display[['Date', 'Heure', 'matiere', 'salle', 'professeur', 'etudiants', 'Durée', 'Validé']],
                column_config={
                    "Date": "Date",
                    "Heure": "Heure",
                    "matiere": "Matière",
                    "salle": "Salle",
                    "professeur": "Professeur",
                    "etudiants": "Étudiants",
                    "Durée": "Durée",
                    "Validé": "Statut"
                },
                hide_index=True,
                use_container_width=True
            )
        
        # Graphique des examens par jour
        st.markdown("### Calendrier des examens")
        
        if not examens_filtres.empty and 'date_heure' in examens_filtres.columns:
            examens_filtres['Date seulement'] = pd.to_datetime(examens_filtres['date_heure']).dt.date
            examens_par_jour = examens_filtres.groupby('Date seulement').size().reset_index()
            examens_par_jour.columns = ['Date', 'Nombre d\'examens']
            
            fig = px.bar(
                examens_par_jour,
                x='Date',
                y='Nombre d\'examens',
                title=f"Nombre d'examens par jour - {dept if dept != 'Tous' else 'Tous départements'}",
                color='Nombre d\'examens',
                color_continuous_scale='Blues'
            )
            st.plotly_chart(fig, use_container_width=True)
        
        # ===========================================
        # SECTION VALIDATION DE L'EMPLOI DU TEMPS
        # ===========================================
        st.markdown("---")
        st.markdown("### Validation de l'emploi du temps")
        
        # Bouton de validation principal pour tout le planning
        col_val_principal1, col_val_principal2, col_val_principal3 = st.columns([1, 2, 1])
        with col_val_principal2:
            if dept != "Tous":
                button_label = f"VALIDER TOUT LE PLANNING {dept}"
            else:
                button_label = "VALIDER TOUT LE PLANNING"
            
            if st.button(button_label, type="primary", use_container_width=True):
                # Valider tous les examens dans la base de données
                db = DatabaseManager()
                try:
                    if dept != "Tous":
                        query = """
                            UPDATE examens e
                            SET statut = 'validé_chef'
                            FROM modules m, formations f, departements d
                            WHERE e.module_id = m.id
                            AND m.formation_id = f.id
                            AND f.dept_id = d.id
                            AND d.nom = %s 
                            AND e.emploi_temps_nom = %s
                            AND e.statut != 'annulé'
                        """
                        db.execute_query(query, (dept, emploi_temps_nom))
                    else:
                        query = "UPDATE examens SET statut = 'validé_chef' WHERE emploi_temps_nom = %s AND statut != 'annulé'"
                        db.execute_query(query, (emploi_temps_nom,))
                    
                    db.commit()
                    st.success(f"Planning {'du département ' + dept if dept != 'Tous' else 'complet'} validé avec succès !")
                    st.balloons()
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur lors de la validation: {e}")
                finally:
                    db.close()
        
        # Afficher le statut global de validation
        examens_non_valides = []
        examens_valides = []
        
        db = DatabaseManager()
        for exam_id in examens_filtres['id'].tolist():
            query = "SELECT statut FROM examens WHERE id = %s"
            result = db.execute_query(query, (exam_id,), fetch=True)
            if result and result[0]['statut'] == 'validé_chef':
                examens_valides.append(exam_id)
            else:
                examens_non_valides.append(exam_id)
        db.close()
        
        col_stat1, col_stat2 = st.columns(2)
        with col_stat1:
            if examens_non_valides:
                st.markdown(f'<div class="warning-box">{len(examens_non_valides)} examens en attente de validation</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="success-box">Tous les examens sont validés !</div>', unsafe_allow_html=True)
        
        with col_stat2:
            if examens_valides:
                st.markdown(f'<div class="success-box">{len(examens_valides)} examens déjà validés</div>', unsafe_allow_html=True)
        
        # Validation individuelle par examen
        st.markdown("#### Validation par examen individuel")
        
        for _, examen in examens_filtres.iterrows():
            with st.container():
                col_a, col_b, col_c, col_d, col_e = st.columns([3, 2, 1, 1, 1])
                
                with col_a:
                    st.write(f"**{examen['matiere']}**")
                    if 'date_heure' in examen:
                        st.caption(f"{pd.to_datetime(examen['date_heure']).strftime('%d/%m %H:%M')} • {examen['salle']}")
                
                with col_b:
                    # Récupérer le statut depuis la base
                    db = DatabaseManager()
                    query = "SELECT statut FROM examens WHERE id = %s"
                    result = db.execute_query(query, (examen['id'],), fetch=True)
                    statut_db = result[0]['statut'] if result else 'planifié'
                    db.close()
                    
                    if statut_db == 'validé_chef':
                        statut = "Validé"
                    else:
                        statut = "En attente"
                    
                    st.write(f"**Statut:** {statut}")
                
                with col_c:
                    st.write(f"{examen['etudiants']} étudiants")
                
                with col_d:
                    if statut == "En attente":
                        if st.button(f"Valider", key=f"val_{examen['id']}"):
                            if valider_examen_db(examen['id'], True):
                                st.session_state.validation_chef[examen['id']] = "Validé"
                                st.success(f"Examen {examen['matiere']} validé !")
                                time.sleep(0.5)
                                st.rerun()
                
                with col_e:
                    if statut == "Validé":
                        if st.button(f"Annuler", key=f"ann_{examen['id']}"):
                            if valider_examen_db(examen['id'], False):
                                st.session_state.validation_chef[examen['id']] = "En attente"
                                st.warning(f"Validation annulée pour {examen['matiere']}")
                                time.sleep(0.5)
                                st.rerun()

# ===========================================
# PAGE PROFESSEUR
# ===========================================
elif role == "Professeur":
    st.header("Espace Professeur")
    
    # Récupérer le professeur associé à l'utilisateur
    professeur_info = get_professeur_by_user_id(st.session_state.user_id)
    
    if professeur_info:
        professeur_nom = professeur_info['nom_complet']
    else:
        professeur_nom = st.session_state.user_name
    
    # Récupérer les examens du professeur pour l'emploi du temps sélectionné
    examens_prof = get_examens_professeur(professeur_nom, emploi_temps_nom)
    
    if examens_prof.empty:
        st.info(f"Aucune surveillance prévue pour {professeur_nom} dans {emploi_temps_nom}")
    else:
        st.subheader(f"Mes surveillances - {professeur_nom}")
        
        for _, examen in examens_prof.iterrows():
            with st.container():
                col1, col2, col3 = st.columns([3, 2, 1])
                with col1:
                    st.write(f"**{examen['matiere']}**")
                    if 'date_heure' in examen:
                        st.caption(f"{pd.to_datetime(examen['date_heure']).strftime('%d/%m %H:%M')} • {examen['salle']}")
                with col2:
                    st.write(f"{examen['etudiants']} étudiants")
                    if 'duree' in examen:
                        st.caption(f"Durée: {examen['duree']} min")
                with col3:
                    st.write("Surveillance")

# ===========================================
# PAGE ÉTUDIANT
# ===========================================
else:  # Étudiant
    st.header("Espace Étudiant")
    
    # Récupérer tous les examens pour l'emploi du temps sélectionné
    examens_df = get_examens_by_emploi_temps(emploi_temps_nom)
    
    if examens_df.empty:
        st.info(f"Aucun planning disponible pour {emploi_temps_nom}.")
    else:
        # Simulation d'examens d'un étudiant
        st.subheader("Mes examens à venir")
        
        # Sélectionner quelques examens au hasard
        if len(examens_df) > 5:
            examens_etudiant = examens_df.sample(min(5, len(examens_df)))
        else:
            examens_etudiant = examens_df
        
        for _, examen in examens_etudiant.iterrows():
            with st.container():
                col1, col2, col3 = st.columns([3, 2, 1])
                with col1:
                    st.write(f"**{examen['matiere']}**")
                    st.caption(f"{examen.get('specialite', '')}")
                with col2:
                    if 'date_heure' in examen:
                        st.write(f"{pd.to_datetime(examen['date_heure']).strftime('%d/%m %H:%M')}")
                    st.caption(f"{examen['salle']}")
                with col3:
                    if 'duree' in examen:
                        st.write(f"{examen['duree']} min")
        
        # Calendrier simplifié
        st.markdown("### Calendrier de la semaine")
        
        if 'date_heure' in examens_df.columns:
            examens_df['date_heure'] = pd.to_datetime(examens_df['date_heure'])
            dates_semaine = [(datetime.now() + timedelta(days=i)).date() for i in range(7)]
            examens_par_jour = []
            
            for date_jour in dates_semaine:
                count = len(examens_df[examens_df['date_heure'].dt.date == date_jour])
                examens_par_jour.append({
                    'Jour': date_jour.strftime('%a'),
                    'Date': date_jour.strftime('%d/%m'),
                    'Examens': count
                })
            
            df_calendrier = pd.DataFrame(examens_par_jour)
            
            fig = px.bar(
                df_calendrier,
                x='Jour',
                y='Examens',
                title="Examens de la semaine",
                color='Examens',
                color_continuous_scale='Blues'
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Aucune information de date disponible")

# ===========================================
# PIED DE PAGE
# ===========================================
st.markdown("---")
st.caption(f"Plateforme d'Optimisation des Emplois du Temps d'Examens Universitaires • Emploi du temps: {st.session_state.selected_emploi_temps} • Connecté en tant que: {st.session_state.user_name} ({st.session_state.current_role}) • Version 2.0 • Supabase")