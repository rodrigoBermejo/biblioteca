from datetime import date, timedelta

from app.basedatos import Sesion
from app.catalogo import Catalogo
from app.config import configuracion
from app.excepciones import LibroNoEncontradoError
from app.modelos import Autor, Bibliotecario, Categoria, Editorial, Libro, Prestamo, Resena, Usuario
from app.seguridad import hashear, verificar_contrasena


CATEGORIAS = ["Novela", "Cuento", "Ensayo"]


def sembrar_categorias(sesion):
    """Agrega las categorías de demo que falten, buscándolas por nombre: nunca las duplica."""
    existentes = {nombre for (nombre,) in sesion.query(Categoria.nombre)}
    nuevas = [Categoria(nombre=nombre) for nombre in CATEGORIAS if nombre not in existentes]
    if nuevas:
        sesion.add_all(nuevas)
        sesion.commit()
        print("Categorías sembradas:", [categoria.nombre for categoria in nuevas])


def sembrar_catalogo(sesion, catalogo):
    rulfo = Autor(nombre="Juan Rulfo")
    garro = Autor(nombre="Elena Garro")
    fce = Editorial(nombre="Fondo de Cultura Económica")
    mortiz = Editorial(nombre="Joaquín Mortiz")
    sesion.add_all([rulfo, garro, fce, mortiz])
    sesion.commit()

    novela = sesion.query(Categoria).filter_by(nombre="Novela").one()
    cuento = sesion.query(Categoria).filter_by(nombre="Cuento").one()
    catalogo.agregar_libro("Pedro Páramo", rulfo.id, fce.id, novela.id)
    catalogo.agregar_libro("El llano en llamas", rulfo.id, fce.id, cuento.id)
    catalogo.agregar_libro("Los recuerdos del porvenir", garro.id, mortiz.id, novela.id)

    karla = Usuario(nombre="Karla Pedroza", edad=22, direccion="Calle Nieto 305")
    beto = Usuario(nombre="Beto Rangel", edad=19, direccion="Av. Madero 120")
    sesion.add_all([karla, beto])
    sesion.commit()

    pedro_paramo = rulfo.libros[0]
    recuerdos = garro.libros[0]
    hoy = date.today()
    entrega = hoy + timedelta(days=14)
    sesion.add_all(
        [
            # Beto tuvo Pedro Páramo antes y ya lo devolvió: un libro no está prestado a dos
            # personas a la vez.
            Prestamo(
                usuario_id=beto.id,
                libro_id=pedro_paramo.id,
                fecha_inicio=hoy - timedelta(days=20),
                fecha_entrega=hoy - timedelta(days=6),
                fecha_devolucion=hoy - timedelta(days=7),
            ),
            Prestamo(usuario_id=karla.id, libro_id=pedro_paramo.id, fecha_entrega=entrega),
            Prestamo(usuario_id=karla.id, libro_id=recuerdos.id, fecha_entrega=entrega),
        ]
    )
    sesion.commit()

    print("Libros que pidió", karla.nombre + ":", [libro.nombre for libro in karla.libros])
    print(
        "Quién ha pedido",
        pedro_paramo.nombre + ":",
        [usuario.nombre for usuario in pedro_paramo.usuarios],
    )


def sembrar_resenas(sesion):
    """Dos reseñas de demo, solo si todavía no hay ninguna y existen sus lectores y su libro."""
    if sesion.query(Resena).count() > 0:
        print("Ya hay reseñas; no vuelvo a sembrarlas.")
        return

    karla = sesion.query(Usuario).filter_by(nombre="Karla Pedroza").first()
    beto = sesion.query(Usuario).filter_by(nombre="Beto Rangel").first()
    pedro_paramo = sesion.query(Libro).filter_by(nombre="Pedro Páramo").first()
    if karla is None or beto is None or pedro_paramo is None:
        print("No encontré a Karla, a Beto o Pedro Páramo; no siembro reseñas.")
        return

    sesion.add_all(
        [
            Resena(
                usuario_id=beto.id,
                libro_id=pedro_paramo.id,
                calificacion=5,
                comentario="Corto y extraño; lo terminé en una tarde y lo volvería a leer.",
            ),
            Resena(
                usuario_id=karla.id,
                libro_id=pedro_paramo.id,
                calificacion=4,
                comentario="Al principio me perdí entre las voces, pero vale la pena.",
            ),
        ]
    )
    sesion.commit()
    print("Reseñas sembradas: 2")


def sembrar_bibliotecaria(sesion):
    """La biblioteca tiene una sola bibliotecaria, y el .env manda sobre su correo y su contraseña."""
    correo = configuracion.correo_bibliotecaria
    contrasena = configuracion.contrasena_bibliotecaria
    bibliotecaria = sesion.query(Bibliotecario).filter_by(correo=correo).first()

    if bibliotecaria is None:
        # Si ya hay una con otro correo, es la misma persona y cambió el .env: se actualiza su
        # correo en vez de sembrar una segunda bibliotecaria.
        bibliotecaria = sesion.query(Bibliotecario).order_by(Bibliotecario.id).first()
        if bibliotecaria is not None:
            print(f"El correo de la bibliotecaria cambió en el .env; ahora es {correo}.")
            bibliotecaria.correo = correo
            sesion.commit()

    if bibliotecaria is not None:
        # El .env manda: si alguien cambió ahí la contraseña, la base se pone al día. Si no,
        # el README diría "entra con la contraseña del .env" y no funcionaría.
        if verificar_contrasena(contrasena, bibliotecaria.contrasena_hash):
            print("La bibliotecaria ya estaba registrada; no la vuelvo a sembrar.")
        else:
            bibliotecaria.contrasena_hash = hashear(contrasena)
            sesion.commit()
            print("La contraseña de la bibliotecaria cambió en el .env; la actualicé en la base.")
        return

    sesion.add(
        Bibliotecario(
            nombre="Ximena Ruvalcaba",
            turno="matutino",
            correo=correo,
            contrasena_hash=hashear(contrasena),
        )
    )
    sesion.commit()
    print("Bibliotecaria sembrada:", correo)


def sembrar(sesion):
    """Siembra las categorías que falten, el catálogo solo si no hay libros, las reseñas solo si
    no hay ninguna, y a la bibliotecaria solo si no existe.

    Se puede correr las veces que sea: nunca duplica nada.
    """
    sembrar_categorias(sesion)

    catalogo = Catalogo(sesion)
    if catalogo.total_libros() > 0:
        print("Ya hay libros en el catálogo; no vuelvo a sembrarlo.")
    else:
        sembrar_catalogo(sesion, catalogo)

    sembrar_resenas(sesion)
    sembrar_bibliotecaria(sesion)


if __name__ == "__main__":
    with Sesion() as sesion:
        sembrar(sesion)

        catalogo = Catalogo(sesion)
        catalogo.listar_libros()
        print("Libros en el catálogo:", catalogo.total_libros())

        try:
            catalogo.buscar(9999)
        except LibroNoEncontradoError as error:
            print("Aviso:", error)
