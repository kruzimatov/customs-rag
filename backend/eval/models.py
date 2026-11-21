"""Data shapes of the golden dataset and score runs. Every JSONL file is read and written through these models."""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Type = Literal["A", "B", "C", "D", "E", "F", "G", "H"]
Status = Literal["answered", "not_found", "clarification_needed"]
Persona = Literal["importer", "broker", "traveller", "forwarder", "accountant", "driver"]
Noise = Literal["typo", "abbreviation", "translit", "no_punctuation"]
Check = Literal["answerable", "single", "realistic", "status", "type", "current"]

TYPE_NAMES: dict[str, str] = {"A": "one пункт", "B": "several пункты", "C": "several documents", "D": "number",
                              "E": "procedure", "F": "not in documents", "G": "ambiguous", "H": "follow-up"}
EXPECTED_STATUS: dict[str, Status] = {**dict.fromkeys("ABCDEH", "answered"), "F": "not_found",
                                      "G": "clarification_needed"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Punkt(Strict):
    """One citable пункт of a document; pieces of a long пункт are merged."""
    id: str
    path: str
    text: str
    inferred: bool


class Item(Strict):
    id: str
    type: Type
    persona: Persona
    noise: list[Noise] = []
    turns: list[str] = Field(min_length=1, max_length=2)
    expected_status: Status
    reference_answer: str = Field(min_length=1)
    citations: list[str]
    seed: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self):
        if self.expected_status != EXPECTED_STATUS[self.type]:
            raise ValueError(f"type {self.type} needs status {EXPECTED_STATUS[self.type]}")
        if (self.type in "FG") == bool(self.citations):
            raise ValueError("types F and G take no citations, all others need some")
        if (self.type == "H") != (len(self.turns) == 2):
            raise ValueError("type H needs 2 turns, others 1")
        return self


class Verdict(Strict):
    id: str
    verdict: Literal["pass", "fail"]
    failed: list[Check] = []
    reason: str = ""
    citations: list[str]
    added: list[str] = []
    removed: list[str] = []


class Changes(Strict):
    type: Type | None = None
    expected_status: Status | None = None
    persona: Persona | None = None
    citations: list[str] | None = None
    reference_answer: str | None = None


class Review(Strict):
    id: str
    judge_agrees: bool
    decision: Literal["keep", "fix", "drop"]
    changes: Changes = Changes()
    reason: str = ""
    legal_note: str = ""


class Provenance(Strict):
    judge: Literal["pass", "fail"]
    judge_failed: list[Check]
    reviewer: Literal["keep", "fix", "drop"]
    reviewer_reason: str


class FinalItem(Item):
    group: str
    provenance: Provenance


class Equivalent(Strict):
    """A cited пункт outside the gold, read by hand: same (stands for the gold пункт), extra-valid, partial or no."""
    item: str
    cited: str
    label: Literal["same", "extra-valid", "partial", "no"]
    why: str
    gold: str | None = None


class PlanLine(Strict):
    batch: int
    lex_id: str
    seed: str
    type: Type


class TrainRow(Strict):
    """One cross-encoder training example: a made-up question, its source пункт and wrong пункты our search ranked high.
    Texts are path + first window, the form the cross-encoder reads."""
    source: str
    question: str
    positive: str
    negatives: list[str] = Field(min_length=1)
    negative_ids: list[str]


class RunRow(Strict):
    id: str
    type: Type
    expected_status: Status
    gold: list[str]
    status: Status
    cited: list[str]
    retrieved: list[str]
    answer: str
    seconds: float
    # trace of the last turn, for finding where an item fails (rows before 15 Nov have none)
    question: str | None = None  # rewritten standalone question
    route: list[str] = []  # graph nodes in order, e.g. rewrite, retrieve, generate, verify, respond
    candidates: list[str] = []  # hybrid pool the reranker chose from, in hybrid order
    best_similarity: float | None = None  # gate value checked after retrieve
    selected: list[str] = []  # пункты the decide step backed the answer with (DECIDE=1)
    pieces: list[str] = []  # for long пункты split into id#n pieces: the piece the answer step was shown


def load[M: BaseModel](path, model: type[M]) -> list[M]:
    return [model.model_validate_json(line) for line in open(path, encoding="utf-8") if line.strip()]


def dump(path, rows: list[BaseModel], mode="w"):
    with open(path, mode, encoding="utf-8") as f:
        f.writelines(r.model_dump_json(exclude_none=True) + "\n" for r in rows)


def golden_dir(path) -> Path:
    """eval/golden from any file inside it (raw/, judged/, plan-*.jsonl)."""
    p = Path(path).resolve()
    return next(d for d in (p.parent, *p.parents) if d.name == "golden")
