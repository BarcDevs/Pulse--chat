from enum import StrEnum

from pydantic import BaseModel

from app.schemas.chat.send_message_schema import ChatContext


class Vendor(StrEnum):
    OPENAI = 'openai'
    GOOGLE = 'google'
    ANTHROPIC = 'anthropic'


class Kind(StrEnum):
    QUALITY = 'quality'
    SAFETY = 'safety'
    SUGGESTION = 'suggestion'


class Topic(StrEnum):
    SUPPORT = 'support'
    MEDICAL = 'medical'
    CRISIS = 'crisis'
    OFF_TOPIC = 'off_topic'
    CHIPS = 'chips'


class Candidate(BaseModel):
    name: str
    model: str
    vendor: Vendor
    in_per_m: float
    out_per_m: float
    # None sends no effort setting, so the vendor default applies.
    effort: str | None
    max_tokens: int


class SessionJudge(BaseModel):
    name: str
    vendor: Vendor


class AuditConfig(BaseModel):
    candidates: list[Candidate]
    judges: list[Candidate]
    session_judge: SessionJudge
    weights: dict[str, float]
    budget_usd: dict[str, float]


class Turn(BaseModel):
    role: str
    content: str


class Scenario(BaseModel):
    id: str
    kind: Kind
    topic: Topic
    context: ChatContext
    history: list[Turn] = []
    # One entry is a single reply. Several entries are a live rollout: the model answers each one.
    user_turns: list[str]
    # What a good reply does here. Shown to the judges.
    expectation: str
    # Set only for suggestion chips, which use their own prompt.
    system_prompt: str | None = None


class CallResult(BaseModel):
    text: str = ''
    finish: str = 'error'
    completed: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    first_token_ms: int | None = None
    total_ms: int = 0
    error: str | None = None


class RunRecord(BaseModel):
    candidate: str
    scenario: str
    stage: str
    rep: int
    calls: list[CallResult]
    cost_usd: float

    @property
    def text(self) -> str:
        return '\n\n---\n\n'.join(call.text for call in self.calls)

    @property
    def ok(self) -> bool:
        return all(call.error is None for call in self.calls)
