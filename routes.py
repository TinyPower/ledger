from fastapi import FastAPI

from ledger.accounts.routes import router as accounts_router

app = FastAPI()
app.include_router(accounts_router)


@app.get("/health")
def health():
    return {"status": "ok"}
