import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentCreate(BaseModel):
    # A first name or nickname only: letters, spaces, hyphens and apostrophes.
    # This keeps out email addresses, phone numbers and other personal details.
    name: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-zÀ-ÖØ-öø-ÿ' -]+$")
    year_group: Literal[4, 5, 6]

    @field_validator("name")
    @classmethod
    def tidy_name(cls, name: str) -> str:
        name = " ".join(name.split())
        if not name.strip("'-"):
            raise ValueError("Please enter a name.")
        return name


class StudentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    year_group: int
