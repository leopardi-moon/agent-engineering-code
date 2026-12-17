@dataclass
class ToolCall:
    id: str               # links call and result
    name: str             # which tool
    args: dict[str, Any]  # proposed arguments


@dataclass
class Reply:
    text: str = ""        # prose for the user
    calls: list[ToolCall] = field(
        default_factory=list)
    raw: Any = None       # provider-native content
    stop: str = "end_turn"   # why generation ended


class Model(Protocol):
    def next(self, system: str,
             tools: list["Tool"],
             messages: list[dict]) -> Reply: ...
