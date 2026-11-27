from pydantic import BaseModel, Field

from domain.inputs import Code, Take


class Cue(BaseModel):
    take_id: int = Field(ge=1)
    start_minute: int = Field(ge=0, le=1439)


class Sheet(BaseModel):
    survey_id: int = Field(ge=1)
    cluster: int = Field(ge=1)
    unit: str = Field(min_length=2, max_length=80)
    cues: list[Cue] = Field(min_length=2, max_length=18)


class RecoveryCue(BaseModel):
    shot: Code
    take_id: int = Field(ge=1)


class Recovery(BaseModel):
    survey_id: int = Field(ge=1)
    takes: list[Take] = Field(default_factory=list, max_length=18)
    cues: list[RecoveryCue] = Field(min_length=2, max_length=18)
