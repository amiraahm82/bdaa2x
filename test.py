import psycopg2

try:
    print("Test de connexion à Supabase...")
    
    connection = psycopg2.connect(
        host="oxxuwhpaiqmqtuinbnym.supabase.co",
        user="postgres",
        password="bdaa12345bdaS1",
        database="postgres",
        port=5432,
        connect_timeout=10
    )
    
    print("✓ Connexion réussie à Supabase!")
    
    # Test d'une requête simple
    cursor = connection.cursor()
    cursor.execute("SELECT version();")
    version = cursor.fetchone()
    print(f"✓ Version PostgreSQL: {version[0]}")
    
    cursor.execute("SELECT current_database();")
    db_name = cursor.fetchone()
    print(f"✓ Base de données: {db_name[0]}")
    
    connection.close()
    print("✓ Test terminé avec succès!")
    
except Exception as e:
    print(f"✗ Erreur: {e}")
    print("\nVérifiez:")
    print("1. Votre mot de passe Supabase (bdaa12345bdaS1)")
    print("2. Que le projet est actif dans Supabase Dashboard")
    print("3. Votre connexion Internet")