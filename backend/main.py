# main.py
from contextlib import asynccontextmanager

import uvicorn
from decouple import config
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database.database import close_db, init_db
from routers.actuaciones import router as actuaciones_router
from routers.auditoria import router as auditoria_router
from routers.auth import router as auth_router
from routers.busqueda import router as busqueda_router
from routers.clientes import router as clientes_router
from routers.expedientes import router as expedientes_router
from routers.exportar import router as exportar_router
from routers.honorarios import router as honorarios_router
from routers.notificaciones import router as notificaciones_router
from routers.plantillas import router as plantillas_router
from routers.plataforma import router as plataforma_router
from routers.plazos import router as plazos_router
from routers.recordatorios import router as recordatorios_router
from routers.suscripcion import router as suscripcion_router
from routers.usuarios import router as usuarios_router
from services.security import require_role
from services.suscripciones import require_suscripcion_activa


def main():
    print("Hello from backend!")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()

app = FastAPI(lifespan=lifespan)

# CORS: necesario para que el navegador envíe/reciba la cookie de sesión
# desde el frontend (otro origen/puerto). allow_credentials obliga a
# restringir origins (no se puede usar "*").
cors_origins = [
    origin.strip()
    for origin in config(
        "CORS_ORIGINS",
        default="http://localhost:5173,http://localhost:3000",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,  # Habilita el envío de cookies httpOnly
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1", tags=["Auth & Cuentas"])
app.include_router(suscripcion_router, prefix="/api/v1", tags=["Suscripción"])
app.include_router(plataforma_router, prefix="/api/v1", tags=["Plataforma"])

# Los routers con datos del estudio exigen una suscripción vigente para
# escribir. Las lecturas siguen disponibles aunque la suscripción venció.
suscripcion_activa = [Depends(require_suscripcion_activa)]
app.include_router(
    usuarios_router,
    prefix="/api/v1",
    tags=["Usuarios"],
    dependencies=suscripcion_activa,
)
app.include_router(
    clientes_router,
    prefix="/api/v1",
    tags=["Clientes"],
    dependencies=suscripcion_activa,
)
app.include_router(
    expedientes_router,
    prefix="/api/v1",
    tags=["Expedientes"],
    dependencies=suscripcion_activa,
)
app.include_router(
    plazos_router,
    prefix="/api/v1",
    tags=["Plazos fatales"],
    dependencies=suscripcion_activa,
)
app.include_router(
    actuaciones_router,
    prefix="/api/v1",
    tags=["Actuaciones"],
    dependencies=suscripcion_activa,
)
app.include_router(
    honorarios_router,
    prefix="/api/v1",
    tags=["Honorarios"],
    dependencies=suscripcion_activa,
)
app.include_router(
    notificaciones_router,
    prefix="/api/v1",
    tags=["Buzón SINOE/CEJ"],
    dependencies=suscripcion_activa,
)
app.include_router(
    plantillas_router,
    prefix="/api/v1",
    tags=["Plantillas de escritos"],
    dependencies=suscripcion_activa,
)
app.include_router(busqueda_router, prefix="/api/v1", tags=["Búsqueda global"])
app.include_router(exportar_router, prefix="/api/v1", tags=["Exportaciones"])
app.include_router(recordatorios_router, prefix="/api/v1", tags=["Recordatorios"])
app.include_router(auditoria_router, prefix="/api/v1", tags=["Auditoría"])


@app.get("/")
def read_root():
    return {"message": "API funcionando"}


@app.get("/admin-test")
def read_admin_test(current_user: dict = Depends(require_role("administrador"))):
    return {"message": "Login admin funcionando", "user": current_user}


if __name__ == "__main__":
    main()
    uvicorn.run(app, host="0.0.0.0", port=8000)
