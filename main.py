from dotenv import load_dotenv
from fastapi import FastAPI
from routers import auth, health

load_dotenv()

app = FastAPI(title="Expenseflow API")

app.include_router(auth.router)
app.include_router(health.router)
