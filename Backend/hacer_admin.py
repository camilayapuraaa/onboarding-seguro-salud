import sqlite3

# Conectar a la base de datos
conn = sqlite3.connect('onboarding.db')
cursor = conn.cursor()

# Ejecutar el cambio
email = "sistemas1@example.com" # Asegúrate que sea el email exacto
cursor.execute("UPDATE user SET is_superuser = 1, is_verified = 1 WHERE email = ?", (email,))

# Guardar y cerrar
conn.commit()
conn.close()

print(f"¡Hecho! El usuario {email} ahora es Superuser.")