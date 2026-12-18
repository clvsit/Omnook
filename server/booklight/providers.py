from dataclasses import dataclass, field


@dataclass(slots=True)
class ProviderCitation:
    paragraph_id: str
    quote: str


@dataclass(slots=True)
class ProviderAnswer:
    answer: str
    citations: list[ProviderCitation] = field(default_factory=list)
    thread_id: str | None = None
    model: str | None = None


class ProviderError(RuntimeError):
    pass
