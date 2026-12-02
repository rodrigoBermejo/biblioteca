from datetime import date, timedelta

from app.basedatos import Sesion
from app.catalogo import Catalogo
from app.configuracion import leer_variable
from app.excepciones import LibroNoEncontradoError
from app.modelos import Autor, Bibliotecario, Editorial, Prestamo, Usuario
from app.seguridad import hashear

CORREO_DE_XIMENA = "ximena@inadaptados.mx"


def sembrar_catalogo(sesion, catalogo):
    rulfo = Autor(nombre="Juan Rulfo")
    garro = Autor(nombre="Elena Garro")
    fce = Editorial(nombre="Fondo de Cultura Económica")
    mortiz = Editorial(nombre="Joaquín Mortiz")
    sesion.add_all([rulfo, garro, fce, mortiz])
    sesion.commit()

    catalogo.agregar_libro("Pedro Páramo", rulfo.id, fce.id)
    catalogo.agregar_libro("El llano en llamas", rulfo.id, fce.id)
    catalogo.agregar_libro("Los recuerdos del porvenir", garro.id, mortiz.id)

    karla = Usuario(nombre="Karla Pedroza", edad=22, direccion="Calle Nieto 305")
    beto = Usuario(nombre="Beto Rangel", edad=19, direccion="Av. Madero 120")
    sesion.add_all([karla, beto])
    sesion.commit()

    pedro_paramo = rulfo.libros[0]
    recuerdos = garro.libros[0]
    entrega = date.today() + timedelta(days=14)
    sesion.add_all(
        [
            Prestamo(usuario_id=karla.id, libro_id=pedro_paramo.id, fecha_entrega=entrega),
            Prestamo(usuario_id=karla.id, libro_id=recuerdos.id, fecha_entrega=entrega),
            Prestamo(usuario_id=beto.id, libro_id=pedro_paramo.id, fecha_entrega=entrega),
        ]
    )
    sesion.commit()

    print("Libros que pidió", karla.nombre + ":", [libro.nombre for libro in karla.libros])
    print(
        "Quién ha pedido",
        pedro_paramo.nombre + ":",
        [usuario.nombre for usuario in pedro_paramo.usuarios],
    )


def sembrar_a_ximena(sesion):
    ximena = sesion.query(Bibliotecario).filter_by(correo=CORREO_DE_XIMENA).first()
    if ximena is not None:
        print("Ximena ya estaba registrada; no la vuelvo a sembrar.")
        return

    sesion.add(
        Bibliotecario(
            nombre="Ximena Ruvalcaba",
            turno="matutino",
            correo=CORREO_DE_XIMENA,
            contrasena_hash=hashear(leer_variable("CONTRASENA_BIBLIOTECARIA")),
        )
    )
    sesion.commit()
    print("Bibliotecaria sembrada:", CORREO_DE_XIMENA)


sesion = Sesion()
catalogo = Catalogo(sesion)

if catalogo.total_libros() > 0:
    print("Ya hay libros en el catálogo; no vuelvo a sembrarlo.")
else:
    sembrar_catalogo(sesion, catalogo)

sembrar_a_ximena(sesion)

catalogo.listar_libros()
print("Libros en el catálogo:", catalogo.total_libros())

try:
    catalogo.buscar(9999)
except LibroNoEncontradoError as error:
    print("Aviso:", error)

sesion.close()
