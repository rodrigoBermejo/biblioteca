import bcrypt

hash_guardado = bcrypt.hashpw("contraseña_ximena".encode(), bcrypt.gensalt())
print("longitud del hash: ", len(hash_guardado))
print("empieza con: ", hash_guardado[:7].decode())
print(
    "contraseña correcta: ", bcrypt.checkpw("contraseña_ximena".encode(), hash_guardado)
)
