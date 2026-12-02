# Biblioteca · Tarea 4

Catálogo de libros con inicio de sesión, registro, listado, búsqueda, edición y eliminación. La versión web reutiliza las operaciones SQLite del catálogo de consola desarrollado para la Tarea 3. Las dos interfaces comparten el mismo esquema y archivo de base de datos.

## Abrir el catálogo

Requisitos: Python 3.10 o posterior y Google Chrome o Microsoft Edge. Los ejemplos usan PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Abre **http://127.0.0.1:5000**. Usa el usuario de demostración `bibliotecario` y la contraseña `Libro123`. Para utilizar la interfaz de consola, ejecuta `python biblioteca.py --help`.

## Ejecutar las pruebas

```powershell
.\.venv\Scripts\python.exe pruebas_selenium.py
```

La suite inicia una instancia local de la aplicación en un puerto libre, crea una base SQLite temporal y usa Selenium WebDriver para comprobar los resultados visibles. Cada escenario comienza con sesiones y registros reiniciados. El código de salida es 1 si alguna prueba falla.

| Historia | Flujo | Escenarios |
| --- | --- | --- |
| HU01 | Iniciar sesión | HU01-01 a HU01-03 |
| HU02 | Registrar un libro | HU02-01 a HU02-03 |
| HU03 | Consultar y buscar libros | HU03-01 a HU03-03 |
| HU04 | Editar un libro | HU04-01 a HU04-03 |
| HU05 | Eliminar un libro | HU05-01 a HU05-03 |

Para ejecutar con Microsoft Edge, agrega `--navegador edge`. Selenium Manager localiza o descarga el controlador correspondiente. Si cuentas con un controlador compatible instalado, puedes usar `--controlador "C:\ruta\chromedriver.exe"`.

### Evidencia de ejecución

El [reporte HTML](evidencias/reporte.html) enlaza las [capturas de Selenium](evidencias/capturas). Para leer el reporte con sus enlaces, abre `evidencias/reporte.html` en el navegador desde una copia local del repositorio. La suite guarda al menos una captura por escenario cuando puede comunicarse con el navegador.

Para ver el navegador durante una demostración y guardar la nueva ejecución en otra carpeta:

```powershell
.\.venv\Scripts\python.exe pruebas_selenium.py --visible --pausa 0.8 --salida demo/evidencias
```
