// Biblioteca Inadaptados: el front, sin frameworks ni build.
// Habla con la API solo por rutas relativas (/libros, /login...) y solo con lo que dice
// docs/contrato-api.md. Todo texto que llega de la API se pone con textContent, nunca con
// innerHTML: así un nombre de libro con "<script>" se ve como texto y no se ejecuta.

"use strict";

const TAMANO_TANDA = 10;                // libros por página (el limit por omisión de la API)
const CLAVE_TOKEN = "token";            // sessionStorage: el token de /login
const CLAVE_AVISO = "aviso";            // sessionStorage: "sesion-vencida" tras un 401
const CLAVE_BORRADOR = "borrador";      // sessionStorage: lo que se capturaba cuando venció

// Cómo se llama cada campo del 422 en la pantalla.
const ETIQUETAS = {
  username: "Correo",
  password: "Contraseña",
  nombre: "Nombre del libro",
  autor_id: "Autor",
  editorial_id: "Editorial",
  categoria_id: "Categoría",
  libro_id: "Id del libro",
  skip: "Inicio",
  limit: "Límite",
  gusto: "Lo que busca el lector",
};
const CAMPOS_DEL_LIBRO = ["nombre", "autor_id", "editorial_id", "categoria_id"];

// ---------- Estado de la página ----------

const auxiliares = { autores: null, editoriales: null, categorias: null };  // null = todavía no se cargan
const listas = {
  catalogo: { autor_id: "", pagina: 1, libros: [], peticion: 0 },
  panel: { autor_id: "", pagina: 1, libros: [], peticion: 0 },
};
let libro_en_edicion = null;   // null = dar de alta; un libro = editarlo
let libro_a_borrar = null;
let peticion_detalle = 0;
let id_del_detalle = null;
let peticion_recomendacion = 0;
let primera_carga = true;

function $(selector) {
  return document.querySelector(selector);
}

// ---------- Hablar con la API ----------

// Devuelve { ok, status, datos }. status 0 quiere decir que no hubo respuesta (sin conexión
// o la API apagada).
async function pedir(ruta, opciones = {}) {
  const encabezados = Object.assign({}, opciones.encabezados);
  const token = sessionStorage.getItem(CLAVE_TOKEN);
  if (opciones.con_token && token) {
    encabezados.Authorization = "Bearer " + token;
  }
  try {
    const respuesta = await fetch(ruta, {
      method: opciones.metodo || "GET",
      headers: encabezados,
      body: opciones.cuerpo,
    });
    const texto = await respuesta.text();
    let datos = null;
    try {
      datos = texto ? JSON.parse(texto) : null;
    } catch (error) {
      datos = null;  // el cuerpo no era JSON (por ejemplo, un 500 en texto plano)
    }
    return { ok: respuesta.ok, status: respuesta.status, datos: datos };
  } catch (error) {
    return { ok: false, status: 0, datos: null };
  }
}

function enviar_libro(ruta, metodo, libro) {
  return pedir(ruta, {
    metodo: metodo,
    con_token: true,
    encabezados: { "Content-Type": "application/json" },
    cuerpo: JSON.stringify(libro),
  });
}

// Pydantic manda el 422 en inglés. Lo traducimos por su "type"; si llega uno que no
// conocemos, mostramos el mensaje de la API tal cual.
function traducir_error(error) {
  const contexto = error.ctx || {};
  switch (error.type) {
    case "missing":
      return "Este campo es obligatorio.";
    case "string_too_short":
      return contexto.min_length === 1
        ? "Este campo es obligatorio."
        : `Debe tener al menos ${contexto.min_length} caracteres.`;
    case "string_too_long":
      return `Debe tener como máximo ${contexto.max_length} caracteres.`;
    case "greater_than_equal":
      return `Debe ser mayor o igual a ${contexto.ge}.`;
    case "less_than_equal":
      return `Debe ser menor o igual a ${contexto.le}.`;
    case "int_parsing":
      return "Debe ser un número entero.";
    case "int_type":
      return error.input === null ? "Elige una opción de la lista." : "Debe ser un número entero.";
    case "value_error":
      return error.msg.replace(/^Value error, /, "");
    default:
      return error.msg;
  }
}

function campo_del_error(error) {
  return error.loc ? error.loc[error.loc.length - 1] : null;
}

// Un solo texto con lo que dijo la API, para mostrarlo donde ocurrió el error.
function texto_de_error(respuesta) {
  if (respuesta.status === 0) {
    return "Revisa la conexión a internet y vuelve a intentarlo.";
  }
  const detalle = respuesta.datos && respuesta.datos.detail;
  if (typeof detalle === "string") {
    return detalle;
  }
  if (Array.isArray(detalle)) {
    return detalle
      .map((error) => {
        const etiqueta = ETIQUETAS[campo_del_error(error)];
        return (etiqueta ? etiqueta + ": " : "") + traducir_error(error);
      })
      .join(" ");
  }
  return `El servidor respondió con un error (${respuesta.status}).`;
}

// ---------- Autores y editoriales ----------

function ordenar_por_nombre(lista) {
  return lista.slice().sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
}

// Carga /autores, /editoriales y /categorias si todavía no están (o siempre, si forzar es true).
// Devuelve el error de cada una, o null si se cargó bien.
async function cargar_auxiliares(forzar = false) {
  const errores = { autores: null, editoriales: null, categorias: null };
  const pendientes = [];
  for (const nombre of ["autores", "editoriales", "categorias"]) {
    if (auxiliares[nombre] && !forzar) continue;
    pendientes.push(
      pedir("/" + nombre).then((respuesta) => {
        if (respuesta.ok) {
          auxiliares[nombre] = ordenar_por_nombre(respuesta.datos);
        } else {
          errores[nombre] = texto_de_error(respuesta);
        }
      })
    );
  }
  await Promise.all(pendientes);
  return errores;
}

function nombre_de(lista, id, respaldo) {
  const encontrado = (lista || []).find((item) => item.id === id);
  return encontrado ? encontrado.nombre : respaldo;
}

function nombre_del_autor(id) {
  return nombre_de(auxiliares.autores, id, "Autor no disponible");
}

function nombre_de_la_editorial(id) {
  return nombre_de(auxiliares.editoriales, id, "Editorial no disponible");
}

function nombre_de_la_categoria(id) {
  return nombre_de(auxiliares.categorias, id, "Categoría no disponible");
}

// Vuelve a llenar un <select> conservando su primera opción ("Todos los autores"...).
function llenar_select(select, lista) {
  const valor = select.value;
  select.replaceChildren(select.options[0]);
  for (const item of lista || []) {
    const opcion = document.createElement("option");
    opcion.value = item.id;
    opcion.textContent = item.nombre;
    select.append(opcion);
  }
  elegir(select, valor);
}

// Elige un valor del <select>; si ya no existe, regresa a la primera opción.
function elegir(select, valor) {
  const existe = Array.from(select.options).some((opcion) => opcion.value === String(valor));
  select.value = existe ? String(valor) : "";
}

// ---------- Vistas y rutas ----------

const VISTAS = ["catalogo", "detalle", "login", "panel"];

function mostrar_vista(nombre, titulo) {
  for (const vista of VISTAS) {
    $(`#vista-${vista}`).hidden = vista !== nombre;
  }
  const lector = nombre === "catalogo" || nombre === "detalle";
  $("#nav-acceso").hidden = !lector;
  $("#nav-volver").hidden = nombre !== "login";
  $("#nav-catalogo").hidden = nombre !== "panel";
  $("#nav-salir").hidden = nombre !== "panel";
  $("#etiqueta-panel").hidden = nombre !== "panel";
  document.title = titulo + " · Biblioteca Inadaptados";
}

// Al cambiar de pantalla, el foco va al título para que el lector de pantalla la anuncie.
function enfocar(elemento) {
  if (!primera_carga && elemento) {
    elemento.focus();
  }
}

function al_cambiar_ruta() {
  const hash = location.hash || "#/";
  const detalle = hash.match(/^#\/libros\/(.+)$/);
  if (hash === "#/login") {
    abrir_login();
  } else if (hash === "#/panel") {
    abrir_panel();
  } else if (detalle) {
    abrir_detalle(decodeURIComponent(detalle[1]));
  } else {
    abrir_catalogo();
  }
  primera_carga = false;
}

// ---------- Listas de libros (catálogo y panel) ----------

const ESTADOS_DE_LISTA = ["cargando", "lista", "vacio", "sin-resultados", "pagina-vacia", "error"];

function ruta_de_libros(lista) {
  const parametros = new URLSearchParams({
    skip: (lista.pagina - 1) * TAMANO_TANDA,
    limit: TAMANO_TANDA,
  });
  if (lista.autor_id) {
    parametros.set("autor_id", lista.autor_id);
  }
  return "/libros?" + parametros;
}

function poner_estado(cual, estado) {
  const lista = listas[cual];
  for (const nombre of ESTADOS_DE_LISTA) {
    $(`#${cual}-${nombre}`).hidden = nombre !== estado;
  }

  let resumen = "";
  if (estado === "cargando") {
    resumen = cual === "catalogo" ? "Cargando catálogo…" : "Cargando libros…";
  } else if (estado === "lista") {
    const cuantos = lista.libros.length;
    resumen = cuantos + (cuantos === 1 ? " libro" : " libros") + " en esta página";
    if (lista.autor_id) {
      resumen += " · " + nombre_del_autor(Number(lista.autor_id));
    }
  }
  $(`#${cual}-resumen`).textContent = resumen;

  $(`#${cual}-quitar-filtro`).hidden = !lista.autor_id;
  $(`#${cual}-autor`).disabled = estado === "vacio";

  const paginacion = $(`#${cual}-paginacion`);
  paginacion.hidden = estado !== "lista" && estado !== "pagina-vacia";
  paginacion.querySelector('[data-accion="anterior"]').disabled = lista.pagina <= 1;
  paginacion.querySelector('[data-accion="siguiente"]').disabled =
    estado !== "lista" || lista.libros.length < TAMANO_TANDA;
  paginacion.querySelector("[data-pagina]").textContent = "Página " + lista.pagina;
}

async function cargar_lista(cual) {
  const lista = listas[cual];
  const numero = ++lista.peticion;
  poner_estado(cual, "cargando");

  const [errores, respuesta] = await Promise.all([
    cargar_auxiliares(),
    pedir(ruta_de_libros(lista)),
  ]);
  if (numero !== lista.peticion) {
    return;  // llegó tarde: mientras tanto se pidió otra página u otro filtro
  }

  const select = $(`#${cual}-autor`);
  llenar_select(select, auxiliares.autores);
  elegir(select, lista.autor_id);
  const error_autores = $(`#${cual}-error-autores`);
  error_autores.hidden = !errores.autores;
  error_autores.textContent = errores.autores
    ? "No pudimos cargar la lista de autores. " + errores.autores
    : "";

  if (!respuesta.ok) {
    $(`#${cual}-error-mensaje`).textContent = texto_de_error(respuesta);
    lista.libros = [];
    poner_estado(cual, "error");
    return;
  }

  lista.libros = respuesta.datos;
  if (lista.libros.length > 0) {
    pintar_libros(cual);
    poner_estado(cual, "lista");
  } else if (lista.pagina > 1) {
    poner_estado(cual, "pagina-vacia");
  } else if (lista.autor_id) {
    $(`#${cual}-sin-resultados-titulo`).textContent =
      "No hay libros de " + nombre_del_autor(Number(lista.autor_id)) + ".";
    poner_estado(cual, "sin-resultados");
  } else {
    poner_estado(cual, "vacio");
  }
}

function pintar_libros(cual) {
  const molde = $(cual === "catalogo" ? "#molde-libro-catalogo" : "#molde-libro-panel");
  const filas = listas[cual].libros.map((libro) => {
    const fila = molde.content.cloneNode(true);
    fila.querySelector(".fila-nombre").textContent = libro.nombre;
    fila.querySelector(".fila-autor").textContent = nombre_del_autor(libro.autor_id);
    fila.querySelector(".fila-editorial").textContent = nombre_de_la_editorial(libro.editorial_id);
    if (cual === "catalogo") {
      fila.querySelector("a").href = "#/libros/" + libro.id;
    } else {
      fila.querySelector("li").dataset.id = libro.id;
      fila.querySelector(".fila-id").textContent = "ID " + libro.id;
      fila.querySelector('[data-accion="editar"]').setAttribute("aria-label", "Editar " + libro.nombre);
      fila.querySelector('[data-accion="baja"]').setAttribute("aria-label", "Dar de baja " + libro.nombre);
    }
    return fila;
  });
  $(`#${cual}-lista`).replaceChildren(...filas);
}

function pintar_esqueleto(cual) {
  const molde = $("#molde-esqueleto");
  const anchos = ["42%", "58%", "36%", "50%", "44%", "62%"];
  const filas = anchos.map((ancho) => {
    const fila = molde.content.cloneNode(true);
    fila.querySelector(".barra-titulo").style.width = ancho;
    return fila;
  });
  $(`#${cual}-cargando`).replaceChildren(...filas);
}

function cambiar_filtro(cual, autor_id) {
  listas[cual].autor_id = autor_id;
  listas[cual].pagina = 1;
  cargar_lista(cual);
}

function cambiar_pagina(cual, cuanto) {
  listas[cual].pagina = Math.max(1, listas[cual].pagina + cuanto);
  cargar_lista(cual);
}

// ---------- Catálogo y detalle (lector) ----------

function abrir_catalogo() {
  mostrar_vista("catalogo", "Catálogo");
  enfocar($("#vista-catalogo h1"));
  cargar_lista("catalogo");
}

function poner_estado_detalle(estado) {
  for (const nombre of ["cargando", "ok", "no-existe", "error"]) {
    $(`#detalle-${nombre}`).hidden = nombre !== estado;
  }
}

async function abrir_detalle(id) {
  mostrar_vista("detalle", "Detalle del libro");
  id_del_detalle = id;
  const numero = ++peticion_detalle;
  poner_estado_detalle("cargando");

  const [, respuesta] = await Promise.all([
    cargar_auxiliares(),
    pedir("/libros/" + encodeURIComponent(id)),
  ]);
  if (numero !== peticion_detalle) {
    return;
  }

  if (respuesta.ok) {
    const libro = respuesta.datos;
    $("#detalle-id").textContent = "ID " + libro.id;
    $("#detalle-nombre").textContent = libro.nombre;
    $("#detalle-autor").textContent = nombre_del_autor(libro.autor_id);
    $("#detalle-editorial").textContent = nombre_de_la_editorial(libro.editorial_id);
    $("#detalle-categoria").textContent = nombre_de_la_categoria(libro.categoria_id);
    document.title = libro.nombre + " · Biblioteca Inadaptados";
    poner_estado_detalle("ok");
    enfocar($("#detalle-nombre"));
  } else if (respuesta.status === 404 || respuesta.status === 422) {
    // 404: el libro no existe. 422: el id del enlace no es un número.
    $("#detalle-no-existe-codigo").textContent = respuesta.status;
    $("#detalle-no-existe-mensaje").textContent = texto_de_error(respuesta);
    poner_estado_detalle("no-existe");
    enfocar($("#detalle-no-existe h1"));
  } else {
    $("#detalle-error-mensaje").textContent = texto_de_error(respuesta);
    poner_estado_detalle("error");
    enfocar($("#detalle-error h1"));
  }
}

// ---------- Iniciar sesión ----------

function abrir_login() {
  mostrar_vista("login", "Iniciar sesión");
  const vencida = sessionStorage.getItem(CLAVE_AVISO) === "sesion-vencida";
  $("#login-aviso-vencida").hidden = !vencida;
  $("#login-aviso-texto").textContent = sessionStorage.getItem(CLAVE_BORRADOR)
    ? "Inicia sesión otra vez para seguir. Guardamos lo que estabas capturando."
    : "Inicia sesión otra vez para seguir.";
  $("#login-error").hidden = true;
  $("#login-clave").value = "";
  marcar_login([]);
  reiniciar_recomendador();
  enfocar($("#vista-login h1"));
}

function marcar_login(campos) {
  $("#login-correo").setAttribute("aria-invalid", campos.includes("username"));
  $("#login-clave").setAttribute("aria-invalid", campos.includes("password"));
}

function poner_enviando_login(enviando) {
  $("#login-correo").disabled = enviando;
  $("#login-clave").disabled = enviando;
  const boton = $("#login-enviar");
  boton.disabled = enviando;
  boton.setAttribute("aria-busy", enviando);
  boton.textContent = enviando ? "Iniciando sesión…" : "Iniciar sesión";
}

async function iniciar_sesion(evento) {
  evento.preventDefault();
  $("#login-error").hidden = true;
  marcar_login([]);

  // /login recibe un formulario (username y password), no JSON.
  const formulario = new URLSearchParams({
    username: $("#login-correo").value,
    password: $("#login-clave").value,
  });
  poner_enviando_login(true);
  const respuesta = await pedir("/login", { metodo: "POST", cuerpo: formulario });
  poner_enviando_login(false);

  if (respuesta.ok) {
    sessionStorage.setItem(CLAVE_TOKEN, respuesta.datos.access_token);
    sessionStorage.removeItem(CLAVE_AVISO);
    $("#login-clave").value = "";
    location.hash = "#/panel";
    return;
  }

  if (respuesta.status === 401) {
    marcar_login(["username", "password"]);
  } else if (respuesta.status === 422) {
    marcar_login(respuesta.datos.detail.map(campo_del_error));
  }
  $("#login-error-mensaje").textContent =
    respuesta.status === 0
      ? "No pudimos conectarnos. Revisa la conexión a internet y vuelve a intentarlo."
      : texto_de_error(respuesta);
  $("#login-error").hidden = false;
}

function alternar_clave() {
  const campo = $("#login-clave");
  const mostrar = campo.type === "password";
  campo.type = mostrar ? "text" : "password";
  $("#login-mostrar").textContent = mostrar ? "Ocultar" : "Mostrar";
  $("#login-mostrar").setAttribute("aria-pressed", mostrar);
}

// Una escritura respondió 401: el token venció o no sirve. De regreso al login.
function volver_a_login(borrador) {
  sessionStorage.removeItem(CLAVE_TOKEN);
  sessionStorage.setItem(CLAVE_AVISO, "sesion-vencida");
  if (borrador) {
    sessionStorage.setItem(CLAVE_BORRADOR, JSON.stringify(borrador));
  }
  location.hash = "#/login";
}

function cerrar_sesion() {
  sessionStorage.removeItem(CLAVE_TOKEN);
  sessionStorage.removeItem(CLAVE_AVISO);
  sessionStorage.removeItem(CLAVE_BORRADOR);
  location.hash = "#/login";
}

// ---------- Panel de la bibliotecaria ----------

function abrir_panel() {
  if (!sessionStorage.getItem(CLAVE_TOKEN)) {
    location.hash = "#/login";
    return;
  }
  mostrar_vista("panel", "Panel");

  const guardado = sessionStorage.getItem(CLAVE_BORRADOR);
  sessionStorage.removeItem(CLAVE_BORRADOR);
  if (guardado) {
    const borrador = JSON.parse(guardado);
    abrir_formulario(borrador.libro, borrador.valores);
  } else {
    mostrar_lista_del_panel();
    enfocar($("#panel-lista-vista h1"));
  }
  cargar_lista("panel");
}

function mostrar_lista_del_panel() {
  $("#panel-formulario-vista").hidden = true;
  $("#panel-lista-vista").hidden = false;
}

function mostrar_aviso(texto) {
  $("#panel-aviso-texto").textContent = texto;
  $("#panel-aviso").hidden = false;
}

function ocultar_aviso() {
  $("#panel-aviso").hidden = true;
}

// --- Formulario de alta y edición ---

function limpiar_errores_del_formulario() {
  $("#formulario-alerta").hidden = true;
  for (const campo of CAMPOS_DEL_LIBRO) {
    $(`#campo-${campo}`).removeAttribute("aria-invalid");
    $(`#error-${campo}`).hidden = true;
    $(`#error-${campo}`).textContent = "";
  }
}

function mostrar_alerta(titulo, texto) {
  $("#formulario-alerta-titulo").textContent = titulo;
  $("#formulario-alerta-texto").textContent = texto || "";
  $("#formulario-alerta-texto").hidden = !texto;
  $("#formulario-alerta").hidden = false;
}

function marcar_campo(campo, mensaje) {
  $(`#campo-${campo}`).setAttribute("aria-invalid", "true");
  const parrafo = $(`#error-${campo}`);
  parrafo.textContent = parrafo.textContent ? parrafo.textContent + " " + mensaje : mensaje;
  parrafo.hidden = false;
}

// libro: null para dar de alta. valores: lo capturado antes de que venciera la sesión.
async function abrir_formulario(libro, valores) {
  libro_en_edicion = libro;
  ocultar_aviso();
  limpiar_errores_del_formulario();
  $("#panel-lista-vista").hidden = true;
  $("#panel-formulario-vista").hidden = false;
  $("#formulario-titulo").textContent = libro ? "Editar libro" : "Dar de alta un libro";

  const inicial = valores || libro || { nombre: "", autor_id: "", editorial_id: "", categoria_id: "" };
  $("#campo-nombre").value = inicial.nombre;
  enfocar($("#formulario-titulo"));

  const errores = await cargar_auxiliares();
  llenar_select($("#campo-autor_id"), auxiliares.autores);
  llenar_select($("#campo-editorial_id"), auxiliares.editoriales);
  llenar_select($("#campo-categoria_id"), auxiliares.categorias);
  elegir($("#campo-autor_id"), inicial.autor_id ?? "");
  elegir($("#campo-editorial_id"), inicial.editorial_id ?? "");
  elegir($("#campo-categoria_id"), inicial.categoria_id ?? "");

  if (errores.autores || errores.editoriales || errores.categorias) {
    mostrar_alerta(
      "No pudimos cargar las listas de autores, editoriales y categorías.",
      errores.autores || errores.editoriales || errores.categorias
    );
  }
}

function numero_o_nulo(valor) {
  return valor === "" ? null : Number(valor);
}

async function guardar_libro(evento) {
  evento.preventDefault();
  limpiar_errores_del_formulario();

  // El nombre va tal cual: la API decide si está vacío o si son solo espacios.
  const libro = {
    nombre: $("#campo-nombre").value,
    autor_id: numero_o_nulo($("#campo-autor_id").value),
    editorial_id: numero_o_nulo($("#campo-editorial_id").value),
    categoria_id: numero_o_nulo($("#campo-categoria_id").value),
  };

  poner_guardando(true);
  const respuesta = libro_en_edicion
    ? await enviar_libro("/libros/" + libro_en_edicion.id, "PUT", libro)
    : await enviar_libro("/libros", "POST", libro);
  poner_guardando(false);

  if (respuesta.ok) {
    const guardado = respuesta.datos;
    mostrar_lista_del_panel();
    mostrar_aviso(
      libro_en_edicion
        ? "Se guardaron los cambios de «" + guardado.nombre + "»."
        : "Se dio de alta «" + guardado.nombre + "»."
    );
    libro_en_edicion = null;
    cargar_lista("panel");
    return;
  }

  if (respuesta.status === 401) {
    volver_a_login({ libro: libro_en_edicion, valores: libro });
  } else if (respuesta.status === 422 && respuesta.datos && Array.isArray(respuesta.datos.detail)) {
    mostrar_errores_422(respuesta.datos.detail);
  } else if (respuesta.status === 400) {
    await mostrar_error_400(respuesta, libro);
  } else if (respuesta.status === 404) {
    mostrar_alerta(texto_de_error(respuesta), "Vuelve a la lista: puede que alguien lo haya dado de baja.");
  } else if (respuesta.status === 0) {
    mostrar_alerta(
      "No se pudo guardar.",
      "Revisa la conexión a internet e inténtalo de nuevo. Lo que capturaste sigue aquí."
    );
  } else {
    mostrar_alerta("No se pudo guardar.", texto_de_error(respuesta));
  }
}

function mostrar_errores_422(detalle) {
  const sin_campo = [];
  for (const error of detalle) {
    const campo = campo_del_error(error);
    if (error.loc[0] === "body" && CAMPOS_DEL_LIBRO.includes(campo)) {
      marcar_campo(campo, traducir_error(error));
    } else {
      sin_campo.push(traducir_error(error));
    }
  }
  mostrar_alerta("No se guardó. Revisa el campo marcado.", sin_campo.join(" "));
  const primero = document.querySelector('#formulario-libro [aria-invalid="true"]');
  if (primero) {
    primero.focus();
  }
}

// 400: el autor, la editorial o la categoría ya no existe. Recargamos las listas y marcamos el que falta.
async function mostrar_error_400(respuesta, libro) {
  mostrar_alerta(
    texto_de_error(respuesta),
    "Actualizamos las listas. Vuelve a elegir autor, editorial y categoría y guarda otra vez."
  );
  await cargar_auxiliares(true);
  llenar_select($("#campo-autor_id"), auxiliares.autores);
  llenar_select($("#campo-editorial_id"), auxiliares.editoriales);
  llenar_select($("#campo-categoria_id"), auxiliares.categorias);
  if (!nombre_de(auxiliares.autores, libro.autor_id, null)) {
    marcar_campo("autor_id", "Ese autor ya no existe. Elige otro.");
  }
  if (!nombre_de(auxiliares.editoriales, libro.editorial_id, null)) {
    marcar_campo("editorial_id", "Esa editorial ya no existe. Elige otra.");
  }
  if (!nombre_de(auxiliares.categorias, libro.categoria_id, null)) {
    marcar_campo("categoria_id", "Esa categoría ya no existe. Elige otra.");
  }
}

function poner_guardando(guardando) {
  for (const campo of CAMPOS_DEL_LIBRO) {
    $(`#campo-${campo}`).disabled = guardando;
  }
  $("#formulario-cancelar").disabled = guardando;
  $("#formulario-volver").disabled = guardando;
  const boton = $("#formulario-guardar");
  boton.disabled = guardando;
  boton.setAttribute("aria-busy", guardando);
  boton.textContent = guardando ? "Guardando…" : "Guardar libro";
}

function cancelar_formulario() {
  libro_en_edicion = null;
  limpiar_errores_del_formulario();
  mostrar_lista_del_panel();
  enfocar($("#panel-lista-vista h1"));
}

// --- Dar de baja ---

function abrir_dialogo_baja(libro) {
  libro_a_borrar = libro;
  ocultar_aviso();
  const dialogo = $("#dialogo-baja");
  $("#dialogo-confirmar").hidden = false;
  $("#dialogo-bloqueada").hidden = true;
  dialogo.setAttribute("aria-labelledby", "dialogo-titulo");
  $("#dialogo-titulo").textContent = "¿Dar de baja «" + libro.nombre + "»?";
  $("#dialogo-datos").textContent =
    nombre_del_autor(libro.autor_id) + " · " + nombre_de_la_editorial(libro.editorial_id);
  $("#dialogo-error").hidden = true;
  poner_dando_de_baja(false);
  dialogo.showModal();
  $("#dialogo-cancelar").focus();
}

function poner_dando_de_baja(ocupado) {
  $("#dialogo-cancelar").disabled = ocupado;
  const boton = $("#dialogo-aceptar");
  boton.disabled = ocupado;
  boton.setAttribute("aria-busy", ocupado);
  boton.textContent = ocupado ? "Dando de baja…" : "Sí, dar de baja";
}

async function confirmar_baja() {
  const libro = libro_a_borrar;
  const dialogo = $("#dialogo-baja");
  $("#dialogo-error").hidden = true;
  poner_dando_de_baja(true);
  const respuesta = await pedir("/libros/" + libro.id, { metodo: "DELETE", con_token: true });
  poner_dando_de_baja(false);

  if (respuesta.ok) {
    dialogo.close();
    mostrar_aviso("Se dio de baja «" + libro.nombre + "».");
    // Si era el último libro de una página que no es la primera, regresamos una.
    const panel = listas.panel;
    if (panel.libros.length === 1 && panel.pagina > 1) {
      panel.pagina -= 1;
    }
    cargar_lista("panel");
  } else if (respuesta.status === 401) {
    dialogo.close();
    volver_a_login(null);
  } else if (respuesta.status === 409) {
    $("#dialogo-confirmar").hidden = true;
    $("#dialogo-bloqueada").hidden = false;
    dialogo.setAttribute("aria-labelledby", "dialogo-bloqueada-titulo");
    $("#dialogo-bloqueada-titulo").textContent = "No se puede dar de baja «" + libro.nombre + "».";
    $("#dialogo-bloqueada-mensaje").textContent = texto_de_error(respuesta);
    $("#dialogo-entendido").focus();
  } else {
    $("#dialogo-error-mensaje").textContent =
      respuesta.status === 0
        ? "No se pudo dar de baja. Revisa la conexión a internet y vuelve a intentarlo."
        : texto_de_error(respuesta);
    $("#dialogo-error").hidden = false;
  }
}

// --- Recomendar a un lector ---

function limpiar_recomendacion() {
  $("#recomendar-gusto").removeAttribute("aria-invalid");
  $("#recomendar-error-campo").hidden = true;
  $("#recomendar-error-campo").textContent = "";
  $("#recomendar-error").hidden = true;
  $("#recomendar-lista").hidden = true;
  $("#recomendar-lista").replaceChildren();
  $("#recomendar-estado").textContent = "";
}

// Al salir del panel (cerrar sesión o sesión vencida) la caja queda como nueva. Si había una
// recomendación en camino, su respuesta se ignora.
function reiniciar_recomendador() {
  peticion_recomendacion += 1;
  poner_pensando(false);
  limpiar_recomendacion();
  $("#recomendar-gusto").value = "";
}

function poner_pensando(pensando) {
  // readOnly y no disabled: así el campo no pierde el foco mientras esperamos.
  $("#recomendar-gusto").readOnly = pensando;
  const boton = $("#recomendar-enviar");
  boton.disabled = pensando;
  boton.setAttribute("aria-busy", pensando);
  boton.textContent = pensando ? "Pensando…" : "Recomendar";
}

function marcar_gusto(mensaje) {
  $("#recomendar-gusto").setAttribute("aria-invalid", "true");
  $("#recomendar-error-campo").textContent = mensaje;
  $("#recomendar-error-campo").hidden = false;
  $("#recomendar-gusto").focus();
}

function mostrar_error_de_recomendacion(texto) {
  $("#recomendar-error-mensaje").textContent = texto;
  $("#recomendar-error").hidden = false;
}

function pintar_recomendaciones(recomendaciones) {
  if (recomendaciones.length === 0) {
    $("#recomendar-estado").textContent =
      "No encontramos en el catálogo un libro para eso. Prueba a describirlo de otra forma.";
    return;
  }
  $("#recomendar-estado").textContent =
    recomendaciones.length === 1 ? "1 libro recomendado." : `${recomendaciones.length} libros recomendados.`;

  const filas = recomendaciones.map((recomendacion) => {
    const fila = document.createElement("li");
    fila.className = "recomendacion";
    const encabezado = document.createElement("div");
    encabezado.className = "recomendacion-encabezado";
    const nombre = document.createElement("span");
    nombre.className = "fila-nombre";
    nombre.textContent = recomendacion.nombre;
    const id = document.createElement("span");
    id.className = "fila-id";
    id.textContent = "ID " + recomendacion.libro_id;
    encabezado.append(nombre, id);
    const motivo = document.createElement("p");
    motivo.className = "recomendacion-motivo";
    motivo.textContent = recomendacion.motivo;
    fila.append(encabezado, motivo);
    return fila;
  });
  $("#recomendar-lista").replaceChildren(...filas);
  $("#recomendar-lista").hidden = false;
}

async function pedir_recomendacion(evento) {
  evento.preventDefault();
  limpiar_recomendacion();
  const peticion = ++peticion_recomendacion;

  // El texto va tal cual: la API decide si es muy corto, muy largo o solo espacios.
  const gusto = $("#recomendar-gusto").value;
  poner_pensando(true);
  $("#recomendar-estado").textContent = "Pensando…";
  const respuesta = await pedir("/recomendaciones", {
    metodo: "POST",
    con_token: true,
    encabezados: { "Content-Type": "application/json" },
    cuerpo: JSON.stringify({ gusto: gusto }),
  });
  if (peticion !== peticion_recomendacion) {
    return;  // la caja se reinició mientras esperábamos
  }
  poner_pensando(false);
  $("#recomendar-estado").textContent = "";

  if (respuesta.ok) {
    pintar_recomendaciones(respuesta.datos);
  } else if (respuesta.status === 401) {
    volver_a_login(null);
  } else if (respuesta.status === 422 && respuesta.datos && Array.isArray(respuesta.datos.detail)) {
    marcar_gusto(respuesta.datos.detail.map(traducir_error).join(" "));
  } else {
    // 404 (catálogo vacío), 502, 503 y 504 traen un mensaje claro de la API: lo mostramos tal cual.
    mostrar_error_de_recomendacion(texto_de_error(respuesta));
  }
}

// ---------- Eventos ----------

function libro_de_la_fila(boton) {
  const id = Number(boton.closest("li").dataset.id);
  return listas.panel.libros.find((libro) => libro.id === id);
}

function conectar_lista(cual) {
  $(`#${cual}-autor`).addEventListener("change", (evento) => {
    cambiar_filtro(cual, evento.target.value);
  });
  pintar_esqueleto(cual);

  // Un solo escucha para todos los botones de la vista, según su data-accion.
  $(`#vista-${cual}`).addEventListener("click", (evento) => {
    const boton = evento.target.closest("[data-accion]");
    if (!boton) return;
    switch (boton.dataset.accion) {
      case "quitar-filtro":
        cambiar_filtro(cual, "");
        break;
      case "reintentar":
        cargar_lista(cual);
        break;
      case "anterior":
        cambiar_pagina(cual, -1);
        break;
      case "siguiente":
        cambiar_pagina(cual, 1);
        break;
      case "alta":
        abrir_formulario(null, null);
        break;
      case "editar":
        abrir_formulario(libro_de_la_fila(boton), null);
        break;
      case "baja":
        abrir_dialogo_baja(libro_de_la_fila(boton));
        break;
    }
  });
}

function conectar_eventos() {
  conectar_lista("catalogo");
  conectar_lista("panel");

  $("#detalle-reintentar").addEventListener("click", () => abrir_detalle(id_del_detalle));

  $("#login-formulario").addEventListener("submit", iniciar_sesion);
  $("#login-mostrar").addEventListener("click", alternar_clave);
  $("#nav-salir").addEventListener("click", cerrar_sesion);

  $("#panel-aviso-cerrar").addEventListener("click", ocultar_aviso);
  $("#formulario-libro").addEventListener("submit", guardar_libro);
  $("#formulario-cancelar").addEventListener("click", cancelar_formulario);
  $("#formulario-volver").addEventListener("click", cancelar_formulario);
  $("#recomendar-formulario").addEventListener("submit", pedir_recomendacion);

  $("#dialogo-cancelar").addEventListener("click", () => $("#dialogo-baja").close());
  $("#dialogo-entendido").addEventListener("click", () => $("#dialogo-baja").close());
  $("#dialogo-aceptar").addEventListener("click", confirmar_baja);
  // Mientras se da de baja, Escape no cierra el diálogo.
  $("#dialogo-baja").addEventListener("cancel", (evento) => {
    if ($("#dialogo-aceptar").disabled) evento.preventDefault();
  });

  window.addEventListener("hashchange", al_cambiar_ruta);
}

conectar_eventos();
al_cambiar_ruta();
