from datetime import date, timedelta

from basedatos import Sesion
from catalogo import Catalogo
from excepciones import LibroNoEncontradoError
from modelos import Autor, Editorial, Prestamo, Usuario

sesion = Sesion()

rulfo = Autor(nombre="Juan Rulfo")
garro = Autor(nombre="Elena Garro")
fce = Editorial(nombre="Fondo de Cultura Económica")
mortiz = Editorial(nombre="Joaquín Mortiz")
sesion.add_all([rulfo, garro, fce, mortiz])
sesion.commit()

catalogo = Catalogo(sesion)
catalogo.agregar_libro("Pedro Páramo", rulfo.id, fce.id)
catalogo.agregar_libro("El llano en llamas", rulfo.id, fce.id)
catalogo.agregar_libro("Los recuerdos del porvenir", garro.id, mortiz.id)
catalogo.listar_libros()
print("Libros en el catálogo:", catalogo.total_libros())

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

try:
    catalogo.buscar(9999)
except LibroNoEncontradoError as error:
    print("Aviso:", error)

print(f"{rulfo.nombre}: {len(rulfo.libros)} libros")
for libro in rulfo.libros:
    print("  -", libro.nombre, "| editorial:", libro.editorial.nombre)

catalogo.listar_libros()

sesion.close()
