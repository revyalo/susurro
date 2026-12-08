# Seguridad y privacidad

## Versiones con soporte

Solo la última versión publicada recibe correcciones.

## Cómo avisar de un problema

Si encuentras un fallo que pueda exponer datos personales, **no abras una incidencia pública**. Por
ejemplo:
- un dato que la redacción no elimina;
- algo que se escribe fuera de `data/` u `output/`;
- una conexión de red inesperada;
- una forma de saltarse la comprobación de permiso.

Usa el aviso privado de GitHub: pestaña **Security** → *Report a vulnerability*.

Incluye cómo reproducirlo con **datos inventados**. Nunca envíes chats, audios ni informes reales.

## Qué se considera un fallo de seguridad

- Cualquier envío de datos del usuario a la red (la única conexión prevista es la descarga del modelo).
- Datos personales (teléfono, correo, dirección, enlaces) que lleguen a los informes.
- Procesar grabaciones sin `permiso_audios` o de emisores no autorizados.
- Que `susurro purgar` deje datos procesados en disco.
- Que el `.gitignore` deje subir datos privados.
