from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

EVALUATOR_VERSION = "0.1.0"

Register = Literal["formal", "casual"]
Verdict = Literal["exact", "typo", "wrong_register", "grammar_or_lexical"]
DiffOpType = Literal["equal", "replace", "delete", "insert"]


@dataclass(frozen=True)
class Variant:
    text: str
    register: Register


@dataclass(frozen=True)
class DiffOp:
    op: DiffOpType
    actual: str
    expected: str


@dataclass(frozen=True)
class EvaluationResult:
    verdict: Verdict
    matched_register: Register | None
    score: float
    evaluator_version: str
    diff: list[DiffOp]


_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s'-]+", flags=re.UNICODE)


def normalize_text(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold().strip()
    folded = _PUNCT_RE.sub(" ", folded)
    return _WS_RE.sub(" ", folded)


def _word_diff(actual_tokens: list[str], expected_tokens: list[str]) -> list[DiffOp]:
    matcher = SequenceMatcher(None, actual_tokens, expected_tokens, autojunk=False)
    ops: list[DiffOp] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        actual_slice = " ".join(actual_tokens[i1:i2])
        expected_slice = " ".join(expected_tokens[j1:j2])

        match tag:
            case "equal":
                ops.append(DiffOp("equal", actual_slice, expected_slice))
            case "replace":
                ops.append(DiffOp("replace", actual_slice, expected_slice))
            case "delete":
                ops.append(DiffOp("delete", actual_slice, ""))
            case "insert":
                ops.append(DiffOp("insert", "", expected_slice))

    return ops


def _find_exact_variant(
    actual_norm: str,
    variants: list[Variant],
) -> tuple[Variant, str] | None:
    for variant in variants:
        expected_norm = normalize_text(variant.text)
        if actual_norm == expected_norm:
            return variant, expected_norm
    return None


def _find_best_typo(
    actual_norm: str,
    variants: list[Variant],
    threshold: float = 0.85,
) -> tuple[float, Variant, str] | None:
    best: tuple[float, Variant, str] | None = None

    for variant in variants:
        expected_norm = normalize_text(variant.text)
        if not actual_norm or not expected_norm:
            continue
        ratio = SequenceMatcher(None, actual_norm, expected_norm).ratio()
        if ratio >= threshold and (best is None or ratio > best[0]):
            best = (ratio, variant, expected_norm)

    return best


def evaluate_answer(
    user_answer: str,
    target_register: Register,
    variants: list[Variant],
) -> EvaluationResult:
    actual_norm = normalize_text(user_answer)
    actual_tokens = actual_norm.split() if actual_norm else []

    same_register = [v for v in variants if v.register == target_register]
    other_register = [v for v in variants if v.register != target_register]

    match (
        _find_exact_variant(actual_norm, same_register),
        _find_exact_variant(actual_norm, other_register),
        _find_best_typo(actual_norm, same_register),
    ):
        case (variant, expected_norm), _, _:
            tokens = expected_norm.split()
            return EvaluationResult(
                verdict="exact",
                matched_register=variant.register,
                score=1.0,
                evaluator_version=EVALUATOR_VERSION,
                diff=[DiffOp("equal", " ".join(tokens), " ".join(tokens))],
            )

        case None, (variant, _), _:
            primary_expected = same_register[0].text if same_register else variant.text
            expected_tokens = normalize_text(primary_expected).split()
            return EvaluationResult(
                verdict="wrong_register",
                matched_register=variant.register,
                score=0.5,
                evaluator_version=EVALUATOR_VERSION,
                diff=_word_diff(actual_tokens, expected_tokens),
            )

        case None, None, (ratio, variant, expected_norm):
            return EvaluationResult(
                verdict="typo",
                matched_register=variant.register,
                score=round(ratio, 3),
                evaluator_version=EVALUATOR_VERSION,
                diff=_word_diff(actual_tokens, expected_norm.split()),
            )

        case _:
            reference = same_register[0] if same_register else variants[0]
            ref_norm = normalize_text(reference.text)
            ref_tokens = ref_norm.split()
            ratio = SequenceMatcher(None, actual_norm, ref_norm).ratio() if actual_norm else 0.0

            return EvaluationResult(
                verdict="grammar_or_lexical",
                matched_register=None,
                score=round(ratio, 3),
                evaluator_version=EVALUATOR_VERSION,
                diff=_word_diff(actual_tokens, ref_tokens),
            )
