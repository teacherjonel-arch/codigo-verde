# Operación de la clase

## Antes de la sesión

- Publica en HTTPS con almacenamiento persistente y contraseña docente privada.
- Prueba primero con una clase ficticia, dos navegadores independientes y un lector de pantalla. Confirma que los datos sobreviven a reiniciar el servicio.
- Crea los 35 códigos, descarga CSV y guarda la correspondencia con los estudiantes en un lugar privado. Los códigos no se recuperan desde el panel.

## Durante la sesión

- Comparte solo el enlace HTTPS. Cada alumno recibe su código por separado.
- Las primeras tres misiones pueden aportar hasta 70 puntos; el informe queda pendiente hasta su evaluación.
- En el panel, vuelve a consultar los resultados para ver los cambios. Los estudiantes pueden volver a abrir el mapa o reingresar para consultar el avance guardado.

## Copia de seguridad

En el servidor, con acceso administrativo, crea una copia coherente con la API de backup de SQLite (en un directorio privado). Ejemplo, ajustando rutas:

```python
import sqlite3
with sqlite3.connect('/data/codigo_verde.sqlite3') as src, sqlite3.connect('/data/respaldo.sqlite3') as dst:
    src.backup(dst)
```

Descarga y protege las copias; el volumen del servidor no es un respaldo externo. No las subas a GitHub. Para restaurar, detén el servidor, conserva copia de los archivos existentes y restaura una base consistente; verifica en entorno de prueba. Al rotar la contraseña docente, invalida también las sesiones docentes existentes mediante una operación administrativa sobre la tabla `sessions` con la aplicación detenida. 

## Limitaciones conocidas

Prototipo educativo de un administrador y grupos pequeños. Sin restablecimiento de códigos, sin separación entre múltiples profesores, sin edición del informe ya entregado, sin registro de intentos incorrectos individuales (sí feedback inmediato). Los aciertos se conservan, pero las claves pueden consultarse en el recurso público; no es adecuado para exámenes de alto impacto. La publicación y auditoría de seguridad/accesibilidad quedan pendientes. 

Nota de verificación: las pruebas automatizadas de API y la comprobación de sintaxis JavaScript pasaron. La prueba visual en navegador no pudo completarse porque el entorno bloqueó la navegación a localhost.
