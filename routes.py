from fastapi import FastAPI

from ledger.accounts.routes import router as accounts_router
from ledger.categories.routes import router as categories_router
from ledger.transactions.routes import router as transactions_router
from ledger.types.routes import router as types_router

app = FastAPI(title="ledger", version="0.1.0")
app.include_router(accounts_router)
app.include_router(types_router)
app.include_router(categories_router)
app.include_router(transactions_router)


@app.get("/health")
def health():
    return {"status": "ok"}
