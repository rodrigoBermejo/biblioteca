from datetime import UTC, datetime, timedelta

import bcrypt
from app.basedatos import obtener_sesion
from app.config import configuracion
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from app.modelos import Bibliotecario
from sqlalchemy.orm import Session

CLAVE_SECRETA = configuracion.clave_secreta
ALGORITMO = "HS256"
MINUTOS_VIGENCIA = configuracion.minutos_vigencia

esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="login")


def hashear(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode(), bcrypt.gensalt()).decode()


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    return bcrypt.checkpw(contrasena.encode(), hash_guardado.encode())


def crear_token(correo: str) -> str:
    vence = datetime.now(UTC) + timedelta(minutes=MINUTOS_VIGENCIA)
    return jwt.encode({"sub": correo, "exp": vence}, CLAVE_SECRETA, algorithm=ALGORITMO)


def bibliotecario_actual(
    token: str = Depends(esquema_oauth2),
    sesion: Session = Depends(obtener_sesion),
) -> Bibliotecario:
    try:
        contenido = jwt.decode(token, CLAVE_SECRETA, algorithms=[ALGORITMO])
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    # Un token puede venir bien firmado y vigente, y aun así no decir de quién es.
    correo = contenido.get("sub")
    if correo is None:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    bibliotecario = sesion.query(Bibliotecario).filter_by(correo=correo).first()

    if bibliotecario is None:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    return bibliotecario
