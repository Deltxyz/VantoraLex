# main.py
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from decouple import config
# from database.database import engine, Base, SessionLocal
# from database.seed import seed_initial_data
from contextlib import asynccontextmanager
from database.database import init_db, close_db
import uvicorn
from routers.auth import router as auth_router
from routers.usuarios import router as usuarios_router
from services.security import require_role


def main():
    print("Hello from backend!")


# Inicialización directa al arrancar el script (fuera de rutas).
# Las migraciones son idempotentes: se ejecutan siempre; el seed solo con INIT_DB=True.
# print("-> Comprobando esquema de la base de datos...")
# db_init = SessionLocal()
# try:
#     if config("INIT_DB", default=False, cast=bool):
#         Base.metadata.create_all(bind=engine)
#         print("-> Cargando seeders...")
#         seed_initial_data(db_init)
# finally:
#     db_init.close()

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
app.include_router(usuarios_router, prefix="/api/v1", tags=["Usuarios"])


@app.get("/")
def read_root():
    return {"message": "API funcionando"}


@app.get("/admin-test")
def read_admin_test(current_user: dict = Depends(require_role("administrador"))):
    return {"message": "Login admin funcionando", "user": current_user}


if __name__ == "__main__":
    main()
    uvicorn.run(app, host="0.0.0.0", port=8000)
