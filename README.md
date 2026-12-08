# CÓDIGO VERDE — El misterio de la biomasa

Aplicación educativa en español para Biología general, primer ciclo de Agronomía. Caso B de la Práctica Calificada 2 de Diseño Instruccional. Diseño independiente, no exportado de Lovable ni Canva.

## Qué incluye

- Cuatro misiones, 11 retos con retroalimentación y un informe final.
- 70 puntos automáticos (20 + 20 + 30) y 30 puntos de evaluación docente. Sin temporizador ni ranking público.
- Demostración sin cuenta ni datos enviados al servidor; el progreso demo se reinicia al recargar.
- Modo clase: un administrador docente genera hasta 100 códigos individuales por clase (35 por defecto), consulta avances y califica el informe. El alumnado accede con un código privado, no con correo ni nombre real.
- Persistencia SQLite, exportación CSV, interfaz adaptable, controles nativos para teclado y texto equivalente de diagramas.

## 1. Probar en tu computadora

Necesitas Python 3.11 o posterior. Desde la carpeta que contiene `server.py`:

**Windows (PowerShell)**

```powershell
$env:TEACHER_PASSWORD = Read-Host 'Contraseña docente (mínimo 16 caracteres)'
python server.py
```

**macOS/Linux**

```bash
read -rs -p 'Contraseña docente (mínimo 16 caracteres): ' TEACHER_PASSWORD; echo
export TEACHER_PASSWORD
python3 server.py
```

Abre http://localhost:8000. El servidor de desarrollo es solo para pruebas locales o una red de confianza; no lo expongas directamente a Internet. Si deseas probar únicamente la demostración no necesitas contraseña docente. El archivo `.env.example` es orientativo: no se carga automáticamente.

## 2. Subir a GitHub

1. Descomprime el ZIP. Abre la carpeta `codigo-verde`.
2. Crea un repositorio vacío en https://github.com/new, por ejemplo `codigo-verde`. Puedes elegir privado si tu plataforma de despliegue tiene acceso. No añadas README o licencia en GitHub si ya vas a subir los archivos.
3. Sube **el contenido de la carpeta**, no el ZIP. Incluye `.github`, `.gitignore` y `.dockerignore`. La raíz del repositorio debe contener `server.py`, `Dockerfile` y `README.md`.
4. Puedes usar Git desde esa carpeta:

```bash
git init
git add .
git commit -m "Primera versión de Código Verde"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/codigo-verde.git
git push -u origin main
```

Sustituye TU_USUARIO y la URL por los de tu repositorio. Nunca subas contraseñas, archivos de base de datos ni CSV con códigos o resultados.

## 3. Publicar en Internet

### Opción A — GitHub Pages (demostración estática)

Solo para mostrar y practicar: sin registro centralizado, sin panel docente ni conservación de resultados. Ve a Settings → Pages → Source: GitHub Actions. En Actions ejecuta manualmente el flujo **Publicar demostración estática**. GitHub mostrará la URL cuando el despliegue concluya. Compartir esa URL sirve para practicar, no para recoger calificaciones.

Referencia oficial: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

### Opción B — Render (modo clase completo)

1. En https://dashboard.render.com crea un Web Service y conecta el repositorio de GitHub.
2. Elige Docker como lenguaje/runtime; el Dockerfile se encuentra en la raíz. Mantén una sola instancia. El comando de inicio está incorporado en el Dockerfile (Gunicorn, 1 proceso, 8 hilos).
3. Selecciona un plan de pago que permita un disco persistente. Añade el disco con ruta de montaje `/data` y el tamaño mínimo disponible que sea suficiente.
4. Configura las variables de entorno en Render, no en GitHub:

| Variable | Valor |
|---|---|
| TEACHER_PASSWORD | Contraseña privada, aleatoria, de al menos 16 caracteres |
| DB_PATH | `/data/codigo_verde.sqlite3` |
| COOKIE_SECURE | `1` |

5. Configura Health Check Path como `/health`. Despliega. Usa la URL HTTPS que Render asigne, no una dirección inventada.
6. Verifica la persistencia creando una clase de prueba y comprobando que permanece después de reiniciar el servicio. Descarga los códigos CSV y entrega cada código en privado.

**Importante:** un servicio sin disco persistente puede perder resultados en reinicios o despliegues. Render requiere un servicio de pago para montar el disco. No se ha contratado alojamiento ni publicado un enlace real. Si prefieres otro servidor, utiliza el Dockerfile con un volumen persistente y HTTPS.

Referencias oficiales: https://render.com/docs/docker y https://render.com/docs/disks

## 4. Uso docente

1. Accede con la contraseña configurada en el servidor.
2. Crea una clase (ej. Agronomía 2027) con 35 estudiantes.
3. Descarga el CSV de códigos inmediatamente; no se conservan en texto plano ni pueden consultarse después. Distribúyelos de manera privada y mantén una relación alias–estudiante fuera del repositorio.
4. Los estudiantes entran por la misma URL con su código individual; no comparten contraseña docente.
5. Revisa resultados, abre cada informe y asigna 0–10 en cada criterio. Exporta CSV. Los alumnos pueden volver a entrar para consultar su calificación.

## 5. Pruebas

```bash
python -m unittest discover -s tests -v
node --check public/app.js
```

La prueba de integración valida creación de 35 códigos, login, aislamiento de estudiantes, bloqueos de secuencia, puntuación idempotente, entrega del informe, validación de rúbrica, calificación y reingreso. No es una prueba de carga simultánea ni una auditoría de seguridad. Antes de usar calificaciones reales, prueba el alojamiento con varios dispositivos y lector de pantalla.

## 6. Mantenimiento y privacidad

- `public/content.json`: narrativa, preguntas, respuestas, puntuación y retroalimentación. Es público porque se usa en la demostración; esta actividad es **formativa**, no un examen de alta seguridad.
- `server.py`: API, autenticación, base de datos y calificaciones. SQLite usa WAL y conexiones por solicitud. Una sola instancia. Un único rol docente administrador de todas las clases; no existe gestión de múltiples docentes ni recuperación de códigos perdidos desde la interfaz.
- Guarda copias SQLite consistentes con el comando de backup de SQLite, no copies solo el archivo activo ignorando WAL. Ver `docs/OPERACION.md`.
- Los códigos funcionan como credenciales privadas. No pedir DNI, correo ni nombres reales. Define el periodo de conservación con la institución, y elimina los datos al terminar conforme a su política.
- No se ha realizado una auditoría WCAG/DUA ni una prueba de carga de 35 accesos concurrentes. No uses información sensible hasta validar el despliegue y las políticas institucionales.
- Los textos y diagramas son originales; no se incorporan materiales de terceros ni se afirman licencias sin verificar. Las fuentes candidatas y su estado se documentan en `docs/DISENO_PEDAGOGICO.md`.

Nota de verificación: las pruebas automatizadas de API y la comprobación de sintaxis JavaScript pasaron. La prueba visual en navegador no pudo completarse porque el entorno bloqueó la navegación a localhost.
