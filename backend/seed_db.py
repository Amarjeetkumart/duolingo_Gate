"""
seed_db.py
----------
Loads subjects_units_seed.json (produced by the content-pipeline step)
into the database via the ORM. Idempotent — safe to re-run.

Usage:
    python seed_db.py path/to/subjects_units_seed.json
"""
import json
import sys
import re
from typing import List, Dict

import httpx

from app.database import SessionLocal
from app.models import Lesson, Question, Subject, Unit
from app.core.config import settings


LESSON_TEMPLATES = [
    ("foundation", "Foundation"),
    ("easy", "Practice"),
    ("medium", "Challenge"),
    ("hard_pyq", "PYQ Sprint"),
]


def _question_template(unit_title: str, lesson_title: str, index: int) -> dict:
    # A reliable, offline starter bank. These replace the old generic
    # "Concept check" placeholders and are intentionally self-contained.
    discrete_questions = [
        ("Let A = {1, 2, 3} and B = {3, 4}. What is A ∩ B?", {"A": "{1, 2, 3, 4}", "B": "{3}", "C": "{1, 2}", "D": "∅"}, "B", "The intersection contains elements common to both sets."),
        ("How many subsets does a set with 5 elements have?", {"A": "5", "B": "10", "C": "25", "D": "32"}, "D", "Each element is either included or excluded, giving 2^5 subsets."),
        ("The negation of ‘For every x, P(x)’ is:", {"A": "For every x, not P(x)", "B": "There exists x such that not P(x)", "C": "There exists x such that P(x)", "D": "Not P(x) for no x"}, "B", "Negating a universal quantifier changes it to an existential quantifier."),
        ("If a relation R on a set is reflexive, then it must contain:", {"A": "(a, b) for every a and b", "B": "(a, a) for every element a", "C": "(a, b) only when a ≠ b", "D": "No ordered pair"}, "B", "Reflexivity requires every element to be related to itself."),
        ("Which statement is logically equivalent to P → Q?", {"A": "P ∧ Q", "B": "P ∨ Q", "C": "¬P ∨ Q", "D": "¬P ∧ Q"}, "C", "An implication is false only when P is true and Q is false."),
        ("A function f: A → B is one-to-one if:", {"A": "Every element of B has a preimage", "B": "Different inputs have different outputs", "C": "Every input maps to every output", "D": "A and B have equal size"}, "B", "One-to-one means f(a) = f(b) implies a = b."),
        ("What is the value of 7 mod 3?", {"A": "0", "B": "1", "C": "2", "D": "3"}, "B", "7 = 2 × 3 + 1, so the remainder is 1."),
        ("If n is an even integer, which expression is always even?", {"A": "n + 1", "B": "n² + 1", "C": "2n + 1", "D": "n²"}, "D", "The square of an even integer is even."),
        ("Which of the following is a tautology?", {"A": "P ∧ ¬P", "B": "P ∨ ¬P", "C": "P → ¬P", "D": "¬(P ∨ ¬P)"}, "B", "By the law of excluded middle, P ∨ ¬P is always true."),
        ("The power set of the empty set has how many elements?", {"A": "0", "B": "1", "C": "2", "D": "Undefined"}, "B", "The only subset of the empty set is the empty set itself."),
    ]
    boolean_algebra_questions = [
        ("Using Boolean algebra, the expression A + A' is equal to:", {"A": "0", "B": "1", "C": "A", "D": "A'"}, "B", "A variable ORed with its complement is always 1 (complement law)."),
        ("Simplify the Boolean expression A·(A + B).", {"A": "A", "B": "B", "C": "A + B", "D": "A·B"}, "A", "By the absorption law, A(A + B) = A."),
        ("Which expression is equivalent to (A + B)'?", {"A": "A' + B'", "B": "A'B'", "C": "AB", "D": "A + B"}, "B", "De Morgan's law states that the complement of an OR is the AND of complements."),
        ("The Boolean expression A + A·B simplifies to:", {"A": "A", "B": "B", "C": "A·B", "D": "A + B"}, "A", "This is the absorption law: A + AB = A."),
        ("For A = 1 and B = 0, what is the value of A XOR B?", {"A": "0", "B": "1", "C": "A", "D": "Undefined"}, "B", "XOR is 1 when its two inputs are different."),
        ("Which gate is functionally complete by itself?", {"A": "AND", "B": "OR", "C": "NAND", "D": "XOR"}, "C", "Any Boolean function can be implemented using only NAND gates."),
        ("The dual of the Boolean expression A + 0 is:", {"A": "A·1", "B": "A + 1", "C": "A·0", "D": "A'·1"}, "A", "In a dual, + and · as well as 0 and 1 are interchanged."),
        ("Which expression represents A XNOR B?", {"A": "A'B + AB'", "B": "AB + A'B'", "C": "A + B", "D": "AB"}, "B", "XNOR is 1 precisely when both inputs have the same value."),
        ("Simplify (A·B) + (A·B').", {"A": "A", "B": "B", "C": "A·B", "D": "A + B"}, "A", "Factor A: A(B + B') = A·1 = A."),
        ("The complement of the Boolean expression A·B is:", {"A": "A'·B'", "B": "A' + B'", "C": "A + B", "D": "A·B'"}, "B", "By De Morgan's law, (AB)' = A' + B'."),
    ]
    subject_banks = {
        "algorithm": [
            ("In a sorted array of n distinct elements, the worst-case time complexity of binary search is:", {"A": "O(1)", "B": "O(log n)", "C": "O(n)", "D": "O(n log n)"}, "B", "Binary search halves the remaining search interval on every comparison."),
            ("Which traversal of a binary search tree visits its keys in sorted order?", {"A": "Preorder", "B": "Postorder", "C": "Inorder", "D": "Level order"}, "C", "An inorder traversal of a BST visits left subtree, root, then right subtree."),
            ("The worst-case running time of merge sort on n elements is:", {"A": "O(log n)", "B": "O(n)", "C": "O(n log n)", "D": "O(n²)"}, "C", "Merge sort has log n levels, each requiring O(n) merging work."),
        ],
        "programming": [
            ("In C, what does the expression 5 / 2 evaluate to when both operands are int?", {"A": "2", "B": "2.5", "C": "3", "D": "Compilation error"}, "A", "Integer division discards the fractional part."),
            ("What is the base case of a recursive function used for?", {"A": "To allocate memory", "B": "To stop recursive calls", "C": "To sort arguments", "D": "To create a loop"}, "B", "A base case prevents recursion from continuing indefinitely."),
            ("Accessing an array element by its index in a standard contiguous array takes:", {"A": "O(1)", "B": "O(log n)", "C": "O(n)", "D": "O(n log n)"}, "A", "The address is computed directly from the base address and index."),
        ],
        "theory": [
            ("A deterministic finite automaton recognizes exactly which class of languages?", {"A": "Regular languages", "B": "Context-free languages", "C": "Recursive languages", "D": "All languages"}, "A", "DFAs and regular expressions characterize the regular languages."),
            ("Which machine model recognizes context-free languages?", {"A": "Finite automaton", "B": "Pushdown automaton", "C": "Two-state machine", "D": "Combinational circuit"}, "B", "A pushdown automaton uses a stack and recognizes context-free languages."),
            ("The halting problem for Turing machines is:", {"A": "Decidable", "B": "Undecidable", "C": "Regular", "D": "Context-free"}, "B", "No algorithm can correctly decide halting for every program-input pair."),
        ],
        "compiler": [
            ("Which phase of a compiler converts characters into tokens?", {"A": "Lexical analysis", "B": "Parsing", "C": "Code generation", "D": "Linking"}, "A", "The lexical analyzer groups input characters into tokens."),
            ("A symbol table is primarily used by a compiler to store:", {"A": "Machine instructions only", "B": "Identifiers and their attributes", "C": "CPU registers", "D": "Source comments"}, "B", "It records names, types, scopes, and related identifier information."),
            ("Common subexpression elimination is an example of:", {"A": "Lexical analysis", "B": "Code optimization", "C": "Parsing", "D": "Syntax error recovery"}, "B", "It avoids recomputing an expression whose operands have not changed."),
        ],
        "organization": [
            ("Which memory is fastest in a typical memory hierarchy?", {"A": "Main memory", "B": "SSD", "C": "CPU registers", "D": "Hard disk"}, "C", "Registers are located in the CPU and have the lowest access latency."),
            ("Pipelining improves processor performance mainly by:", {"A": "Reducing instruction size", "B": "Increasing instruction throughput", "C": "Eliminating memory", "D": "Making every instruction one cycle"}, "B", "Multiple instructions can occupy different pipeline stages simultaneously."),
            ("An immediate addressing mode stores the operand:", {"A": "In a memory location", "B": "In the instruction itself", "C": "Only in a cache", "D": "On the stack"}, "B", "The constant value is encoded directly as part of the instruction."),
        ],
        "operating": [
            ("A process is in the ready state when it is:", {"A": "Executing on the CPU", "B": "Waiting for CPU allocation", "C": "Waiting for disk I/O", "D": "Terminated"}, "B", "Ready processes can run as soon as the scheduler assigns the CPU."),
            ("Which is a necessary condition for deadlock?", {"A": "Preemption of all resources", "B": "Circular wait", "C": "Unlimited memory", "D": "Round-robin scheduling"}, "B", "Circular wait is one of the four Coffman deadlock conditions."),
            ("Virtual memory allows a process to:", {"A": "Use only physical RAM", "B": "Use an address space larger than physical memory", "C": "Avoid page faults", "D": "Run without an OS"}, "B", "Pages can be kept on secondary storage and brought into RAM when needed."),
        ],
        "dbms": [
            ("In a relational database, a primary key must be:", {"A": "Unique and non-null", "B": "A duplicate value", "C": "A foreign key", "D": "Optional for every row"}, "A", "A primary key uniquely identifies each tuple and cannot be NULL."),
            ("Which SQL clause filters groups produced by GROUP BY?", {"A": "WHERE", "B": "HAVING", "C": "ORDER BY", "D": "SELECT"}, "B", "HAVING applies a condition to groups after aggregation."),
            ("An ER relationship with cardinality 1:N means:", {"A": "One entity relates to many entities", "B": "Many entities relate to one only", "C": "No entities relate", "D": "Every entity is unique"}, "A", "One instance on the first side can be associated with many on the second side."),
        ],
        "network": [
            ("Which OSI layer is responsible for end-to-end reliable delivery?", {"A": "Data link", "B": "Network", "C": "Transport", "D": "Application"}, "C", "Transport protocols such as TCP provide end-to-end delivery."),
            ("Which protocol maps an IPv4 address to a MAC address on a LAN?", {"A": "ARP", "B": "DNS", "C": "HTTP", "D": "FTP"}, "A", "ARP resolves an IPv4 address to a link-layer hardware address."),
            ("Routers primarily operate at which layer of the OSI model?", {"A": "Physical", "B": "Data link", "C": "Network", "D": "Presentation"}, "C", "Routers forward packets based on network-layer addresses."),
        ],
        "aptitude": [
            ("If the price of an item increases by 20% and then decreases by 20%, the net change is:", {"A": "No change", "B": "4% increase", "C": "4% decrease", "D": "20% decrease"}, "C", "Using 100 as a base: 100 × 1.2 × 0.8 = 96, a 4% decrease."),
            ("Choose the correctly spelled word.", {"A": "Accomodation", "B": "Acommodation", "C": "Accommodation", "D": "Accommadation"}, "C", "Accommodation has double c and double m."),
            ("All engineers are graduates. Some graduates are researchers. Which conclusion is definitely true?", {"A": "All researchers are engineers", "B": "Some engineers are researchers", "C": "All engineers are graduates", "D": "No graduate is a researcher"}, "C", "Only the first premise is universally guaranteed."),
        ],
    }

    normalized = unit_title.lower()
    if unit_title.strip().lower() == "boolean algebra":
        bank = boolean_algebra_questions
    elif any(word in normalized for word in ("combinational", "minimization", "number representations")):
        bank = boolean_algebra_questions
    elif any(word in normalized for word in ("searching", "asymptotic", "algorithm design")):
        bank = subject_banks["algorithm"]
    elif any(word in normalized for word in ("programming in c", "recursion", "arrays")):
        bank = subject_banks["programming"]
    elif any(word in normalized for word in ("regular expressions", "context-free", "turing")):
        bank = subject_banks["theory"]
    elif any(word in normalized for word in ("lexical", "runtime", "intermediate", "optimisation", "data flow")):
        bank = subject_banks["compiler"]
    elif any(word in normalized for word in ("machine instructions", "alu", "pipelining", "memory hierarchy")):
        bank = subject_banks["organization"]
    elif any(word in normalized for word in ("system calls", "deadlock", "scheduling", "virtual memory", "file systems")):
        bank = subject_banks["operating"]
    elif any(word in normalized for word in ("er‐model", "relational model")):
        bank = subject_banks["dbms"]
    elif any(word in normalized for word in ("layering", "data link", "routing", "transport", "application layer")):
        bank = subject_banks["network"]
    elif any(word in normalized for word in ("aptitude", "grammar", "vocabulary", "interpretation", "estimation", "logic", "shapes")):
        bank = subject_banks["aptitude"]
    else:
        bank = discrete_questions
    question_text, options, correct_answer, explanation = bank[(index - 1) % len(bank)]
    return {
        "order_index": index,
        "type": "mcq",
        "question_text": question_text,
        "options": options,
        "correct_answer": correct_answer,
        "explanation": explanation,
        "source": "original",
        "year": None,
    }


def _ensure_questions(db, lesson: Lesson, unit_title: str) -> None:
    existing_by_order = {
        question.order_index: question
        for question in db.query(Question).filter(Question.lesson_id == lesson.id).all()
    }
    # Upgrade old placeholder questions on re-seed, while preserving any
    # generated or manually authored content.
    for question in existing_by_order.values():
        if question.source == "original":
            template = _question_template(unit_title=unit_title, lesson_title=lesson.title, index=question.order_index)
            question.type = template["type"]
            question.question_text = template["question_text"]
            question.options = template["options"]
            question.correct_answer = template["correct_answer"]
            question.explanation = template["explanation"]
            question.source = template["source"]
            question.year = template["year"]

    # If there are no existing questions at all and a Gemini key is configured,
    # attempt to generate a full batch of questions via the Gemini / Generative
    # Language API. If generation fails for any reason, fall back to the
    # deterministic template questions so seeding remains idempotent.
    missing_indexes = [i for i in range(1, 11) if i not in existing_by_order]
    generated: List[Dict] = []
    if missing_indexes and settings.gemini_api_key:
        try:
            generated = _generate_questions_via_gemini(
                api_key=settings.gemini_api_key,
                unit_title=unit_title,
                lesson_title=lesson.title,
                count=len(missing_indexes),
            )
        except Exception:
            generated = []

    # Insert either generated questions (matched by order) or fall back to templates.
    for index in range(1, 11):
        if index in existing_by_order:
            continue

        gen_item = None
        for item in generated:
            if int(item.get("order_index", 0)) == index:
                gen_item = item
                break

        if gen_item:
            db.add(
                Question(
                    lesson_id=lesson.id,
                    order_index=int(gen_item.get("order_index", index)),
                    type=gen_item.get("type", "mcq"),
                    question_text=gen_item.get("question_text", ""),
                    options=gen_item.get("options") or {},
                    correct_answer=gen_item.get("correct_answer", ""),
                    explanation=gen_item.get("explanation", ""),
                    source=gen_item.get("source", "original"),
                    year=gen_item.get("year"),
                )
            )
        else:
            template = _question_template(unit_title=unit_title, lesson_title=lesson.title, index=index)
            db.add(
                Question(
                    lesson_id=lesson.id,
                    order_index=template["order_index"],
                    type=template["type"],
                    question_text=template["question_text"],
                    options=template["options"],
                    correct_answer=template["correct_answer"],
                    explanation=template["explanation"],
                    source=template["source"],
                    year=template["year"],
                )
            )


def _generate_questions_via_gemini(api_key: str, unit_title: str, lesson_title: str, count: int = 10) -> List[Dict]:
    """Call a Gemini / Generative Language endpoint to produce structured
    questions for a lesson. The function attempts to parse JSON output from the
    model and returns a list of question dicts matching the schema used by the
    seeder. If the external call fails or the response cannot be parsed, an
    empty list is returned.

    NOTE: To use this in production, set `GEMINI_API_KEY` in your .env and
    ensure the key has access to the Generative Language API. This implementation
    uses a generic HTTP call and attempts to parse JSON from the model text.
    """
    if not api_key:
        return []

    # Compose a focused prompt asking the model to emit a JSON array of
    # question objects. Each object must include fields used by the app.
    prompt = (
        f"Generate {count} exam-style questions for the unit '{unit_title}' "
        f"for the lesson '{lesson_title}'. Return a JSON array named 'questions' "
        "(top-level) where each element has: order_index (1-based), type ('mcq' or 'nat' or 'fill_blank'), "
        "question_text, options (object with keys 'A'..'D' for MCQs), correct_answer (e.g. 'A'), "
        "explanation (short reasoning), source ('generated' or 'pyq'), and year (nullable). "
        "Emit only valid JSON."
    )

    # Try Google Generative Language API (v1beta2) style request. This may
    # need adjustment depending on the exact Gemini endpoint and auth method
    # you use (API key vs OAuth2 bearer token). We use a short timeout.
    url = "https://generativelanguage.googleapis.com/v1beta2/models/text-bison-001:generate"
    params = {"key": api_key}
    body = {"prompt": {"text": prompt}, "temperature": 0.2, "maxOutputTokens": 800}

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, params=params, json=body)
            resp.raise_for_status()
            text = resp.json().get("candidates", [{}])[0].get("content", "") if resp.headers.get("content-type","").startswith("application/json") else resp.text
    except Exception:
        return []

    # Try to extract first JSON array or object from the model text.
    try:
        # Direct parse first
        parsed = json.loads(text)
        # Support either top-level list or {"questions": [...]} shape
        if isinstance(parsed, dict) and "questions" in parsed:
            return parsed["questions"]
        if isinstance(parsed, list):
            return parsed
    except Exception:
        # Extract JSON-looking substring
        m = re.search(r"(\[\s*\{.*\}\s*\])", text, re.S)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                return []

    return []


def seed(json_path: str):
    with open(json_path) as f:
        data = json.load(f)

    db = SessionLocal()
    try:
        for subj_data in data["subjects"]:
            subject = db.query(Subject).filter(Subject.key == subj_data["key"]).first()
            if subject is None:
                subject = Subject(
                    key=subj_data["key"],
                    name=subj_data["name"],
                    order_index=subj_data["order_index"],
                    weightage_percent=subj_data["weightage_percent"],
                )
                db.add(subject)
                db.flush()  # get subject.id
            else:
                subject.name = subj_data["name"]
                subject.order_index = subj_data["order_index"]
                if subj_data["weightage_percent"] is not None:
                    subject.weightage_percent = subj_data["weightage_percent"]

            for unit_data in subj_data["units"]:
                unit = (
                    db.query(Unit)
                    .filter(Unit.subject_id == subject.id, Unit.title == unit_data["title"])
                    .first()
                )
                if unit is None:
                    unit = Unit(
                        subject_id=subject.id,
                        order_index=unit_data["order_index"],
                        title=unit_data["title"],
                        concept_notes=unit_data["concept_notes"],
                    )
                    db.add(unit)
                else:
                    unit.order_index = unit_data["order_index"]
                    unit.concept_notes = unit_data["concept_notes"]

                if unit.id is None:
                    db.flush()

                for difficulty_tier, prefix in LESSON_TEMPLATES:
                    lesson = (
                        db.query(Lesson)
                        .filter(
                            Lesson.unit_id == unit.id,
                            Lesson.difficulty_tier == difficulty_tier,
                            Lesson.order_index == 1,
                        )
                        .first()
                    )
                    lesson_title = f"{prefix}: {unit.title}"
                    if lesson is None:
                        lesson = Lesson(
                            unit_id=unit.id,
                            title=lesson_title,
                            difficulty_tier=difficulty_tier,
                            order_index=1,
                            question_count=10,
                        )
                        db.add(lesson)
                        db.flush()
                    else:
                        lesson.title = lesson_title
                        lesson.question_count = 10

                    _ensure_questions(db, lesson, unit.title)

        db.commit()
        print(f"Seeded {len(data['subjects'])} subjects from {json_path}")
    finally:
        db.close()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "subjects_units_seed.json"
    seed(path)
