# BE-GPOW

Backend Django de la plataforma GreenPow. Este repositorio contiene el codigo
del servicio desplegado en staging, preparado para ejecutarse en un contenedor
independiente del frontend.

## Arquitectura

El backend se comunica con servicios externos que no forman parte de este
repositorio:

- MySQL / WHMCS existente.
- API de WHMCS.
- OpenNebula.
- AWS Cognito y DynamoDB.
- Proveedores de pagos, dominios, correo y carbono configurados por entorno.

No se incluyen bases de datos, credenciales ni archivos `.env` reales.

## Requisitos

- Docker Engine 24 o posterior.
- Docker Compose v2.
- Acceso de red desde el host a los sistemas externos configurados.
- La IP publica del host autorizada en MySQL, WHMCS y OpenNebula cuando aplique.

## Inicio con Docker

1. Cree el archivo local de configuracion:

   ```bash
   cp .env.example .env
   ```

2. Complete en `.env` las variables del ambiente. Nunca confirme ese archivo
   en Git.

3. Construya e inicie el backend:

   ```bash
   docker compose up -d --build
   ```

4. Revise el estado y los logs:

   ```bash
   docker compose ps
   docker compose logs -f backend
   ```

El servicio queda disponible en `http://localhost:8080`.

## Comandos Django

Ejecute tareas administrativas dentro del contenedor:

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py collectstatic --noinput
```

Las migraciones y otros comandos que modifiquen datos deben ejecutarse solo
despues de confirmar el entorno y la base de datos de destino.

## Configuracion

La imagen usa `greenpowbackend.settings.deploy` y carga secretos mediante
variables de entorno. `.env.example` documenta los nombres esperados sin
contener valores reales.

Variables principales:

- `SECRET_KEY`: clave de Django.
- `DB_*_DEV`: conexion MySQL usada por staging.
- `PLATFORM_BASE_URL`: URL publica del frontend.
- `COGNITO_*` y `DYNAMO_ONE_VMS_TABLE_NAME`: recursos AWS.
- `WHMCS_*`: acceso a la API de WHMCS.
- `OPENNEBULA_*`: integracion con OpenNebula.

El resto de integraciones es opcional segun las funciones habilitadas.

## Seguridad

- No agregue `.env`, llaves privadas, certificados ni credenciales al repo.
- Use secretos del orquestador o archivos con permisos restringidos en cada
  servidor.
- Cambie las credenciales inmediatamente si alguna aparece en un commit.
- Mantenga este repositorio separado de los datos y sistemas externos.
