from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.routes import ai_tutor, papers, practice_sessions, questions, students, topics
from backend.app.services import ai_tutor_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    # One OpenAI model for the whole app (None if OPENAI_API_KEY is not set),
    # closed when the app stops.
    app.state.ai_model = ai_tutor_service.create_model()
    yield
    await ai_tutor_service.close(app.state.ai_model)


app = FastAPI(
    title="Smart SATs Practice API",
    description="Past paper practice and assessment API",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(papers.router)
app.include_router(questions.router)
app.include_router(practice_sessions.router)
app.include_router(topics.router)
app.include_router(students.router)
app.include_router(ai_tutor.router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}
