from fastapi import FastAPI

from backend.app.api.routes import papers, questions


app = FastAPI(
    title="Smart SATs Practice API",
    description="Past paper practice and assessment API",
    version="1.0.0",
)

app.include_router(papers.router)
app.include_router(questions.router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}