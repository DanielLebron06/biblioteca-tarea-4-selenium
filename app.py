"""Interfaz web local para administrar el catálogo de libros."""

from secrets import compare_digest, token_hex

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

import catalogo


USUARIO_DEMO = "bibliotecario"
CLAVE_DEMO = "Libro123"
MIN_CLAVE = 8
MAX_TEXTO = 80


def crear_app(ruta_db=catalogo.DB_PREDETERMINADA):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=token_hex(32), SESSION_COOKIE_SAMESITE="Lax")
    with catalogo.abrir(ruta_db):
        pass

    @app.context_processor
    def contexto():
        if "csrf" not in session:
            session["csrf"] = token_hex(32)
        return {"csrf": session["csrf"], "max_texto": MAX_TEXTO}

    @app.before_request
    def verificar_sesion():
        if request.endpoint not in {"login", "static"} and not session.get("usuario"):
            return redirect(url_for("login"))
        if request.method == "POST":
            token = session.get("csrf")
            recibido = request.form.get("csrf", "")
            if not token or not compare_digest(token.encode(), recibido.encode()):
                abort(400)

    @app.after_request
    def limitar_cache(respuesta):
        if request.endpoint != "static":
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if session.get("usuario"):
            return redirect(url_for("inicio"))
        usuario = request.form.get("usuario", "").strip()
        error = ""
        if request.method == "POST":
            clave = request.form.get("clave", "")
            if not usuario or len(clave) < MIN_CLAVE:
                error = "Escribe el usuario y una contraseña de al menos 8 caracteres."
            elif usuario != USUARIO_DEMO or not compare_digest(clave.encode(), CLAVE_DEMO.encode()):
                error = "Usuario o contraseña incorrectos."
            else:
                session.clear()
                session["usuario"] = USUARIO_DEMO
                return redirect(url_for("inicio"), code=303)
        return render_template("biblioteca.html", modo="login", usuario=usuario, error=error)

    @app.post("/salir")
    def salir():
        session.clear()
        return redirect(url_for("login"), code=303)

    @app.get("/")
    def inicio():
        busqueda = request.args.get("q")
        consulta = busqueda.strip() if busqueda is not None else ""
        error = ""
        with catalogo.abrir(ruta_db) as db:
            if busqueda is None:
                libros = catalogo.listar(db)
            elif not 1 <= len(consulta) <= MAX_TEXTO:
                error = "La búsqueda debe tener entre 1 y 80 caracteres."
                libros = []
            else:
                libros = catalogo.buscar(db, consulta)
        return render_template(
            "biblioteca.html", modo="catalogo", libros=libros, busqueda=busqueda, error=error
        )

    def formulario_libro(identificador=None):
        with catalogo.abrir(ruta_db) as db:
            libro = catalogo.consultar(db, identificador) if identificador is not None else None
            if identificador is not None and libro is None:
                abort(404)
            titulo, autor = libro[1:] if libro else ("", "")
            errores = {}
            if request.method == "POST":
                titulo = request.form.get("titulo", "").strip()
                autor = request.form.get("autor", "").strip()
                for campo, valor in (("titulo", titulo), ("autor", autor)):
                    if not 1 <= len(valor) <= MAX_TEXTO:
                        etiqueta = "El título" if campo == "titulo" else "El autor"
                        errores[campo] = f"{etiqueta} debe tener entre 1 y 80 caracteres."
                if not errores:
                    if libro:
                        if not catalogo.editar(db, identificador, titulo, autor):
                            abort(404)
                        flash("Libro actualizado.")
                    else:
                        catalogo.crear(db, titulo, autor)
                        flash("Libro registrado.")
                    return redirect(url_for("inicio"), code=303)
        return render_template(
            "biblioteca.html", modo="libro", identificador=identificador,
            titulo=titulo, autor=autor, errores=errores,
        )

    @app.route("/libros/nuevo", methods=["GET", "POST"])
    def nuevo():
        return formulario_libro()

    @app.route("/libros/<int:identificador>/editar", methods=["GET", "POST"])
    def editar(identificador):
        return formulario_libro(identificador)

    @app.route("/libros/<int:identificador>/eliminar", methods=["GET", "POST"])
    def eliminar(identificador):
        with catalogo.abrir(ruta_db) as db:
            libro = catalogo.consultar(db, identificador)
            if libro is None:
                abort(404)
            if request.method == "POST":
                if not catalogo.eliminar(db, identificador):
                    abort(404)
                flash(f"Libro «{libro[1]}» eliminado.")
                return redirect(url_for("inicio"), code=303)
        return render_template("biblioteca.html", modo="eliminar", libro=libro)

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("biblioteca.html", modo="404"), 404

    return app


if __name__ == "__main__":
    crear_app().run(host="127.0.0.1", port=5000)
