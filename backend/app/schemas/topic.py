import uuid

from pydantic import BaseModel, ConfigDict, Field


class TopicCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    subject: str = Field(default="Maths", min_length=1, max_length=50)
    parent_id: uuid.UUID | None = None


class TopicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    subject: str
    parent_id: uuid.UUID | None


class QuestionTopicsUpdate(BaseModel):
    """The full list of topics for a question (replaces the old list)."""

    topic_ids: list[uuid.UUID]


class QuestionTopicsResponse(BaseModel):
    question_id: uuid.UUID
    question_number: str
    topics: list[TopicResponse]


class TopicPerformance(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    answers_marked: int
    incorrect_count: int
    marks_available: int
    marks_awarded: int
    percentage: float
    needs_improvement: bool


class WeakTopicReport(BaseModel):
    sessions_included: int
    weak_topic_percentage: int
    min_answers_for_weak_topic: int
    # Marked questions with no topic, which cannot count towards any topic.
    untagged_question_count: int
    weak_topics: list[str]
    topics: list[TopicPerformance]
