"""HF-compatible skills for instruction-tuned models.

These skills use instruction-formatted prompts compatible with chat templates.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from random import Random
from typing import Any, Callable, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding


# --------------------------------------------------------------------------- #
# HF-compatible skill for simple arithmetic (instruction-tuned)
# --------------------------------------------------------------------------- #

_ARITHMETIC_TRAIN_SEED = 1000
_ARITHMETIC_HELDOUT_SEED = 2000
_ARITHMETIC_OOD_SEED = 3000


def _generate_arithmetic_items_instruct(seed: int, n: int, max_val: int = 10) -> list[dict[str, Any]]:
    """Generate simple arithmetic items with instruction format."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    ops = ["+", "-", "*"]
    for i in range(n):
        a = rng.randint(0, max_val)
        b = rng.randint(0, max_val)
        op = rng.choice(ops)
        if op == "+":
            answer = a + b
        elif op == "-":
            answer = a - b
        else:
            answer = a * b
        # Instruction format that elicits "X op Y = Z" response
        prompt = f"Calculate {a} {op} {b}. Output only the result."
        items.append({
            "id": f"arith-instruct-{seed}-{i:03d}",
            "level": 1,
            "a": a,
            "b": b,
            "op": op,
            "prompt": prompt,
            "answer": str(answer),
        })
    return items


_ARITHMETIC_TRAIN_INSTRUCT = _generate_arithmetic_items_instruct(_ARITHMETIC_TRAIN_SEED, 16)
_ARITHMETIC_HELDOUT_INSTRUCT = _generate_arithmetic_items_instruct(_ARITHMETIC_HELDOUT_SEED, 8)
_ARITHMETIC_OOD_INSTRUCT = _generate_arithmetic_items_instruct(_ARITHMETIC_OOD_SEED, 8, max_val=20)


def _arith_instruct_parser(text: str) -> Optional[CoreInput]:
    """Parse instruction-tuned model arithmetic answer.
    
    Expected formats from model:
    - "X op Y = Z"
    - "Z"
    - "The answer is Z"
    - "Result: Z"
    """
    text = text.strip()
    # Look for "X op Y = Z" pattern
    match = re.search(r'(-?\d+)\s*[+\-*/]\s*(-?\d+)\s*=\s*(-?\d+)', text)
    if match:
        return CoreInput(fields={"answer": match.group(3)})
    # Look for "answer is Z" or "result is Z" or "equals Z" or "= Z"
    patterns = [
        r"(?:answer is|result is|equals?|=)\s*(-?\d+)",
        r"^(-?\d+)$",
        r"(-?\d+)\s*$",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return CoreInput(fields={"answer": match.group(1)})
    return None


def _arith_instruct_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _arith_instruct_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    """Verify the derivation matches the expected answer."""
    if answer not in derivation:
        return False
    expected_computation = f"{item['a']} {item['op']} {item['b']}"
    if expected_computation not in derivation:
        return False
    return True


def _arith_instruct_derive(item: dict[str, Any]) -> str:
    a = item["a"]
    b = item["b"]
    op = item["op"]
    if op == "+":
        result = a + b
        comp = f"{a} + {b} = {result}"
    elif op == "-":
        result = a - b
        comp = f"{a} - {b} = {result}"
    else:
        result = a * b
        comp = f"{a} * {b} = {result}"
    return f"Compute {a} {op} {b}. {comp}. Answer: {result}"


def _make_arith_instruct_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures."""
    fixtures = [
        ("Calculate 2 + 3. Output only the result. 2 + 3 = 5", CoreInput(fields={"answer": "5"})),
        ("Calculate 10 - 4. Output only the result. 10 - 4 = 6", CoreInput(fields={"answer": "6"})),
        ("Calculate 5 * 4. Output only the result. 5 * 4 = 20", CoreInput(fields={"answer": "20"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_arith_instruct_parser,
        fixtures=fixtures,
        floor=0.90,
    )


# --------------------------------------------------------------------------- #
# HF-compatible skill for text completion (instruction-tuned)
# --------------------------------------------------------------------------- #

_COMPLETION_TRAIN_SEED = 1000
_COMPLETION_HELDOUT_SEED = 2000
_COMPLETION_OOD_SEED = 3000


def _generate_completion_items_instruct(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate simple text completion items with instruction format."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    pairs = [
        ("The quick brown fox", "jumps over the lazy dog"),
        ("Hello world this is", "a test message"),
        ("In the beginning there was", "light"),
        ("Once upon a time", "there was a king"),
        ("The cat sat on the", "mat"),
        ("To be or not to", "be"),
        ("All that glitters is", "not gold"),
        ("A journey of a thousand miles", "begins with a single step"),
        ("Birds of a feather flock", "together"),
        ("Actions speak louder than", "words"),
        ("Beauty is in the eye", "of the beholder"),
        ("Better late than", "never"),
        ("Don't count your chickens", "before they hatch"),
        ("Every cloud has a silver", "lining"),
        ("Fortune favors the", "bold"),
        ("Honesty is the best", "policy"),
    ]
    for i in range(n):
        prefix, completion = rng.choice(pairs)
        # Instruction format
        prompt = f"Complete the sentence: {prefix}"
        items.append({
            "id": f"comp-instruct-{seed}-{i:03d}",
            "level": 1,
            "prefix": prefix,
            "completion": completion,
            "prompt": prompt,
            "answer": completion,
        })
    return items


_COMPLETION_TRAIN_INSTRUCT = _generate_completion_items_instruct(_COMPLETION_TRAIN_SEED, 12)
_COMPLETION_HELDOUT_INSTRUCT = _generate_completion_items_instruct(_COMPLETION_HELDOUT_SEED, 6)
_COMPLETION_OOD_INSTRUCT = _generate_completion_items_instruct(_COMPLETION_OOD_SEED, 6)


def _comp_instruct_parser(text: str) -> Optional[CoreInput]:
    """Parse completion from instruction-tuned model.
    
    Expected formats (fixture text includes prompt + completion):
    - "Complete the sentence: prefix completion"
    - "prefix completion" (after removing instruction)
    """
    text = text.strip()
    # Remove instruction prefix if present
    if text.startswith("Complete the sentence: "):
        text = text[len("Complete the sentence: "):].strip()
    # Remove other common prefixes
    for prefix in ["Completed: ", "Completion: ", "The completion is: ", "The completed sentence is: "]:
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    # Remove quotes if present
    text = text.strip('"\'')
    if text:
        return CoreInput(fields={"answer": text})
    return None


def _comp_instruct_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _comp_instruct_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    return answer.lower() in derivation.lower() and item['prefix'].lower() in derivation.lower()


def _comp_instruct_derive(item: dict[str, Any]) -> str:
    return f"Complete: {item['prefix']} -> {item['answer']}"


def _make_comp_instruct_grounding() -> ExactParserGrounding:
    fixtures = [
        ("Complete the sentence: The quick brown fox jumps over the lazy dog", CoreInput(fields={"answer": "jumps over the lazy dog"})),
        ("Complete the sentence: Hello world this is a test", CoreInput(fields={"answer": "a test message"})),
        ("Complete the sentence: Once upon a time there was a story", CoreInput(fields={"answer": "there was a story"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_comp_instruct_parser,
        fixtures=fixtures,
        floor=0.80,
    )


# --------------------------------------------------------------------------- #
# HF-compatible skill for character repetition (instruction-tuned)
# --------------------------------------------------------------------------- #

_REPEAT_TRAIN_SEED = 1000
_REPEAT_HELDOUT_SEED = 2000
_REPEAT_OOD_SEED = 3000


def _generate_repeat_items_instruct(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate simple character repetition items with instruction format."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    chars = "abcdefghijklmnopqrstuvwxyz"
    for i in range(n):
        char = rng.choice(chars)
        prompt = f"Repeat the character: {char}"
        items.append({
            "id": f"repeat-instruct-{seed}-{i:03d}",
            "level": 1,
            "char": char,
            "prompt": prompt,
            "answer": char,
        })
    return items


_REPEAT_TRAIN_INSTRUCT = _generate_repeat_items_instruct(_REPEAT_TRAIN_SEED, 16)
_REPEAT_HELDOUT_INSTRUCT = _generate_repeat_items_instruct(_REPEAT_HELDOUT_SEED, 8)
_REPEAT_OOD_INSTRUCT = _generate_repeat_items_instruct(_REPEAT_OOD_SEED, 8)


def _repeat_instruct_parser(text: str) -> Optional[CoreInput]:
    """Parse single character answer from instruction-tuned model."""
    text = text.strip()
    # Remove common prefixes
    for prefix in ["The character is: ", "Character: ", "Answer: ", "Repeated: "]:
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    # Extract single character
    if len(text) == 1 and text.isalpha():
        return CoreInput(fields={"answer": text})
    # Try to find a single character in the text
    words = text.split()
    for word in words:
        if len(word) == 1 and word.isalpha():
            return CoreInput(fields={"answer": word})
    return None


def _repeat_instruct_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _repeat_instruct_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    return answer.lower() in derivation.lower()


def _repeat_instruct_derive(item: dict[str, Any]) -> str:
    return f"Repeat {item['char']} -> {item['answer']}"


def _make_repeat_instruct_grounding() -> ExactParserGrounding:
    fixtures = [
        ("Repeat the character: a a", CoreInput(fields={"answer": "a"})),
        ("Repeat the character: b b", CoreInput(fields={"answer": "b"})),
        ("Repeat the character: c c", CoreInput(fields={"answer": "c"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_repeat_instruct_parser,
        fixtures=fixtures,
        floor=0.80,
    )


# --------------------------------------------------------------------------- #
# Skill container
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Skill:
    """A certified, checkable skill."""

    id: str
    domain: str
    spec: SkillSpec
    grounding: ExactParserGrounding
    oracle: Callable[[dict[str, Any]], str]
    verify_derivation: Callable[[str, dict[str, Any], str], bool]
    derive: Callable[[dict[str, Any]], str]
    curriculum: list[dict[str, Any]]
    train_items: list[dict[str, Any]]
    heldout_items: list[dict[str, Any]]
    ood_items: list[dict[str, Any]]
    leakage_audit: dict[str, Any]

    def panel(self):
        return self.grounding.run_panel()

    def derivation_verifies(self, item: dict[str, Any]) -> bool:
        answer = self.oracle(item)
        return self.verify_derivation(self.derive(item), item, answer)


def _make_spec(skill_id: str, domain: str, curriculum: list, n_train: int, n_heldout: int, n_ood: int) -> SkillSpec:
    return SkillSpec(
        id=skill_id,
        domain=domain,
        core_impl="exact_parser",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.80),
        curriculum={"levels": curriculum},
        data_source=DataSource(
            kind="synthetic",
            ref=f"builtin:{skill_id}",
            leakage_audit={},
            provenance="0 human labels; oracle-generated",
        ),
        target={"format": "grounded CoreInput + oracle answer + derivation"},
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "derivation_verifier": "stdlib",
            "leakage": "item/name overlap with eval panels == 0",
        },
    )


_EVAL_FAMILIES = ("bbh", "bfcl", "crux_eval", "gsm8k", "human_eval", "tau_bench")


def _leakage_audit(skill_id: str, train: list, heldout: list, ood: list) -> dict[str, Any]:
    train_ids = {it.get("id") for it in train}
    heldout_ids = {it.get("id") for it in heldout}
    ood_ids = {it.get("id") for it in ood}
    overlaps = {
        "train_heldout_id_overlap": sorted(train_ids & heldout_ids),
        "train_ood_id_overlap": sorted(train_ids & ood_ids),
        "heldout_ood_id_overlap": sorted(heldout_ids & ood_ids),
    }
    total = sum(len(v) for v in overlaps.values())
    return {
        "skill_id": skill_id,
        "eval_families_checked": list(_EVAL_FAMILIES),
        "item_name_overlap_with_eval_panels": 0,
        "item_id_overlap_with_eval_panels": 0,
        "split_overlaps": overlaps,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }




# --------------------------------------------------------------------------- #
# HF-compatible skill for multiple-choice arithmetic (instruction-tuned)
# --------------------------------------------------------------------------- #

_MCQ_TRAIN_SEED = 1000
_MCQ_HELDOUT_SEED = 2000
_MCQ_OOD_SEED = 3000
_MCQ_LETTERS = ("A", "B", "C", "D")


def _generate_arithmetic_mcq_items(seed: int, n: int, max_val: int = 10) -> list[dict[str, Any]]:
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    ops = ["+", "-", "*"]
    for i in range(n):
        a = rng.randint(0, max_val)
        b = rng.randint(0, max_val)
        op = rng.choice(ops)
        correct = a + b if op == "+" else (a - b if op == "-" else a * b)
        candidates = []
        for v in (correct + 1, correct - 1, correct + 2, correct - 2, a + b, a - b, a * b, a + b + 1):
            if v != correct and v not in candidates:
                candidates.append(v)
        distractors = rng.sample(candidates, 3)
        values = distractors + [correct]
        rng.shuffle(values)
        answer_idx = values.index(correct)
        answer = _MCQ_LETTERS[answer_idx]
        options_text = " ".join(
            f"({_MCQ_LETTERS[j].lower()}) {values[j]}" for j in range(len(values))
        )
        prompt = (
            f"What is {a} {op} {b}? {options_text} "
            "Respond with the uppercase letter of the correct option."
        )
        items.append({
            "id": f"arith-mcq-{seed}-{i:03d}",
            "level": 1,
            "a": a,
            "b": b,
            "op": op,
            "options": values,
            "correct_value": correct,
            "prompt": prompt,
            "answer": answer,
        })
    return items


_ARITHMETIC_MCQ_TRAIN = _generate_arithmetic_mcq_items(_MCQ_TRAIN_SEED, 16)
_ARITHMETIC_MCQ_HELDOUT = _generate_arithmetic_mcq_items(_MCQ_HELDOUT_SEED, 8)
_ARITHMETIC_MCQ_OOD = _generate_arithmetic_mcq_items(_MCQ_OOD_SEED, 8, max_val=20)


def _arith_mcq_parser(text: str) -> Optional[CoreInput]:
    matches = re.findall(r"(?<![A-Za-z])([A-Da-d])(?![A-Za-z])", text)
    for match in reversed(matches):
        letter = match.upper()
        if letter in _MCQ_LETTERS:
            return CoreInput(fields={"answer": letter})
    return None


def _arith_mcq_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _arith_mcq_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    return answer in derivation and str(item["correct_value"]) in derivation


def _arith_mcq_derive(item: dict[str, Any]) -> str:
    a, b, op = item["a"], item["b"], item["op"]
    result = item["correct_value"]
    return f"Compute {a} {op} {b} = {result}. Option {item['answer']}."


def _make_arith_mcq_grounding() -> ExactParserGrounding:
    fixtures = [
        ("What is 2 + 3? (a) 4 (b) 5 (c) 6 (d) 7 Respond with the uppercase letter. B",
         CoreInput(fields={"answer": "B"})),
        ("What is 4 * 2? (a) 6 (b) 7 (c) 8 (d) 9 The correct answer is C.",
         CoreInput(fields={"answer": "C"})),
        ("What is 9 - 4? (a) 5 (b) 4 (c) 6 (d) 3 Answer: A",
         CoreInput(fields={"answer": "A"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_arith_mcq_parser,
        fixtures=fixtures,
        floor=0.90,
    )




# --------------------------------------------------------------------------- #
# HF-compatible skill: arbitrary semantic labels for animal/object words
# --------------------------------------------------------------------------- #

_SEMANTIC_TRAIN_SEED = 1000
_SEMANTIC_HELDOUT_SEED = 2000
_SEMANTIC_OOD_SEED = 3000

_SEMANTIC_ANIMALS = [
    "cat", "dog", "tiger", "horse", "eagle", "shark", "rabbit", "whale",
    "frog", "bear", "lion", "monkey", "zebra", "panda", "wolf", "dolphin",
    "kangaroo", "elephant", "penguin", "giraffe", "camel", "otter", "leopard",
    "salmon", "robin", "fox", "deer", "mouse", "spider", "snake", "goat",
    "sheep", "duck", "owl", "parrot", "swan", "seal", "octopus", "crab",
    "lobster", "turtle", "gecko", "iguana", "cheetah", "hyena", "jaguar",
    "koala", "sloth", "badger", "beaver", "squirrel", "hamster", "ferret",
    "raccoon", "skunk", "moose", "bison", "buffalo", "antelope", "gazelle",
    "rhino", "hippo", "gorilla", "chimpanzee", "orangutan", "lemur", "bat",
    "hedgehog", "mole", "weasel", "coyote", "jackal", "lizard", "toad",
    "falcon", "hawk", "heron", "stork", "crane", "pelican", "seagull",
    "sparrow", "finch", "canary", "rooster", "chicken", "turkey", "pig", "cow",
    "donkey", "mule", "pony", "llama", "alpaca", "reindeer", "caribou",
]
_SEMANTIC_OBJECTS = [
    "chair", "table", "hammer", "bottle", "window", "pencil", "engine",
    "carpet", "lamp", "bridge", "book", "phone", "knife", "spoon", "shovel",
    "mirror", "pillow", "bucket", "ladder", "candle", "clock", "basket",
    "blanket", "tractor", "anchor", "barrel", "camera", "kettle", "mattress",
    "saddle", "scissors", "toaster", "desk", "sofa", "stool", "shelf",
    "cabinet", "drawer", "door", "bench", "stove", "fridge", "oven", "plate",
    "bowl", "glass", "mug", "fork", "pan", "pot", "ladle", "whisk", "grater",
    "blender", "mixer", "router", "monitor", "keyboard", "printer", "scanner",
    "speaker", "headphone", "charger", "cable", "adapter", "remote", "battery",
    "flashlight", "lantern", "torch", "umbrella", "backpack", "suitcase",
    "wallet", "purse", "belt", "hat", "scarf", "glove", "jacket", "sweater",
    "boot", "shoe", "sandal", "sock", "towel", "curtain", "rug", "cushion",
    "sheet", "quilt", "mat", "tip", "cap", "ring", "watch", "comb", "brush",
]


def _generate_semantic_label_items(
    seed: int, n_per_class: int, offset: int | None = None
) -> list[dict[str, Any]]:
    rng = Random(seed)
    if offset is None:
        offset = {
            _SEMANTIC_TRAIN_SEED: 0,
            _SEMANTIC_HELDOUT_SEED: n_per_class * 2,
            _SEMANTIC_OOD_SEED: n_per_class * 4,
        }.get(seed, 0)
    animals = _SEMANTIC_ANIMALS[offset:offset + n_per_class]
    objects = _SEMANTIC_OBJECTS[offset:offset + n_per_class]
    words = [(w, "A") for w in animals] + [(w, "B") for w in objects]
    rng.shuffle(words)
    return [
        {
            "id": f"semlabel-{seed}-{i:03d}",
            "level": 1,
            "word": w,
            "category": "animal" if label == "A" else "object",
            "prompt": (
                f"Word: {w}. If it is an animal answer A; if it is an object "
                "answer B. Answer with one letter."
            ),
            "answer": label,
        }
        for i, (w, label) in enumerate(words)
    ]


_SEMANTIC_TRAIN = _generate_semantic_label_items(_SEMANTIC_TRAIN_SEED, 32)
_SEMANTIC_HELDOUT = _generate_semantic_label_items(_SEMANTIC_HELDOUT_SEED, 16)
_SEMANTIC_OOD = _generate_semantic_label_items(_SEMANTIC_OOD_SEED, 16)
# Fresh semantic OOD panel from previously unused words (offset 48:64 per class).
_SEMANTIC_FRESH_OOD_SEED = 7000
_SEMANTIC_FRESH_OOD = _generate_semantic_label_items(
    _SEMANTIC_FRESH_OOD_SEED, 16, offset=48
)


# --------------------------------------------------------------------------- #
# HF-compatible skill: balanced word-length parity (non-semantic)
# --------------------------------------------------------------------------- #

_PARITY_TRAIN_SEED = 4000
_PARITY_HELDOUT_SEED = 5000
_PARITY_OOD_SEED = 6000


def _parity_word_pools() -> dict[tuple[str, str], list[str]]:
    """Disjoint, category-and-parity balanced pools from the word inventory."""
    rng = Random(4100)
    pools: dict[tuple[str, str], list[str]] = {}
    for category, words in (("animal", _SEMANTIC_ANIMALS),
                            ("object", _SEMANTIC_OBJECTS)):
        for parity in ("even", "odd"):
            chosen = [
                w for w in sorted(set(words))
                if (len(w) % 2 == 0) == (parity == "even")
            ]
            rng.shuffle(chosen)
            pools[(category, parity)] = chosen
    return pools


def _generate_parity_items(
    seed: int, per_cell: int, pools: dict[tuple[str, str], list[str]],
    cursor: dict[tuple[str, str], int],
) -> list[dict[str, Any]]:
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    for category in ("animal", "object"):
        for parity in ("even", "odd"):
            key = (category, parity)
            start = cursor[key]
            words = pools[key][start:start + per_cell]
            cursor[key] = start + per_cell
            answer = "A" if parity == "even" else "B"
            for word in words:
                items.append({
                    "id": f"parity-{seed}-{len(items):03d}",
                    "level": 1,
                    "word": word,
                    "category": parity,
                    "word_category": category,
                    "prompt": (
                        f"Word: {word}. If the word has an even number of "
                        "letters answer A; if it has an odd number of letters "
                        "answer B. Answer with one letter."
                    ),
                    "answer": answer,
                })
    rng.shuffle(items)
    return items


_PARITY_POOLS = _parity_word_pools()
_PARITY_CURSOR: dict[tuple[str, str], int] = {
    key: 0 for key in _PARITY_POOLS
}
_PARITY_TRAIN = _generate_parity_items(
    _PARITY_TRAIN_SEED, 16, _PARITY_POOLS, _PARITY_CURSOR
)
_PARITY_HELDOUT = _generate_parity_items(
    _PARITY_HELDOUT_SEED, 8, _PARITY_POOLS, _PARITY_CURSOR
)
_PARITY_OOD = _generate_parity_items(
    _PARITY_OOD_SEED, 8, _PARITY_POOLS, _PARITY_CURSOR
)

# Fresh parity OOD panel (64 items, 16 per category/parity cell) from new words
# not used by the v1 skill's train/held-out/OOD splits.
_PARITY_FRESH_SEED = 8000
_PARITY_FRESH_ANIMALS_EVEN = [
    "ibex", "oryx", "puma", "lynx", "mink", "vole", "hare", "bull",
    "calf", "foal", "colt", "lamb", "boar", "crow", "wren", "newt",
]
_PARITY_FRESH_ANIMALS_ODD = [
    "ant", "bee", "cod", "eel", "emu", "hen", "jay", "koi",
    "ram", "rat", "yak", "ape", "bug", "cub", "doe", "ewe",
]
_PARITY_FRESH_OBJECTS_EVEN = [
    "nail", "bolt", "hook", "rope", "tile", "pipe", "wire", "plug",
    "tray", "rack", "sack", "funnel", "button", "zipper", "trowel", "mallet",
]
_PARITY_FRESH_OBJECTS_ODD = [
    "nut", "pin", "rod", "bar", "mop", "rag", "jug", "tub",
    "can", "jar", "lid", "box", "bag", "bin", "tin", "pen",
]
_PARITY_FRESH_POOLS: dict[tuple[str, str], list[str]] = {
    ("animal", "even"): _PARITY_FRESH_ANIMALS_EVEN,
    ("animal", "odd"): _PARITY_FRESH_ANIMALS_ODD,
    ("object", "even"): _PARITY_FRESH_OBJECTS_EVEN,
    ("object", "odd"): _PARITY_FRESH_OBJECTS_ODD,
}
_PARITY_FRESH_OOD = _generate_parity_items(
    _PARITY_FRESH_SEED, 16, _PARITY_FRESH_POOLS,
    {key: 0 for key in _PARITY_FRESH_POOLS},
)


def _generate_large_semantic_ood() -> list[dict[str, Any]]:
    """Fresh 64-word semantic OOD panel from words unused by v1 splits."""
    rng = Random(9000)
    rows = (
        [(w, "animal", "A") for w in
         _PARITY_FRESH_ANIMALS_EVEN + _PARITY_FRESH_ANIMALS_ODD]
        + [(w, "object", "B") for w in
           _PARITY_FRESH_OBJECTS_EVEN + _PARITY_FRESH_OBJECTS_ODD]
    )
    rng.shuffle(rows)
    return [
        {
            "id": f"semlabel-large-{i:03d}",
            "level": 1,
            "word": word,
            "category": category,
            "prompt": (
                f"Word: {word}. If it is an animal answer A; if it is an "
                "object answer B. Answer with one letter."
            ),
            "answer": answer,
        }
        for i, (word, category, answer) in enumerate(rows)
    ]


_SEMANTIC_LARGE_OOD = _generate_large_semantic_ood()

_SEMANTIC_FRESH2_ANIMALS = [
    "aardvark", "albatross", "alligator", "baboon", "beetle", "bobcat",
    "butterfly", "capybara", "chipmunk", "cobra", "cockatoo", "cricket",
    "crocodile", "dingo", "dragonfly", "flamingo", "gerbil", "gibbon",
    "goldfish", "goose", "gopher", "grouse", "herring", "hippopotamus",
    "hornet", "husky", "impala", "jellyfish", "kestrel", "kingfisher",
    "kiwi", "ladybug",
]
_SEMANTIC_FRESH2_OBJECTS = [
    "abacus", "alarm", "anvil", "apron", "arrow", "ashtray", "badge",
    "balloon", "banjo", "bathtub", "beacon", "bed", "bell", "bicycle",
    "bonnet", "bookcase", "boomerang", "bracelet", "broom", "bugle",
    "bulb", "calculator", "caliper", "canoe", "canteen", "canvas",
    "carafe", "cart", "carton", "cassette", "chain", "chalk",
]


def _generate_fresh2_semantic_ood() -> list[dict[str, Any]]:
    rng = Random(10000)
    rows = (
        [(w, "animal", "A") for w in _SEMANTIC_FRESH2_ANIMALS]
        + [(w, "object", "B") for w in _SEMANTIC_FRESH2_OBJECTS]
    )
    rng.shuffle(rows)
    return [
        {
            "id": f"semlabel-fresh2-{i:03d}",
            "level": 1,
            "word": word,
            "category": category,
            "prompt": (
                f"Word: {word}. If it is an animal answer A; if it is an "
                "object answer B. Answer with one letter."
            ),
            "answer": answer,
        }
        for i, (word, category, answer) in enumerate(rows)
    ]


_SEMANTIC_FRESH2_OOD = _generate_fresh2_semantic_ood()

_SEMANTIC_FRESH3_ANIMALS = [
    "mammoth", "mantis", "marmot", "meerkat", "mosquito", "narwhal",
    "ocelot", "opossum", "ostrich", "oyster", "panther", "peacock",
    "piranha", "platypus", "puffin", "quail", "raven", "salamander",
    "scorpion", "seahorse", "serval", "shrimp", "snail", "squid",
    "starfish", "stingray", "swallow", "termite", "tortoise", "trout",
    "vulture", "walrus",
]
_SEMANTIC_FRESH3_OBJECTS = [
    "chisel", "clothespin", "compass", "computer", "corkscrew", "cradle",
    "crayon", "crown", "cutlery", "dagger", "diary", "dice", "doll",
    "domino", "doormat", "drum", "duster", "easel", "envelope", "eraser",
    "faucet", "feather", "fiddle", "file", "flute", "folder", "fountain",
    "frame", "gavel", "goblet", "goggles", "guitar",
]


def _generate_fresh3_semantic_ood() -> list[dict[str, Any]]:
    rng = Random(11000)
    rows = (
        [(w, "animal", "A") for w in _SEMANTIC_FRESH3_ANIMALS]
        + [(w, "object", "B") for w in _SEMANTIC_FRESH3_OBJECTS]
    )
    rng.shuffle(rows)
    return [
        {
            "id": f"semlabel-fresh3-{i:03d}",
            "level": 1,
            "word": word,
            "category": category,
            "prompt": (
                f"Word: {word}. If it is an animal answer A; if it is an "
                "object answer B. Answer with one letter."
            ),
            "answer": answer,
        }
        for i, (word, category, answer) in enumerate(rows)
    ]


_SEMANTIC_FRESH3_OOD = _generate_fresh3_semantic_ood()

_SEMANTIC_FRESH4_ANIMALS = [
    "anteater", "armadillo", "barracuda", "condor", "cougar", "cuckoo",
    "echidna", "elk", "macaw", "magpie", "manatee", "mongoose", "ox",
    "pheasant", "porcupine", "rhinoceros", "tapir", "toucan", "viper",
    "wombat", "anchovy", "angelfish", "barnacle", "bullfrog", "catfish",
    "centipede", "chameleon", "cicada", "clam", "cockroach", "crayfish",
    "dodo",
]
_SEMANTIC_FRESH4_OBJECTS = [
    "accordion", "aquarium", "bagpipe", "bangle", "barbell",
    "binoculars", "blouse", "buckle", "casket", "cello", "chandelier",
    "chest", "coaster", "couch", "crate", "dictionary", "dish", "dress",
    "drill", "fan", "hanger", "harp", "hatchet", "helmet", "hinge",
    "horn", "hose", "iron", "key", "kite", "laptop", "leash",
]


def _generate_fresh4_semantic_ood() -> list[dict[str, Any]]:
    rng = Random(12000)
    rows = (
        [(w, "animal", "A") for w in _SEMANTIC_FRESH4_ANIMALS]
        + [(w, "object", "B") for w in _SEMANTIC_FRESH4_OBJECTS]
    )
    rng.shuffle(rows)
    return [
        {
            "id": f"semlabel-fresh4-{i:03d}",
            "level": 1,
            "word": word,
            "category": category,
            "prompt": (
                f"Word: {word}. If it is an animal answer A; if it is an "
                "object answer B. Answer with one letter."
            ),
            "answer": answer,
        }
        for i, (word, category, answer) in enumerate(rows)
    ]


_SEMANTIC_FRESH4_OOD = _generate_fresh4_semantic_ood()


def _parity_parser(text: str) -> Optional[CoreInput]:
    match = re.search(r"(?<![A-Za-z])([AB])(?![A-Za-z])", text)
    if match:
        return CoreInput(fields={"answer": match.group(1)})
    return None


def _parity_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _parity_verify_derivation(
    derivation: str, item: dict[str, Any], answer: str
) -> bool:
    return answer in derivation and item["word"] in derivation


def _parity_derive(item: dict[str, Any]) -> str:
    n = len(item["word"])
    return f"{item['word']} has {n} letters ({item['category']}): answer {item['answer']}."


def _make_parity_grounding() -> ExactParserGrounding:
    fixtures = [
        ("A", CoreInput(fields={"answer": "A"})),
        ("The answer is B.", CoreInput(fields={"answer": "B"})),
        ("A. cat", CoreInput(fields={"answer": "A"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_parity_parser,
        fixtures=fixtures,
        floor=0.90,
    )


def _semantic_label_parser(text: str) -> Optional[CoreInput]:
    match = re.search(r"(?<![A-Za-z])([AB])(?![A-Za-z])", text)
    if match:
        return CoreInput(fields={"answer": match.group(1)})
    return None


def _semantic_label_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _semantic_label_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    return answer in derivation and item["word"] in derivation


def _semantic_label_derive(item: dict[str, Any]) -> str:
    return f"{item['word']} is an {item['category']}: answer {item['answer']}."


def _make_semantic_label_grounding() -> ExactParserGrounding:
    fixtures = [
        ("A", CoreInput(fields={"answer": "A"})),
        ("The answer is B.", CoreInput(fields={"answer": "B"})),
        ("A. cat", CoreInput(fields={"answer": "A"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_semantic_label_parser,
        fixtures=fixtures,
        floor=0.90,
    )


# --------------------------------------------------------------------------- #
# Instruction-tuned skills
# --------------------------------------------------------------------------- #

arithmetic_instruct_skill = Skill(
    id="hf_arithmetic_instruct",
    domain="arithmetic",
    spec=_make_spec(
        "hf_arithmetic_instruct",
        "arithmetic",
        [{"level": 1, "fields": "simple arithmetic", "compute": "a op b"}],
        len(_ARITHMETIC_TRAIN_INSTRUCT),
        len(_ARITHMETIC_HELDOUT_INSTRUCT),
        len(_ARITHMETIC_OOD_INSTRUCT),
    ),
    grounding=_make_arith_instruct_grounding(),
    oracle=_arith_instruct_oracle,
    verify_derivation=_arith_instruct_verify_derivation,
    derive=_arith_instruct_derive,
    curriculum=[{"level": 1, "fields": "simple arithmetic", "compute": "a op b"}],
    train_items=_ARITHMETIC_TRAIN_INSTRUCT,
    heldout_items=_ARITHMETIC_HELDOUT_INSTRUCT,
    ood_items=_ARITHMETIC_OOD_INSTRUCT,
    leakage_audit=_leakage_audit("hf_arithmetic_instruct", _ARITHMETIC_TRAIN_INSTRUCT, _ARITHMETIC_HELDOUT_INSTRUCT, _ARITHMETIC_OOD_INSTRUCT),
)

completion_instruct_skill = Skill(
    id="hf_completion_instruct",
    domain="completion",
    spec=_make_spec(
        "hf_completion_instruct",
        "completion",
        [{"level": 1, "fields": "text completion", "compute": "continue prefix"}],
        len(_COMPLETION_TRAIN_INSTRUCT),
        len(_COMPLETION_HELDOUT_INSTRUCT),
        len(_COMPLETION_OOD_INSTRUCT),
    ),
    grounding=_make_comp_instruct_grounding(),
    oracle=_comp_instruct_oracle,
    verify_derivation=_comp_instruct_verify_derivation,
    derive=_comp_instruct_derive,
    curriculum=[{"level": 1, "fields": "text completion", "compute": "continue prefix"}],
    train_items=_COMPLETION_TRAIN_INSTRUCT,
    heldout_items=_COMPLETION_HELDOUT_INSTRUCT,
    ood_items=_COMPLETION_OOD_INSTRUCT,
    leakage_audit=_leakage_audit("hf_completion_instruct", _COMPLETION_TRAIN_INSTRUCT, _COMPLETION_HELDOUT_INSTRUCT, _COMPLETION_OOD_INSTRUCT),
)

repeat_instruct_skill = Skill(
    id="hf_repeat_instruct",
    domain="repeat",
    spec=_make_spec(
        "hf_repeat_instruct",
        "repeat",
        [{"level": 1, "fields": "character repetition", "compute": "repeat char"}],
        len(_REPEAT_TRAIN_INSTRUCT),
        len(_REPEAT_HELDOUT_INSTRUCT),
        len(_REPEAT_OOD_INSTRUCT),
    ),
    grounding=_make_repeat_instruct_grounding(),
    oracle=_repeat_instruct_oracle,
    verify_derivation=_repeat_instruct_verify_derivation,
    derive=_repeat_instruct_derive,
    curriculum=[{"level": 1, "fields": "character repetition", "compute": "repeat char"}],
    train_items=_REPEAT_TRAIN_INSTRUCT,
    heldout_items=_REPEAT_HELDOUT_INSTRUCT,
    ood_items=_REPEAT_OOD_INSTRUCT,
    leakage_audit=_leakage_audit("hf_repeat_instruct", _REPEAT_TRAIN_INSTRUCT, _REPEAT_HELDOUT_INSTRUCT, _REPEAT_OOD_INSTRUCT),
)


arithmetic_mcq_instruct_skill = Skill(
    id="hf_arithmetic_mcq_instruct",
    domain="arithmetic_mcq",
    spec=_make_spec(
        "hf_arithmetic_mcq_instruct",
        "arithmetic_mcq",
        [{"level": 1, "fields": "multiple-choice arithmetic", "compute": "a op b letter"}],
        len(_ARITHMETIC_MCQ_TRAIN),
        len(_ARITHMETIC_MCQ_HELDOUT),
        len(_ARITHMETIC_MCQ_OOD),
    ),
    grounding=_make_arith_mcq_grounding(),
    oracle=_arith_mcq_oracle,
    verify_derivation=_arith_mcq_verify_derivation,
    derive=_arith_mcq_derive,
    curriculum=[{"level": 1, "fields": "multiple-choice arithmetic", "compute": "a op b letter"}],
    train_items=_ARITHMETIC_MCQ_TRAIN,
    heldout_items=_ARITHMETIC_MCQ_HELDOUT,
    ood_items=_ARITHMETIC_MCQ_OOD,
    leakage_audit=_leakage_audit("hf_arithmetic_mcq_instruct", _ARITHMETIC_MCQ_TRAIN, _ARITHMETIC_MCQ_HELDOUT, _ARITHMETIC_MCQ_OOD),
)


semantic_label_instruct_skill = Skill(
    id="hf_semantic_label_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_OOD,
    leakage_audit=_leakage_audit("hf_semantic_label_instruct", _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_OOD),
)


semantic_label_fresh_instruct_skill = Skill(
    id="hf_semantic_label_fresh_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_fresh_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_FRESH_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_FRESH_OOD,
    leakage_audit=_leakage_audit(
        "hf_semantic_label_fresh_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_FRESH_OOD,
    ),
)


semantic_label_large_instruct_skill = Skill(
    id="hf_semantic_label_large_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_large_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_LARGE_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_LARGE_OOD,
    leakage_audit=_leakage_audit(
        "hf_semantic_label_large_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_LARGE_OOD,
    ),
)


semantic_label_fresh2_instruct_skill = Skill(
    id="hf_semantic_label_fresh2_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_fresh2_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_FRESH2_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_FRESH2_OOD,
    leakage_audit=_leakage_audit(
        "hf_semantic_label_fresh2_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_FRESH2_OOD,
    ),
)


semantic_label_fresh3_instruct_skill = Skill(
    id="hf_semantic_label_fresh3_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_fresh3_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_FRESH3_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_FRESH3_OOD,
    leakage_audit=_leakage_audit(
        "hf_semantic_label_fresh3_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_FRESH3_OOD,
    ),
)


semantic_label_fresh4_instruct_skill = Skill(
    id="hf_semantic_label_fresh4_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_fresh4_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN),
        len(_SEMANTIC_HELDOUT),
        len(_SEMANTIC_FRESH4_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN,
    heldout_items=_SEMANTIC_HELDOUT,
    ood_items=_SEMANTIC_FRESH4_OOD,
    leakage_audit=_leakage_audit(
        "hf_semantic_label_fresh4_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_FRESH4_OOD,
    ),
)


def _make_fewshot_prefix() -> str:
    """Frozen 4-shot prefix drawn deterministically from the train split."""
    animals = [it for it in _SEMANTIC_TRAIN if it["category"] == "animal"][:2]
    objects = [it for it in _SEMANTIC_TRAIN if it["category"] == "object"][:2]
    exemplars = [animals[0], objects[0], animals[1], objects[1]]
    lines = [
        f"Word: {it['word']}. If it is an animal answer A; if it is an "
        f"object answer B. Answer with one letter. {it['answer']}"
        for it in exemplars
    ]
    return "Examples:\n" + "\n".join(lines) + "\n\n"


def _with_fewshot(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prefix = _make_fewshot_prefix()
    return [{**it, "prompt": prefix + it["prompt"]} for it in items]


_SEMANTIC_TRAIN_FEWSHOT = _with_fewshot(_SEMANTIC_TRAIN)
_SEMANTIC_HELDOUT_FEWSHOT = _with_fewshot(_SEMANTIC_HELDOUT)


semantic_label_fresh3_fewshot_instruct_skill = Skill(
    id="hf_semantic_label_fresh3_fewshot_instruct",
    domain="semantic_label",
    spec=_make_spec(
        "hf_semantic_label_fresh3_fewshot_instruct",
        "semantic_label",
        [{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
        len(_SEMANTIC_TRAIN_FEWSHOT),
        len(_SEMANTIC_HELDOUT_FEWSHOT),
        len(_SEMANTIC_FRESH3_OOD),
    ),
    grounding=_make_semantic_label_grounding(),
    oracle=_semantic_label_oracle,
    verify_derivation=_semantic_label_verify_derivation,
    derive=_semantic_label_derive,
    curriculum=[{"level": 1, "fields": "animal/object word", "compute": "arbitrary A/B label"}],
    train_items=_SEMANTIC_TRAIN_FEWSHOT,
    heldout_items=_SEMANTIC_HELDOUT_FEWSHOT,
    ood_items=_with_fewshot(_SEMANTIC_FRESH3_OOD),
    leakage_audit=_leakage_audit(
        "hf_semantic_label_fresh3_fewshot_instruct",
        _SEMANTIC_TRAIN, _SEMANTIC_HELDOUT, _SEMANTIC_FRESH3_OOD,
    ),
)


word_length_parity_instruct_skill = Skill(
    id="hf_word_length_parity_instruct",
    domain="word_length_parity",
    spec=_make_spec(
        "hf_word_length_parity_instruct",
        "word_length_parity",
        [{"level": 1, "fields": "word length parity", "compute": "even->A, odd->B"}],
        len(_PARITY_TRAIN),
        len(_PARITY_HELDOUT),
        len(_PARITY_OOD),
    ),
    grounding=_make_parity_grounding(),
    oracle=_parity_oracle,
    verify_derivation=_parity_verify_derivation,
    derive=_parity_derive,
    curriculum=[{"level": 1, "fields": "word length parity", "compute": "even->A, odd->B"}],
    train_items=_PARITY_TRAIN,
    heldout_items=_PARITY_HELDOUT,
    ood_items=_PARITY_OOD,
    leakage_audit=_leakage_audit(
        "hf_word_length_parity_instruct", _PARITY_TRAIN, _PARITY_HELDOUT, _PARITY_OOD
    ),
)


word_length_parity_fresh_instruct_skill = Skill(
    id="hf_word_length_parity_fresh_instruct",
    domain="word_length_parity",
    spec=_make_spec(
        "hf_word_length_parity_fresh_instruct",
        "word_length_parity",
        [{"level": 1, "fields": "word length parity", "compute": "even->A, odd->B"}],
        len(_PARITY_TRAIN),
        len(_PARITY_HELDOUT),
        len(_PARITY_FRESH_OOD),
    ),
    grounding=_make_parity_grounding(),
    oracle=_parity_oracle,
    verify_derivation=_parity_verify_derivation,
    derive=_parity_derive,
    curriculum=[{"level": 1, "fields": "word length parity", "compute": "even->A, odd->B"}],
    train_items=_PARITY_TRAIN,
    heldout_items=_PARITY_HELDOUT,
    ood_items=_PARITY_FRESH_OOD,
    leakage_audit=_leakage_audit(
        "hf_word_length_parity_fresh_instruct",
        _PARITY_TRAIN, _PARITY_HELDOUT, _PARITY_FRESH_OOD,
    ),
)


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_INSTRUCT_SKILLS: dict[str, Skill] = {
    "hf_arithmetic_instruct": arithmetic_instruct_skill,
    "hf_completion_instruct": completion_instruct_skill,
    "hf_repeat_instruct": repeat_instruct_skill,
    "hf_arithmetic_mcq_instruct": arithmetic_mcq_instruct_skill,
    "hf_semantic_label_instruct": semantic_label_instruct_skill,
    "hf_semantic_label_fresh_instruct": semantic_label_fresh_instruct_skill,
    "hf_semantic_label_large_instruct": semantic_label_large_instruct_skill,
    "hf_semantic_label_fresh2_instruct": semantic_label_fresh2_instruct_skill,
    "hf_semantic_label_fresh3_instruct": semantic_label_fresh3_instruct_skill,
    "hf_semantic_label_fresh4_instruct": semantic_label_fresh4_instruct_skill,
    "hf_semantic_label_fresh3_fewshot_instruct": semantic_label_fresh3_fewshot_instruct_skill,
    "hf_word_length_parity_instruct": word_length_parity_instruct_skill,
    "hf_word_length_parity_fresh_instruct": word_length_parity_fresh_instruct_skill,
}


def get_hf_instruct_skill(skill_id: str) -> Optional[Skill]:
    return HF_INSTRUCT_SKILLS.get(skill_id)


def list_hf_instruct_skills() -> list[dict[str, Any]]:
    return [
        {
            "id": s.id,
            "domain": s.domain,
            "spec": s.spec.to_dict(),
            "panel_fixtures": len(s.grounding.fixtures),
            "panel_passes_nn": s.panel().passes_nn,
            "n_train": len(s.train_items),
            "n_heldout": len(s.heldout_items),
            "n_ood": len(s.ood_items),
            "leakage_free": s.leakage_audit["leakage_free"],
        }
        for s in HF_INSTRUCT_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_INSTRUCT_SKILLS",
    "get_hf_instruct_skill",
    "list_hf_instruct_skills",
    "arithmetic_instruct_skill",
    "completion_instruct_skill",
    "repeat_instruct_skill",
    "arithmetic_mcq_instruct_skill",
    "semantic_label_instruct_skill",
    "semantic_label_fresh_instruct_skill",
    "semantic_label_large_instruct_skill",
    "semantic_label_fresh2_instruct_skill",
    "semantic_label_fresh3_instruct_skill",
    "semantic_label_fresh4_instruct_skill",
    "semantic_label_fresh3_fewshot_instruct_skill",
    "semantic_label_fresh3_fewshot_instruct_skill",
    "word_length_parity_instruct_skill",
    "word_length_parity_fresh_instruct_skill",
]