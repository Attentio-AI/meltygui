"""A song is a tempo and a list of sections."""
from dataclasses import dataclass, field

from .beats import bar_ms


@dataclass
class Section:
    name: str
    bars: int


@dataclass
class Song:
    bpm: float = 120.0
    sections: list[Section] = field(default_factory=list)

    def length_ms(self) -> float:
        return sum(bar_ms(self.bpm) * s.bars for s in self.sections)

    def add(self, name: str, bars: int) -> "Song":
        self.sections.append(Section(name, bars))
        return self
