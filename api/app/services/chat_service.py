"""The conversation layer: read the intent, act on the current step, reply."""

import json
import re

from sqlmodel import Session, select

from api.app.models import Message, Observation, TaskSession
from api.app.schemas.message import ChatReply, MessageRead, MessageSend
from api.app.schemas.task_session import FieldSet
from api.app.services import (
    boundary,
    escalation_service,
    evidence_service,
    llm,
    replies,
    review_service,
    transcribe_service,
)
from api.app.services.intents import detect_intent
from api.app.services.numbers import (
    extract_numbers,
    extract_unit,
    format_number,
    same_unit,
)
from api.app.services.replies import say
from api.app.services.step_rules import MoveError, StepState
from api.app.services.task_session_service import (
    add_audit_log,
    get_session_detail,
    move_step,
)

# The copilot's wording lives in replies.py (English and Hindi). It never writes its own.
# Only the plain rules may act on these, because they change the record.
NEEDS_EXACT_WORDS = {"skip", "correction", "dont_know"}
YES = {
    "yes",
    "yes it is",
    "correct",
    "haan",
    "ha",
    "ji",
    "ji haan",
    "sahi hai",
    "हाँ",
    "हां",
    "जी",
    "सही है",
}
NO = {"no", "wrong", "nahi", "nahin", "galat", "galat hai", "नहीं", "गलत", "गलत है"}

AFTER_YES = {
    "save",
    "it",
    "this",
    "that",
    "please",
    "is",
    "correct",
    "right",
    "do",
    "kar",
    "karo",
    "dijiye",
    "सेव",
    "करो",
    "करें",
    "कर",
    "दो",
}


def _yes_or_no(text: str) -> str | None:
    """Only a bare yes or no counts. "No damage" is not a "no"."""
    words = " ".join(re.sub(r"[.,!?।]", " ", text.lower()).split())
    if words in YES:
        return "confirm"
    return "reject" if words in NO else None


def _pending(session_id: int, db: Session) -> dict | None:
    """The value the copilot's last message asked about, if it asked."""
    query = (
        select(Message)
        .where(Message.task_session_id == session_id, Message.sender == "copilot")
        .order_by(Message.id.desc())
    )
    last = db.exec(query).first()
    return json.loads(last.pending) if last and last.pending else None


def _label(session_id: int, field, db: Session) -> str:
    """The field's name in the worker's language (label_hi in the pack), else its label."""
    if replies.current_language() == "en":
        return field.label
    definition = evidence_service._definition(db.get(TaskSession, session_id), db)
    item = next((f for f in definition["fields"] if f["id"] == field.field_id), {})
    return item.get("label_hi") or field.label


def _instruction(session_id: int, step, db: Session) -> str:
    """The step's instruction in the worker's language (instruction_hi), else English."""
    if replies.current_language() != "en":
        definition = evidence_service._definition(db.get(TaskSession, session_id), db)
        item = next((s for s in definition["steps"] if s["id"] == step.step_id), {})
        if item.get("instruction_hi"):
            return item["instruction_hi"]
    return llm.rephrase(step.instruction, session_id, db)


def _apply_answer(session_id: int, step, answer: str, pending: dict, db: Session):
    """Yes saves the value with its recording. No saves nothing."""
    if answer == "reject":
        return say("rejected"), []
    if "note" in pending:  # a step with no values: the worker's words are the note
        return _save_step_note(session_id, step, pending["note"], db)
    field_id = pending["field_id"]
    data = FieldSet(
        value=pending["value"],
        source_type="voice",
        source_ref=("correction, " if pending.get("correction") else "")
        + f"evidence {pending['evidence_id']}",
    )
    evidence_service.set_field(
        session_id, field_id, data, db, audio_id=pending["evidence_id"]
    )
    closes_step = step and field_id in step.field_ids
    if closes_step and not _finish_step_if_complete(session_id, step.step_id, db):
        return say("photo_first"), [field_id]
    return say("saved", prompt=_prompt(session_id, db)), [field_id]


def _save_step_note(session_id: int, step, text: str, db: Session):
    """Keep the worker's words as this step's note, then finish the step if it can be."""
    evidence_service.add_note(
        session_id,
        evidence_service.NoteCreate(step_id=step.step_id, content=text),
        db,
    )
    if not _finish_step_if_complete(session_id, step.step_id, db):
        return say("photo_first"), []
    return say("saved", prompt=_prompt(session_id, db)), []


def _current_step(session_id: int, db: Session):
    """The step the chat is on. Optional steps come after all mandatory ones."""
    detail = get_session_detail(session_id, db)
    if detail.current_step_id:
        return next(s for s in detail.steps if s.step_id == detail.current_step_id)
    finished = (StepState.captured, StepState.skipped_with_reason)
    if any(s.mandatory and s.state not in finished for s in detail.steps):
        return None
    return next(
        (s for s in detail.steps if s.state == "pending" and not s.locked), None
    )


def _no_step_reply(session_id: int, db: Session) -> str:
    stuck = [
        s.step_id
        for s in get_session_detail(session_id, db).steps
        if s.state in (StepState.needs_attention, StepState.escalated)
    ]
    if stuck:
        return say("check_steps", steps=", ".join(stuck))
    return say("all_done")


def _prompt(session_id: int, db: Session) -> str:
    """Ask for what the current step still needs."""
    step = _current_step(session_id, db)
    if step is None:
        return _no_step_reply(session_id, db)
    instruction = _instruction(session_id, step, db)
    if not step.mandatory:
        return say("prompt_optional", instruction=instruction.rstrip(".।"))
    missing = [
        _label(session_id, f, db)
        for f in evidence_service.get_fields(session_id, db)
        if f.field_id in step.field_ids and f.status is None
    ]
    if missing:
        return say(
            "prompt_missing",
            instruction=instruction.rstrip(".।"),
            labels=", ".join(missing),
        )
    return instruction


def _finish_step_if_complete(session_id: int, step_id: str, db: Session) -> bool:
    """When every field of the step has an entry, capture it and start the next.

    Returns False when the step cannot close yet because a photo is still needed.
    """
    step = _current_step(session_id, db)
    fields = evidence_service.get_fields(session_id, db)
    if any(f.field_id in step.field_ids and f.status is None for f in fields):
        return True
    try:
        move_step(session_id, step_id, StepState.captured, None, db)
    except MoveError as error:
        if error.code != "evidence_incomplete":
            raise
        return False
    following = _current_step(session_id, db)
    # An optional step is only started once the worker replies to it.
    if following and following.mandatory:
        move_step(session_id, following.step_id, StepState.active, None, db)
    return True


def _correcting(session_id: int, db: Session) -> bool:
    """True when the copilot's last message asked for a corrected value."""
    query = (
        select(Message)
        .where(Message.task_session_id == session_id, Message.sender == "copilot")
        .order_by(Message.id.desc())
    )
    last = db.exec(query).first()
    return bool(last and replies.starts_a_correction(last.text))


def _read_number(text: str, field, label: str) -> tuple[str | None, str]:
    """(value, "") if exactly one number fits the field, else (None, what to say)."""
    numbers = extract_numbers(text)
    if len(numbers) != 1:  # never guess between numbers
        return None, say("one_number", label=label)
    unit = extract_unit(text)
    if unit and field.unit and not same_unit(unit, field.unit):
        return None, say("wrong_unit", label=label, unit=field.unit)
    return format_number(numbers[0]), ""


def _correct(session_id: int, intent: str, text: str, db: Session):
    """Replace the most recently recorded value. The old one stays in history."""
    query = (
        select(Observation)
        .where(Observation.task_session_id == session_id)
        .order_by(Observation.id.desc())
    )
    last = db.exec(query).first()
    if last is None:
        return say("nothing_to_correct", prompt=_prompt(session_id, db)), []

    field = next(
        f
        for f in evidence_service.get_fields(session_id, db)
        if f.field_id == last.field_id
    )
    label = _label(session_id, field, db)
    ask = say("correct_ask", label=label)

    if intent == "dont_know":
        evidence_service.mark_not_observed(session_id, field.field_id, text, db)
    else:
        value = text
        if field.type == "number":
            value, problem = _read_number(text, field, label)
            if value is None:
                return f"{ask} {problem}", []
        elif intent == "correction":  # the new text comes in the next message
            return ask, []
        data = FieldSet(value=value, source_type="manual", source_ref="correction")
        evidence_service.set_field(session_id, field.field_id, data, db)

    return say("corrected", prompt=_prompt(session_id, db)), [field.field_id]


def _topic(session_id: int, text: str, db: Session) -> dict | None:
    definition = evidence_service._definition(db.get(TaskSession, session_id), db)
    return boundary.topic_for(text, definition)


def _understand(session_id: int, text: str, db: Session) -> dict:
    """A topic the pack rules out wins. Then the plain rules, then the model."""
    if _topic(session_id, text, db):
        return {"label": "ask_conclusion", "confidence": 0.9, "method": "rule"}
    return llm.refine_intent(text, detect_intent(text), session_id, db)


def _escalate(session_id: int, step, question: str, db: Session) -> str:
    """Decline, keep the question for a reviewer and repeat only recorded facts."""
    step_id = step.step_id if step else None
    topic = _topic(session_id, question, db)
    reason = escalation_service.REASON
    if topic:
        reason = f"Outside this task: {topic['label']}"
    escalation_service.create(session_id, question, step_id, db, reason)
    facts = [
        f"{_label(session_id, f, db)}: {f.value}" + (f" {f.unit}" if f.unit else "")
        for f in evidence_service.get_fields(session_id, db)
        if f.value is not None
    ]
    parts = [say("refusal"), say("escalated")]
    if facts:
        parts.append(say("facts", facts=", ".join(facts)))
    parts.append(_prompt(session_id, db))
    return " ".join(parts)


def _act(session_id: int, step, detected: dict, text: str, db: Session):
    """Do what the message asks. Returns (reply text, field ids that changed)."""
    intent = detected["label"]
    if intent == "ask_conclusion":
        return _escalate(session_id, step, text, db), []
    if detected["method"] == "llm" and intent in NEEDS_EXACT_WORDS:
        return say("confirm_hint"), []
    answering = intent in ("provide_observation", "dont_know")
    if intent == "correction" or (answering and _correcting(session_id, db)):
        return _correct(session_id, intent, text, db)
    if intent == "go_back":
        return say("go_back"), []
    if intent == "other" or step is None:
        return _prompt(session_id, db), []
    if intent in ("repeat", "what_is_needed", "go_next"):
        return _prompt(session_id, db), []

    if intent == "skip":
        try:
            move_step(session_id, step.step_id, StepState.skipped_with_reason, text, db)
        except MoveError as error:
            return error.message, []
        return _prompt(session_id, db), []

    # What is left: an observation, or "I don't know".
    fields = evidence_service.get_fields(session_id, db)
    mine = [f for f in fields if f.field_id in step.field_ids]

    if not mine:  # a step with no fields takes a free note
        return _save_step_note(session_id, step, text, db)
    elif len(mine) > 1:
        return say("several_values"), []
    elif intent == "dont_know":
        evidence_service.mark_not_observed(session_id, mine[0].field_id, text, db)
    else:
        value = text
        if mine[0].type == "number":
            value, problem = _read_number(
                text, mine[0], _label(session_id, mine[0], db)
            )
            if value is None:
                return problem, []
        data = FieldSet(value=value, source_type="manual")
        evidence_service.set_field(session_id, mine[0].field_id, data, db)

    changed = [f.field_id for f in mine]
    if not _finish_step_if_complete(session_id, step.step_id, db):
        return say("photo_first"), changed
    return say("recorded", prompt=_prompt(session_id, db)), changed


def _save(db: Session, session_id: int, actor: str, **values) -> MessageRead:
    message = Message(task_session_id=session_id, **values)
    db.add(message)
    db.flush()
    add_audit_log(
        db,
        session_id,
        f"message_{message.sender}",
        message.text,
        actor=actor,
        step_id=message.step_id,
    )
    db.commit()
    db.refresh(message)
    # Convert now: a later commit would clear the database object.
    return MessageRead(**message.model_dump())


def send_message(session_id: int, data: MessageSend, db: Session) -> ChatReply:
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")
    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )
    text = data.text.strip()
    if not text:
        raise MoveError(422, "invalid_value", "The message cannot be empty")

    replies.set_language(replies.pick_language(data.lang, text))
    step = _current_step(session_id, db)
    if data.step_id and (step is None or data.step_id != step.step_id):
        raise MoveError(409, "wrong_step", "That is not the current step")
    if step and step.state == "pending":
        move_step(session_id, step.step_id, StepState.active, None, db)

    pending = _pending(session_id, db)
    answer = _yes_or_no(text) if pending else None
    if answer:
        intent = {"label": answer, "confidence": 0.9, "method": "rule"}
    else:
        intent = _understand(session_id, text, db)
    lang = replies.current_language()
    step_id = step.step_id if step else None
    worker_message = _save(
        db,
        session_id,
        actor=f"worker:{task_session.worker_id}",
        step_id=step_id,
        sender="worker",
        text=text,
        lang=lang,
        intent=intent["label"],
    )
    if answer:
        reply, changed = _apply_answer(session_id, step, answer, pending, db)
    else:
        reply, changed = _act(session_id, step, intent, text, db)
    copilot_message = _save(
        db,
        session_id,
        actor="copilot",
        step_id=step_id,
        sender="copilot",
        text=reply,
        lang=lang,
    )
    return ChatReply(
        worker_message=worker_message,
        copilot_message=copilot_message,
        intent=intent,
        observations=[
            evidence_service.get_history(session_id, field_id, db)[0]
            for field_id in changed
        ],
        session=get_session_detail(session_id, db),
    )


def _read_back(session_id: int, step, intent: str, heard: str, db: Session):
    """What to ask about a clear recording. Returns (reply, what is pending)."""
    if intent == "ask_conclusion":
        return _escalate(session_id, step, heard, db), None
    if intent == "dont_know":
        return say("type_dont_know"), None
    if intent not in ("provide_observation", "correction"):
        return _prompt(session_id, db), None

    fields = evidence_service.get_fields(session_id, db)
    correcting = intent == "correction" or _correcting(session_id, db)
    if correcting:
        query = (
            select(Observation)
            .where(Observation.task_session_id == session_id)
            .order_by(Observation.id.desc())
        )
        last = db.exec(query).first()
        mine = [f for f in fields if last and f.field_id == last.field_id]
    else:
        mine = [f for f in fields if step and f.field_id in step.field_ids]
    if not mine and step and intent == "provide_observation":
        # Nothing to fill in: the worker is telling us what they did. Read it back.
        return say("read_back_note", heard=heard), {"note": heard}
    if len(mine) != 1:
        return say("cannot_voice"), None

    field, value = mine[0], heard
    label = _label(session_id, field, db)
    if field.type == "number":
        value, problem = _read_number(heard, field, label)
        if value is None:
            return problem, None
    elif intent == "correction":
        return say("correct_ask", label=label), None
    unit = f" {field.unit}" if field.unit else ""
    reply = say("read_back", label=label, value=value, unit=unit)
    question = {"field_id": field.field_id, "value": value}
    if correcting:
        question["correction"] = True
    return reply, question


def send_voice(
    session_id: int, evidence_id: int, db: Session, requested: str = "auto"
) -> ChatReply:
    """A recording as a chat message. A value is saved only after a yes."""
    # Checks the session and the evidence, and applies the noise gate.
    evidence = transcribe_service.transcribe(session_id, evidence_id, db)
    worker = f"worker:{db.get(TaskSession, session_id).worker_id}"
    transcript = evidence.transcript
    heard = transcript["text"]
    lang = replies.pick_language(requested, heard, transcript.get("language"))
    replies.set_language(lang)
    step = _current_step(session_id, db)
    if step and step.state == "pending":
        move_step(session_id, step.step_id, StepState.active, None, db)
    step_id = step.step_id if step else None

    clear = transcript.get("quality", {}).get("passed", False)
    pending = _pending(session_id, db)
    answer = _yes_or_no(heard) if clear and pending else None
    intent = {"label": answer or "other", "confidence": 0.9, "method": "rule"}
    if clear and not answer:
        intent = llm.refine_intent(heard, detect_intent(heard), session_id, db)

    worker_message = _save(
        db,
        session_id,
        actor=worker,
        step_id=step_id,
        sender="worker",
        text=heard or "(unclear recording)",
        lang=lang,
        intent=intent["label"],
    )

    changed, question = [], None
    if not clear:
        # An unclear "yes" must not lose the question that is still open.
        reply, question = say("unclear"), pending
    elif answer:
        reply, changed = _apply_answer(session_id, step, answer, pending, db)
    else:
        reply, question = _read_back(session_id, step, intent["label"], heard, db)
        if question:
            question["evidence_id"] = evidence_id

    copilot_message = _save(
        db,
        session_id,
        actor="copilot",
        step_id=step_id,
        sender="copilot",
        text=reply,
        lang=lang,
        pending=json.dumps(question, ensure_ascii=False) if question else None,
    )
    return ChatReply(
        worker_message=worker_message,
        copilot_message=copilot_message,
        intent=intent,
        observations=[
            evidence_service.get_history(session_id, field_id, db)[0]
            for field_id in changed
        ],
        session=get_session_detail(session_id, db),
    )


def list_messages(session_id: int, db: Session) -> list[MessageRead]:
    if not db.get(TaskSession, session_id):
        raise ValueError("Task session not found")
    query = (
        select(Message)
        .where(Message.task_session_id == session_id)
        .order_by(Message.id)
    )
    return [MessageRead(**row.model_dump()) for row in db.exec(query).all()]


GAPS_SHOWN = 3  # more than this in one message is too much to read


def ask_gaps(session_id: int, lang: str, db: Session) -> MessageRead:
    """Put what is still open into the chat: values to check first, then what is missing.

    Asking twice in a row adds nothing: the same message is returned.
    """
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")
    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )
    gaps = review_service.gaps(session_id, lang, db)  # also sets the reply language
    gaps.sort(key=lambda gap: not gap["candidate_ids"])
    if not gaps:
        text = say("no_gaps")
    else:
        checking = sum(1 for gap in gaps if gap["candidate_ids"])
        lines = [gap["question"] for gap in gaps[:GAPS_SHOWN]]
        if len(gaps) > GAPS_SHOWN:
            lines.append(say("gaps_more", more=len(gaps) - GAPS_SHOWN))
        header = say("gaps_header", checking=checking, missing=len(gaps) - checking)
        text = "\n".join([header, *lines])

    query = (
        select(Message)
        .where(Message.task_session_id == session_id, Message.sender == "copilot")
        .order_by(Message.id.desc())
    )
    last = db.exec(query).first()
    if last and last.text == text:
        return MessageRead(**last.model_dump())
    return _save(
        db,
        session_id,
        actor="copilot",
        step_id=gaps[0]["step_id"] if gaps else None,
        sender="copilot",
        text=text,
        lang=replies.current_language(),
    )
