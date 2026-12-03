"""Pruebas sin dependencias externas para el empaquetador de código."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools.empaquetar_fuentes import construir_paquete, debe_excluir


class PruebasEmpaquetadoSeguro(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.proyecto = self.base / 'proyecto_prueba'
        self.proyecto.mkdir()
        (self.proyecto / 'manage.py').write_text('print("prueba")\n', encoding='utf-8')
        (self.proyecto / 'apps').mkdir()
        (self.proyecto / 'apps' / 'models.py').write_text('class Ejemplo: pass\n', encoding='utf-8')
        (self.proyecto / 'apps' / '__pycache__').mkdir()
        (self.proyecto / 'apps' / '__pycache__' / 'models.pyc').write_bytes(b'bytes')
        (self.proyecto / '.git').mkdir()
        (self.proyecto / '.git' / 'config').write_text('no empaquetar')
        (self.proyecto / '.env').write_text('NUNCA_EMPAQUETAR')
        (self.proyecto / '.env.production').write_text('NUNCA_EMPAQUETAR')
        (self.proyecto / '.env.example').write_text('SECRET_KEY=CAMBIAR\n')
        (self.proyecto / 'scweb_sessions.sqlite3').write_bytes(b'NO')
        (self.proyecto / 'datos.csv').write_bytes(b'NO')
        (self.proyecto / 'llave.pem').write_bytes(b'NO')
        (self.proyecto / 'requirements.txt').write_text('Django\n')

    def tearDown(self):
        self.temp.cleanup()

    def test_incluye_codigo_y_excluye_secretos_y_datos(self):
        destino = self.base / 'salida' / 'fuentes.zip'
        resultado = construir_paquete(self.proyecto, destino)
        self.assertTrue(destino.exists())
        self.assertGreater(resultado['omitidos'], 0)
        with ZipFile(destino) as z:
            nombres = set(z.namelist())
            self.assertIn('proyecto_prueba/manage.py', nombres)
            self.assertIn('proyecto_prueba/apps/models.py', nombres)
            self.assertIn('proyecto_prueba/.env.example', nombres)
            self.assertIn('proyecto_prueba/MANIFEST_ARCHIVOS_SHA256.txt', nombres)
            for prohibido in ('.env', '.env.production', '.git/config',
                              'scweb_sessions.sqlite3', 'datos.csv', 'llave.pem',
                              'apps/__pycache__/models.pyc'):
                self.assertNotIn(f'proyecto_prueba/{prohibido}', nombres)

    def test_no_permite_generar_zip_dentro_del_codigo(self):
        with self.assertRaises(ValueError):
            construir_paquete(self.proyecto, self.proyecto / 'fuentes.zip')

    def test_valida_manage_py_y_extension(self):
        (self.proyecto / 'manage.py').unlink()
        with self.assertRaises(ValueError):
            construir_paquete(self.proyecto, self.base / 'fuentes.zip')
        (self.proyecto / 'manage.py').write_text('ok')
        with self.assertRaises(ValueError):
            construir_paquete(self.proyecto, self.base / 'fuentes.txt')

    def test_exclusion_directa(self):
        self.assertTrue(debe_excluir(Path('.git/HEAD')))
        self.assertTrue(debe_excluir(Path('scweb_sessions.sqlite3')))
        self.assertTrue(debe_excluir(Path('.env.local')))
        self.assertFalse(debe_excluir(Path('.env.example')))
        self.assertFalse(debe_excluir(Path('apps/ventas/models.py')))


if __name__ == '__main__':
    unittest.main()
