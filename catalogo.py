"""Operaciones SQLite compartidas por la consola y la web."""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


DB_PREDETERMINADA = Path(__file__).with_name("catalogo.sqlite3")


@contextmanager
def abrir(ruta):
    with closing(sqlite3.connect(ruta)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS libros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL CHECK(length(trim(titulo)) > 0),
                autor TEXT NOT NULL CHECK(length(trim(autor)) > 0)
            )
        """)
        yield db


def crear(db, titulo, autor):
    fila = db.execute("INSERT INTO libros (titulo, autor) VALUES (?, ?)", (titulo, autor))
    return fila.lastrowid


def listar(db):
    return db.execute("SELECT id, titulo, autor FROM libros ORDER BY id").fetchall()


def consultar(db, identificador):
    fila = db.execute("SELECT id, titulo, autor FROM libros WHERE id = ?", (identificador,))
    return fila.fetchone()


def editar(db, identificador, titulo, autor):
    cursor = db.execute("""
        UPDATE libros SET titulo = COALESCE(?, titulo), autor = COALESCE(?, autor)
        WHERE id = ?
    """, (titulo, autor, identificador))
    return cursor.rowcount > 0


def eliminar(db, identificador):
    return db.execute("DELETE FROM libros WHERE id = ?", (identificador,)).rowcount > 0


def buscar(db, termino):
    db.create_function("plegar", 1, str.casefold)
    termino = termino.casefold()
    return db.execute("""
        SELECT id, titulo, autor FROM libros
        WHERE instr(plegar(titulo), ?) > 0 OR instr(plegar(autor), ?) > 0
        ORDER BY id
    """, (termino, termino)).fetchall()
