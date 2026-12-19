from dotenv import load_dotenv
from fastapi import FastAPI
from routers import ai, auth, health, accounts, budgets, categories, expenses, profile, recovery

load_dotenv()

app = FastAPI(title="Expenseflow API")

app.include_router(auth.router)
app.include_router(recovery.router)
app.include_router(profile.router)
app.include_router(health.router)
app.include_router(accounts.router)
app.include_router(budgets.router)
app.include_router(categories.router)
app.include_router(expenses.router)
app.include_router(ai.router)
