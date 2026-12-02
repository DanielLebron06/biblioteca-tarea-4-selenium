"""Pruebas funcionales de la biblioteca en un navegador real con Selenium."""

import argparse
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from threading import Thread

from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.support import expected_conditions as esperado
from selenium.webdriver.support.ui import WebDriverWait
from werkzeug.serving import WSGIRequestHandler, make_server

import catalogo
from app import crear_app
from reporte import escribir_reporte


USUARIO = "bibliotecario"
CLAVE = "Libro123"
MAÑOSA = ("La mañosa", "Juan Bosch")
VEINTE = ("Veinte poemas de amor", "Pablo Neruda")


class ServidorSilencioso(WSGIRequestHandler):
    def log_request(self, code="-", size="-"):
        pass


@contextmanager
def servidor(ruta_db):
    app = crear_app(ruta_db)
    http = make_server("127.0.0.1", 0, app, threaded=True, request_handler=ServidorSilencioso)
    hilo = Thread(target=http.serve_forever, daemon=True)
    hilo.start()
    try:
        yield f"http://127.0.0.1:{http.server_port}"
    finally:
        http.shutdown()
        hilo.join()
        http.server_close()


def abrir_navegador(args):
    if args.navegador == "edge":
        opciones, servicio, navegador = webdriver.EdgeOptions(), EdgeService, webdriver.Edge
    else:
        opciones, servicio, navegador = webdriver.ChromeOptions(), ChromeService, webdriver.Chrome
    if not args.visible:
        opciones.add_argument("--headless")
    opciones.add_argument("--window-size=1280,900")
    opciones.add_argument("--no-first-run")
    opciones.add_experimental_option("prefs", {
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
        "profile.password_manager_leak_detection": False,
    })
    if args.binario:
        opciones.binary_location = args.binario
    if args.controlador:
        return navegador(options=opciones, service=servicio(executable_path=args.controlador))
    return navegador(options=opciones)


class BibliotecaSelenium(unittest.TestCase):
    def setUp(self):
        self.capturas = []
        self.addCleanup(self.capturar, "resultado")
        self.browser.get(self.url + "/login")
        self.browser.delete_all_cookies()
        with catalogo.abrir(self.db) as db:
            db.execute("DELETE FROM libros")
        self.browser.get(self.url + "/login")

    def capturar(self, etapa):
        if self.pausa:
            time.sleep(self.pausa)
        nombre = f"{self._testMethodName[5:12].replace('_', '-')}-{etapa}.png"
        ruta = self.salida / "capturas" / nombre
        if not self.browser.save_screenshot(str(ruta)):
            self.fail(f"No se pudo guardar la captura {nombre}.")
        self.capturas.append(f"capturas/{nombre}")

    def ver(self, selector):
        return WebDriverWait(self.browser, 8, ignored_exceptions=(StaleElementReferenceException,)).until(
            esperado.visibility_of_element_located((By.CSS_SELECTOR, selector))
        )

    def navegar(self, accion):
        documento = self.browser.find_element(By.TAG_NAME, "html")
        accion()
        WebDriverWait(self.browser, 8).until(esperado.staleness_of(documento))

    def pulsar(self, selector):
        self.navegar(self.ver(selector).click)

    def pulsar_enlace(self, texto):
        enlace = self.browser.find_element(By.LINK_TEXT, texto)
        self.navegar(enlace.click)

    def rellenar(self, selector, texto):
        campo = self.ver(selector)
        campo.clear()
        if texto:
            campo.send_keys(texto)

    def comprobar(self, selector, texto):
        self.assertEqual(self.ver(selector).text, texto)

    def iniciar_sesion(self, clave=CLAVE):
        self.rellenar("#usuario", USUARIO)
        self.rellenar("#clave", clave)
        self.pulsar("#login button")

    def preparar_libros(self, *libros):
        with catalogo.abrir(self.db) as db:
            ids = [catalogo.crear(db, *libro) for libro in libros]
        self.iniciar_sesion()
        self.comprobar("h1", "Catálogo de libros")
        return ids

    def comprobar_fila(self, identificador, libro):
        fila = self.ver(f"#libro-{identificador}")
        celdas = fila.find_elements(By.TAG_NAME, "td")
        self.assertEqual([celda.text for celda in celdas[:3]], [str(identificador), *libro])

    def comprobar_catalogo(self, *libros):
        filas = self.ver("#libros").find_elements(By.TAG_NAME, "tr")
        pares = [tuple(celda.text for celda in fila.find_elements(By.TAG_NAME, "td")[1:3])
                 for fila in filas]
        self.assertEqual(pares, list(libros))

    def guardar_libro(self, titulo, autor):
        self.rellenar("#titulo", titulo)
        self.rellenar("#autor", autor)
        self.pulsar("#form-libro button")

    def buscar(self, texto):
        self.rellenar("#q", texto)
        self.pulsar("#busqueda button")

    def accion(self, identificador, texto):
        fila = self.ver(f"#libro-{identificador}")
        self.navegar(fila.find_element(By.LINK_TEXT, texto).click)

    def test_HU01_01_login_correcto(self):
        """Camino feliz | Credenciales correctas y acceso persistente al catálogo."""
        self.iniciar_sesion()
        self.comprobar("h1", "Catálogo de libros")
        self.navegar(self.browser.refresh)
        self.comprobar("#vacio", "El catálogo está vacío.")

    def test_HU01_02_login_incorrecto(self):
        """Negativa | Clave errónea y catálogo restringido sin sesión."""
        self.iniciar_sesion("Incorrecta123")
        self.comprobar("#error", "Usuario o contraseña incorrectos.")
        self.capturar("rechazo")
        self.browser.get(self.url + "/")
        WebDriverWait(self.browser, 5).until(esperado.url_to_be(self.url + "/login"))
        self.comprobar("h1", "Iniciar sesión")
        self.assertFalse(self.browser.find_elements(By.ID, "nuevo"))

    def test_HU01_03_login_limite(self):
        """Límites | Una clave de 7 caracteres se rechaza y la clave válida de 8 ingresa."""
        self.iniciar_sesion(CLAVE[:-1])
        self.comprobar("#error", "Escribe el usuario y una contraseña de al menos 8 caracteres.")
        self.capturar("7-caracteres")
        self.iniciar_sesion(CLAVE)
        self.comprobar("h1", "Catálogo de libros")

    def test_HU02_01_crear_libro(self):
        """Camino feliz | Guardar título y autor y ver el nuevo libro al recargar."""
        self.preparar_libros()
        self.pulsar("#nuevo")
        self.guardar_libro(*MAÑOSA)
        self.comprobar("#aviso", "Libro registrado.")
        self.navegar(self.browser.refresh)
        self.comprobar_catalogo(MAÑOSA)

    def test_HU02_02_crear_sin_titulo(self):
        """Negativa | Rechazar título vacío y conservar vacío el catálogo."""
        self.preparar_libros()
        self.pulsar("#nuevo")
        self.guardar_libro("", MAÑOSA[1])
        self.comprobar("#error-titulo", "El título debe tener entre 1 y 80 caracteres.")
        self.capturar("titulo-vacio")
        self.pulsar_enlace("Cancelar")
        self.comprobar("#vacio", "El catálogo está vacío.")

    def test_HU02_03_limites_de_registro(self):
        """Límites | Rechazar un título de 81 y guardar uno de 80 con un autor de 1."""
        self.preparar_libros()
        self.pulsar("#nuevo")
        self.guardar_libro("T" * 81, "A")
        self.comprobar("#error-titulo", "El título debe tener entre 1 y 80 caracteres.")
        self.capturar("81-caracteres")
        self.guardar_libro("T" * 80, "A")
        self.comprobar("#aviso", "Libro registrado.")
        self.comprobar_catalogo(("T" * 80, "A"))

    def test_HU03_01_buscar_autor(self):
        """Camino feliz | La búsqueda parcial por autor ignora mayúsculas y filtra filas."""
        buscado, _ = self.preparar_libros(MAÑOSA, VEINTE)
        self.buscar("bOsCh")
        self.comprobar_fila(buscado, MAÑOSA)
        self.comprobar_catalogo(MAÑOSA)

    def test_HU03_02_busqueda_sin_resultados(self):
        """Negativa | Mostrar el estado sin coincidencias y recuperar el listado."""
        self.preparar_libros(MAÑOSA)
        self.buscar("un título inexistente")
        self.comprobar("#vacio", "No se encontraron coincidencias.")
        self.assertFalse(self.browser.find_elements(By.CSS_SELECTOR, "#libros tr"))
        self.capturar("sin-resultados")
        self.pulsar_enlace("Ver todos")
        self.comprobar_catalogo(MAÑOSA)

    def test_HU03_03_limites_de_busqueda(self):
        """Límites | Rechazar 81 caracteres y encontrar el título exacto de 80."""
        titulo = "A" * 80
        buscado, _ = self.preparar_libros((titulo, "Autor de prueba"), MAÑOSA)
        self.buscar("A" * 81)
        self.comprobar("#error", "La búsqueda debe tener entre 1 y 80 caracteres.")
        self.capturar("81-caracteres")
        self.buscar(titulo)
        self.comprobar_fila(buscado, (titulo, "Autor de prueba"))
        self.comprobar_catalogo((titulo, "Autor de prueba"))

    def test_HU04_01_editar_libro(self):
        """Camino feliz | Cambiar el título del libro y mantener su ID y autor."""
        (identificador,) = self.preparar_libros(MAÑOSA)
        self.accion(identificador, "Editar")
        self.assertEqual(self.ver("#titulo").get_attribute("value"), MAÑOSA[0])
        self.guardar_libro("La Mañosa (edición revisada)", MAÑOSA[1])
        self.comprobar("#aviso", "Libro actualizado.")
        self.navegar(self.browser.refresh)
        self.comprobar_fila(identificador, ("La Mañosa (edición revisada)", MAÑOSA[1]))

    def test_HU04_02_editar_sin_autor(self):
        """Negativa | Rechazar autor de solo espacios y conservar el libro original."""
        (identificador,) = self.preparar_libros(MAÑOSA)
        self.accion(identificador, "Editar")
        self.guardar_libro("Título no guardado", "   ")
        self.comprobar("#error-autor", "El autor debe tener entre 1 y 80 caracteres.")
        self.capturar("autor-vacio")
        self.pulsar_enlace("Cancelar")
        self.comprobar_fila(identificador, MAÑOSA)

    def test_HU04_03_limites_de_edicion(self):
        """Límites | Rechazar un autor de 81 y guardar uno de 80 con un título de 1."""
        (identificador,) = self.preparar_libros(MAÑOSA)
        self.accion(identificador, "Editar")
        self.guardar_libro("L", "A" * 81)
        self.comprobar("#error-autor", "El autor debe tener entre 1 y 80 caracteres.")
        self.capturar("81-caracteres")
        self.guardar_libro("L", "A" * 80)
        self.comprobar("#aviso", "Libro actualizado.")
        self.comprobar_fila(identificador, ("L", "A" * 80))

    def test_HU05_01_eliminar_libro(self):
        """Camino feliz | Confirmar la eliminación de un libro y conservar el otro."""
        borrar, conservar = self.preparar_libros(MAÑOSA, VEINTE)
        self.accion(borrar, "Eliminar")
        self.comprobar("h1", "Eliminar libro")
        self.pulsar("#confirmar button")
        self.comprobar("#aviso", "Libro «La mañosa» eliminado.")
        self.navegar(self.browser.refresh)
        self.assertFalse(self.browser.find_elements(By.ID, f"libro-{borrar}"))
        self.comprobar_fila(conservar, VEINTE)

    def test_HU05_02_cancelar_eliminacion(self):
        """Negativa | Cancelar en la confirmación y comprobar que el registro sigue."""
        (identificador,) = self.preparar_libros(MAÑOSA)
        self.accion(identificador, "Eliminar")
        self.comprobar("h1", "Eliminar libro")
        self.capturar("confirmacion")
        self.pulsar_enlace("Cancelar")
        self.comprobar_fila(identificador, MAÑOSA)

    def test_HU05_03_eliminar_ultimo_libro(self):
        """Límites | Eliminar el último libro y comprobar que el catálogo queda vacío."""
        (identificador,) = self.preparar_libros(MAÑOSA)
        self.accion(identificador, "Eliminar")
        self.pulsar("#confirmar button")
        self.comprobar("#aviso", "Libro «La mañosa» eliminado.")
        self.navegar(self.browser.refresh)
        self.comprobar("#vacio", "El catálogo está vacío.")
        self.assertFalse(self.browser.find_elements(By.CSS_SELECTOR, "#libros tr"))


class ResultadoSelenium(unittest.TextTestResult):
    def __init__(self, *args):
        super().__init__(*args)
        self.escenarios = []

    def startTest(self, prueba):
        super().startTest(prueba)
        self.inicio = time.perf_counter()

    def stopTest(self, prueba):
        detalles = [detalle for caso, detalle in self.failures + self.errors if caso == prueba]
        metodo = prueba.id().rsplit(".", 1)[-1]
        historia, caso, _ = metodo.removeprefix("test_").split("_", 2)
        tipo, nombre = prueba.shortDescription().split(" | ", 1)
        self.escenarios.append({
            "caso": f"{historia}-{caso}",
            "tipo": tipo,
            "nombre": nombre,
            "duracion": time.perf_counter() - self.inicio,
            "detalle": "\n".join(detalles),
            "capturas": prueba.capturas,
        })
        super().stopTest(prueba)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--navegador", choices=["chrome", "edge"], default="chrome")
    parser.add_argument("--visible", action="store_true", help="Muestra el navegador durante la ejecución.")
    parser.add_argument("--pausa", type=float, default=0, help="Segundos de pausa antes de cada captura.")
    parser.add_argument("--binario", help="Ruta al ejecutable del navegador, si no está en la ruta habitual.")
    parser.add_argument("--controlador", help="Ruta a ChromeDriver o Edge WebDriver, si se instaló manualmente.")
    parser.add_argument("--salida", type=Path, default=Path("evidencias"))
    args = parser.parse_args()
    if args.pausa < 0:
        parser.error("--pausa debe ser igual o mayor que cero.")

    args.salida = args.salida.resolve()
    (args.salida / "capturas").mkdir(parents=True, exist_ok=True)
    fecha = datetime.now().astimezone()
    with tempfile.TemporaryDirectory(prefix="biblioteca-selenium-") as temporal:
        db = Path(temporal) / "pruebas.sqlite3"
        with servidor(db) as url, abrir_navegador(args) as browser:
            browser.set_page_load_timeout(20)
            capacidades = browser.capabilities
            navegador = f"{capacidades['browserName']} {capacidades['browserVersion']}"
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(BibliotecaSelenium)
            for prueba in suite:
                prueba.url = url
                prueba.db = db
                prueba.browser = browser
                prueba.salida = args.salida
                prueba.pausa = args.pausa
            runner = unittest.TextTestRunner(verbosity=2, resultclass=ResultadoSelenium)
            resultado = runner.run(suite)
            archivo = escribir_reporte(args.salida, fecha, navegador, resultado.escenarios)
            print(f"Reporte HTML: {archivo}")
            return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
