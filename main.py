from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from config import settings
from database import check_db,engine
from routers import cart, customers, products
from fastapi.routing import APIRoute

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Config Loaded:",f"{settings.db_user}@{settings.db_host}:{settings.db_port}/{settings.db_name}")
    if check_db():
        print("Database connected successfully")
    else:
        print("Could not connect to the database")
    yield 
    engine.dispose()
    print("Database connections closed")

def short_id(route: APIRoute) -> str:
    """Use the Python function name as the operation id, for example create_product."""
    return route.name

app = FastAPI(lifespan=lifespan, generate_unique_id_function=short_id)
app.include_router(products.router)
app.include_router(customers.router)
app.include_router(cart.router)

@app.get("/healthcheck")
def healthcheck():
    if check_db():
        return {"status": "ok", "service": "running", "database": "connected"}
    return JSONResponse(
        status_code=503,
        content={"status": "error", "service": "running", "database": "disconnected"},
    )
@app.get("/", include_in_schema=False)
def root():
    return {"service": "ecommerce-api", "docs": "/docs", "health": "/healthcheck"}