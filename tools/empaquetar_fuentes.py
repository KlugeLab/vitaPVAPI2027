"""Crea un ZIP de código fuente filtrado para Vita Suite.

Uso (desde la carpeta que contiene manage.py):
    python tools/empaquetar_fuentes.py --output ../dist/vita_codigo.zip

Solo comprueba rutas/extensiones, NO inspecciona secretos embebidos en texto.
No modifica el proyecto ni borra datos de las instalaciones.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import zipfile

CARPETAS_EXCLUIDAS = {
    '.git', '.venv', 'venv', 'env', '__pycache__', '.pytest_cache',
    '.mypy_cache', '.tox', '.idea', '.vscode', 'node_modules',
    'staticfiles', 'media', 'backups', 'respaldos', 'logs',
}
EXTENSIONES_EXCLUIDAS = {
    '.pyc', '.pyo', '.sqlite3', '.sqlite', '.db', '.dump', '.backup',
    '.bak', '.log', '.key', '.pem', '.p12', '.pfx', '.jks', '.keystore',
    '.xls', '.xlsx', '.csv', '.zip', '.tar', '.gz', '.7z', '.rar',
}
ARCHIVOS_EXCLUIDOS = {
    '.env', '.DS_Store', 'Thumbs.db', 'sessionid', 'id_rsa', 'id_ed25519',
}


def debe_excluir(path: Path) -> bool:
    """Devuelve True si la ruta no debe aparecer en un paquete de fuentes."""
    nombre = path.name
    if any(p in CARPETAS_EXCLUIDAS for p in path.parts):
        return True
    if nombre in ARCHIVOS_EXCLUIDOS or nombre.endswith('~'):
        return True
    if nombre.startswith('.env') and nombre != '.env.example':
        return True
    if path.suffix.lower() in EXTENSIONES_EXCLUIDAS:
        return True
    return False


def construir_paquete(origen: Path, destino: Path) -> dict:
    origen = origen.resolve(strict=True)
    destino = destino.resolve(strict=False)
    if not (origen / 'manage.py').is_file():
        raise ValueError('El directorio de origen debe contener manage.py.')
    if destino == origen or origen in destino.parents:
        raise ValueError('El ZIP debe generarse FUERA del directorio de código.')
    if destino.suffix.lower() != '.zip':
        raise ValueError('La ruta de salida debe terminar en .zip')
    destino.parent.mkdir(parents=True, exist_ok=True)
    # Nunca seguir enlaces simbólicos, incluso si su destino está fuera del repositorio.
    incluidos = []
    omitidos = 0
    for carpeta, subcarpetas, nombres in os.walk(origen, topdown=True, followlinks=False):
        actual = Path(carpeta)
        subcarpetas_filtradas = []
        for nombre in sorted(subcarpetas):
            d = actual / nombre
            if d.is_symlink() or debe_excluir(d.relative_to(origen)):
                omitidos += 1
            else:
                subcarpetas_filtradas.append(nombre)
        subcarpetas[:] = subcarpetas_filtradas
        for nombre in sorted(nombres):
            archivo = actual / nombre
            relativo = archivo.relative_to(origen)
            if archivo.is_symlink() or not archivo.is_file() or debe_excluir(relativo):
                omitidos += 1
                continue
            incluidos.append((archivo, relativo))
    manifiesto = []
    with zipfile.ZipFile(destino, 'w', compression=zipfile.ZIP_DEFLATED) as salida:
        for archivo, relativo in sorted(incluidos, key=lambda v: v[1].as_posix()):
            datos = archivo.read_bytes()
            ruta_zip = (Path(origen.name) / relativo).as_posix()
            salida.writestr(ruta_zip, datos)
            manifiesto.append(f'{hashlib.sha256(datos).hexdigest()}  {ruta_zip}')
        salida.writestr(f'{origen.name}/MANIFEST_ARCHIVOS_SHA256.txt',
                        '\n'.join(manifiesto) + '\n')
    # Validación del contenido realmente escrito.
    with zipfile.ZipFile(destino) as paquete:
        malos = [n for n in paquete.namelist() if debe_excluir(Path(n))]
        if malos or paquete.testzip() is not None:
            destino.unlink(missing_ok=True)
            raise RuntimeError('Se detectó una ruta excluida o un ZIP corrupto.')
    return {'archivo': str(destino), 'archivos': len(incluidos), 'omitidos': omitidos,
            'sha256_zip': hashlib.sha256(destino.read_bytes()).hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description='Empaquetado filtrado de código Vita Suite')
    parser.add_argument('--source', type=Path, default=Path.cwd(), help='Raíz del proyecto Django')
    parser.add_argument('--output', type=Path, required=True, help='ZIP de salida fuera del proyecto')
    args = parser.parse_args()
    resultado = construir_paquete(args.source, args.output)
    for clave, valor in resultado.items():
        print(f'{clave}: {valor}')


if __name__ == '__main__':
    main()
