from dataclasses import dataclass

@dataclass
class Note:
    name: str = ""
    tint: tuple = (1,0,0)
    reason: str = ""
    frame: int = 0
