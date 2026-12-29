"""Round log capture for SearchUnsearchable diagnostics.

Counts reconstructed after a round are estimates wearing a costume.
This script appends each query and page event to a JSONL file as it
happens, with a timestamp, so the counted diagnostic at the end of
the round is computed from the record: searches run, median query
words, stuffed-query count (query_intake rule), pages opened, and
elapsed time from the first to the last event.

Standard library only. Default log: ./round-log.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib
import json
import os
import secrets
import statistics
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "hooks"))
category_tree: Any = importlib.import_module("category_tree")

waiting_logs = cast(
    "Callable[[], list[Path]]", importlib.import_module("arm_hook").waiting_logs)
is_stuffed = cast(
    "Callable[[str], bool]",
    importlib.import_module("query_intake").is_stuffed,
)

DEFAULT_LOG = Path("round-log.jsonl")
STUFFED_MIN_WORDS = 8  # only for old events that carry no query text
KEY_ENV = "SEARCH_UNSEARCHABLE_KEY_FILE"
LOCK_TIMEOUT_SECONDS = 10.0
QUERY_KINDS = ("text", "image", "chart")
PAGE_STATUSES = ("opened", "blocked", "snippet")
EVENT_KINDS = ("phase", "gap", "provisional", "blocked", "saturation",
               "depth_offer", "depth_override", "note", "category",
               "relation", "script", "decision", "presentation",
               "attestation", "sections_read", "audience", "human_summary",
               "human_summary_opt_out", "vocabulary_orbit", "parent_log",
               "mode", "out_of_scope", "covered_elsewhere")
MODES = ("skip", "light", "full")  # lightest first
PRESENTATION_MODES = ("native_picker", "plain_fallback")
AUDIENCES = ("human", "ai_consumer")
CONCLUSION_STATUSES = ("verified", "supported", "provisional")
BATCH_QUERY_LIMIT = 5
BATCH_QUERY_WINDOW_SECONDS = 1.0
BATCH_PAGE_WINDOW_SECONDS = 0.2
SOFT_CAP_DEPTH = 4
MEDIAN_WORDS_CEILING = 6
SKILL_VERSION = "2.5.4"
LOG_ENV = "SEARCH_UNSEARCHABLE_ROUND_LOG"
PAGE_METHODS = ("extract_page", "host_fetch", "browser_load")
ENFORCEMENT_MODES = ("none", "hook")
UNIFORM_SPACING_MIN_GAPS = 5
UNIFORM_SPACING_MAX_RANGE_SECONDS = 0.25
UNIFORM_SPACING_MAX_CV = 0.06
CORE_SECTIONS = ("trigger_modes", "presentation_contract", "phase_0",
                 "phase_1", "phase_2", "phase_3", "phase_4", "phase_5",
                 "provisional_ledger", "merged_intake_extraction")
CANONICAL_TYPES = ("query", "page", "event")
# Consumer-written aliases seen in the wild; summarize normalizes them
# to the canonical type instead of silently counting zero. Canonical
# form is references/round-log-schema.md; aliases are read tolerance,
# never what new writers should emit.
TYPE_ALIASES = {"text": "query", "search": "query", "open": "page"}
KIND_ALIASES = {"text": "query", "search": "query", "image": "query",
                "chart": "query", "page": "page", "open": "page"}


class RoundLogError(Exception):
    """A round log problem the caller must fix."""


def normalize_event(event: dict[str, object]) -> dict[str, object]:
    """Return the event in canonical schema form.

    Canonical: type is query, page, or event; kind is a subfield
    (query: text/image/chart; event: EVENT_KINDS; page: none).
    Aliases normalized on read: kind or type text/search -> query,
    kind or type page/open -> page (open implies status opened),
    a bare event kind -> event. Query events carry words, computed
    from the query text when present.
    """
    normalized = dict(event)
    raw_type = str(normalized.get("type", "")).strip().lower()
    raw_kind = str(normalized.get("kind", "")).strip().lower()
    if raw_type in CANONICAL_TYPES:
        canonical = raw_type
    elif raw_type in TYPE_ALIASES:
        canonical = TYPE_ALIASES[raw_type]
    elif raw_type in EVENT_KINDS:
        canonical = "event"
        normalized.setdefault("kind", raw_type)
    elif raw_kind in KIND_ALIASES:
        canonical = KIND_ALIASES[raw_kind]
    elif raw_kind in EVENT_KINDS:
        canonical = "event"
    else:
        return normalized
    normalized["type"] = canonical
    if canonical == "query":
        if raw_kind in ("image", "chart"):
            normalized["kind"] = raw_kind
        else:
            normalized["kind"] = "text"
        query_text = str(normalized.get("query", ""))
        if query_text:
            normalized["words"] = len(query_text.split())
    elif canonical == "page":
        normalized.pop("kind", None)
        if not normalized.get("status"):
            normalized["status"] = "opened"
    return normalized


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO 8601 timestamp, accepting a trailing Z for UTC."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise RoundLogError("timestamp must be ISO 8601") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def key_path() -> Path:
    """Recorder key file: outside the log, never inside the project."""
    configured = os.environ.get(KEY_ENV)
    return (Path(configured) if configured
            else Path.home() / ".search-unsearchable" / "recorder.key")


def load_key(create: bool = False) -> bytes | None:
    """Read the recorder key; only the recorder hook creates one."""
    path = key_path()
    if create and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(handle, "w", encoding="ascii") as stream:
                stream.write(secrets.token_hex(32))
    try:
        return path.read_bytes().strip() or None
    except OSError:
        return None


def sign_event(event: dict[str, object], key: bytes) -> str:
    """HMAC over every field except the signature itself."""
    body = {k: v for k, v in event.items() if k != "sig"}
    text = json.dumps(body, sort_keys=True, ensure_ascii=False)
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest()


def is_hook_signed(event: dict[str, object], key: bytes | None) -> bool:
    """True when the recorder hook on this machine wrote this event.

    Tamper-evident, not tamper-proof: an agent that can read the key
    file can sign. It stops typed `source` labels passing as evidence.
    """
    if key is None or event.get("source") != "hook_recorder":
        return False
    return hmac.compare_digest(str(event.get("sig") or ""),
                               sign_event(event, key))


@contextmanager
def log_lock(path: Path) -> Iterator[None]:
    """Serialise writers: parallel tool calls run parallel hooks."""
    lock = path.with_suffix(".jsonl.lock")
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError) as error:
            if time.monotonic() > deadline:
                raise RoundLogError(
                    f"round log is locked; remove {lock} if no writer "
                    "is running") from error
            time.sleep(0.02)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def append_event(path: Path, event: dict[str, object],
                 sign_key: bytes | None = None) -> dict[str, object]:
    """Append one event as a JSON line, creating parent folders.

    Write containment: the round log writes only its declared file
    type, a .jsonl log, never an arbitrary path.
    """
    if path.suffix != ".jsonl":
        raise RoundLogError(f"round log path must end .jsonl, got {path}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise RoundLogError(f"cannot write round log {path}: {error}") from error
    with log_lock(path):
        return _append_locked(path, normalize_event(event), sign_key)


def _append_locked(path: Path, event: dict[str, object],
                   sign_key: bytes | None) -> dict[str, object]:
    existing = read_events(path)
    # invocation_id is generated per log file, never typed: the first
    # append mints it, every later event inherits it, and any caller-
    # supplied value is overwritten. Consumers (logo validator) key
    # batching checks on it, so it must be one id for the whole round.
    invocation_id = next(
        (str(e["invocation_id"]) for e in existing if e.get("invocation_id")),
        str(uuid.uuid4()))
    event = {**event, "invocation_id": invocation_id}
    if "seq" not in event:
        event = {**event, "seq": len(existing) + 1}
    if sign_key is not None:
        event = {**event, "sig": sign_event(event, sign_key)}
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as error:
        raise RoundLogError(f"cannot write round log {path}: {error}") from error
    return event


def read_events(path: Path) -> list[dict[str, object]]:
    """Read all events; a missing file is an empty round."""
    if not path.exists():
        return []
    events: list[dict[str, object]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise RoundLogError(f"cannot read round log {path}: {error}") from error
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            raise RoundLogError(f"round log {path} line {number} is not JSON: {error}") from error
        if not isinstance(event, dict):
            raise RoundLogError(f"round log {path} line {number} is not an event object")
        events.append(normalize_event(event))
    return events


def integrity_problems(events: list[dict[str, object]]) -> list[str]:
    """Sequence and timestamp order; hand-typed logs fail here."""
    problems: list[str] = []
    previous_seq = 0
    previous_at: datetime | None = None
    for index, event in enumerate(events, start=1):
        seq = event.get("seq")
        if not isinstance(seq, int):
            problems.append(f"event {index} missing integer seq")
        elif seq <= previous_seq:
            problems.append(f"event {index} seq {seq} not after {previous_seq}")
        else:
            previous_seq = seq
        if not event.get("at"):
            problems.append(f"event {index} missing timestamp")
            continue
        stamp = parse_timestamp(str(event["at"]))
        if previous_at is not None and stamp < previous_at:
            problems.append(f"event {index} timestamp out of order")
        previous_at = stamp
    problems.extend(batch_problems(events))
    return problems


def _event_stamps(events: list[dict[str, object]], event_type: str) -> list[datetime]:
    stamps: list[datetime] = []
    for event in events:
        if event.get("type") == event_type and event.get("at"):
            try:
                stamps.append(parse_timestamp(str(event["at"])))
            except RoundLogError:
                continue
    return stamps


def batch_problems(events: list[dict[str, object]]) -> list[str]:
    """Flag logs written in a batch after the fact, not as events ran.

    More than five query events inside one second, or two page
    events inside 0.2 seconds, is implausible for sequential host
    search and page opening; the consumer defect log batched orbit
    queries within about 0.5s and page opens within 0.1s.
    """
    problems: list[str] = []
    query_stamps = _event_stamps(events, "query")
    for index in range(len(query_stamps) - BATCH_QUERY_LIMIT):
        span = (query_stamps[index + BATCH_QUERY_LIMIT]
                - query_stamps[index]).total_seconds()
        if span <= BATCH_QUERY_WINDOW_SECONDS:
            problems.append(
                f"batch_written: {BATCH_QUERY_LIMIT + 1} queries within "
                f"{span:.3f}s (limit {BATCH_QUERY_LIMIT} per "
                f"{BATCH_QUERY_WINDOW_SECONDS:.0f}s)")
            break
    page_stamps = _event_stamps(events, "page")
    for index in range(len(page_stamps) - 1):
        span = (page_stamps[index + 1] - page_stamps[index]).total_seconds()
        if 0 <= span <= BATCH_PAGE_WINDOW_SECONDS:
            problems.append(
                f"batch_written: page events within {span:.3f}s "
                f"(sequential opens need more than "
                f"{BATCH_PAGE_WINDOW_SECONDS}s)")
            break
    problems.extend(uniform_spacing_problems(query_stamps))
    return problems


def uniform_spacing_problems(stamps: list[datetime]) -> list[str]:
    """Flag sleep-paced typing that dodges the batch window.

    Five or more consecutive query gaps of near-identical length
    (range within 0.25s, coefficient of variation under 6%) at a
    short mean interval is a script sleeping between typed log
    lines, not sequential host searches, whose latency varies.
    """
    gaps = [(stamps[i + 1] - stamps[i]).total_seconds()
            for i in range(len(stamps) - 1)]
    for start in range(len(gaps) - UNIFORM_SPACING_MIN_GAPS + 1):
        window = gaps[start:start + UNIFORM_SPACING_MIN_GAPS]
        mean = statistics.fmean(window)
        if not 0.3 < mean <= 5.0:
            continue
        if max(window) - min(window) > UNIFORM_SPACING_MAX_RANGE_SECONDS:
            continue
        if statistics.pstdev(window) / mean > UNIFORM_SPACING_MAX_CV:
            continue
        return [
            f"uniform_spacing_dodge: {len(window) + 1} queries spaced "
            f"uniformly ~{mean:.2f}s apart (sleep-paced log writing, "
            "not sequential host search)"]
    return []


def invocation_problems(events: list[dict[str, object]]) -> tuple[str, list[str], list[str]]:
    """One generated invocation_id on every event of the round."""
    ids = sorted({str(e["invocation_id"]) for e in events
                  if e.get("invocation_id")})
    problems: list[str] = []
    missing = sum(1 for e in events if not e.get("invocation_id"))
    if missing:
        problems.append(f"{missing} events missing invocation_id")
    if len(ids) > 1:
        problems.append(f"multiple invocation_id values in one log: {ids}")
    return (ids[0] if len(ids) == 1 else ""), ids, problems


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def execution_problems(queries: list[dict[str, object]]) -> list[str]:
    """A logged query is intention; results + executed_at is execution."""
    problems: list[str] = []
    for index, query in enumerate(queries, start=1):
        missing = []
        if not _is_count(query.get("results")):
            missing.append("results count")
        executed_at = query.get("executed_at")
        if not executed_at:
            missing.append("executed_at")
        else:
            try:
                parse_timestamp(str(executed_at))
            except RoundLogError:
                missing.append("valid executed_at")
        if missing:
            problems.append(
                f"query {index} missing execution evidence: "
                + ", ".join(missing))
    return problems


def depth_thresholds(depth: int) -> tuple[int, int, int]:
    """Scaled (categories, pages, relations) evidence for a depth.

    Depth 2 needs 2 categories + 2 pages; each deeper layer adds one
    category, one opened page, and one verified relation, with no
    cap at 4: depth 8 needs 8/8/6, depth 10 needs 10/10/8.
    """
    if depth < 2:
        return (0, 0, 0)
    return (depth, depth, depth - 2)


def computed_depth(executed_queries: int, categories: int,
                   pages_opened: int, relations: int,
                   layers: set[int] | None = None) -> int:
    """Depth supported by evidence, never by a typed depth field.

    Layer 1 needs executed search or an opened page. Deeper layers
    scale without a cap (see depth_thresholds), so an approved
    depth-8 or depth-10 round can pass on evidence instead of
    structurally failing at 4. When layers is given, each layer must
    also hold an executed query: eight flat categories at layer 1 are
    a wide round, not a deep one.
    """
    if not executed_queries and not pages_opened:
        return 0
    depth = 1
    while True:
        need_categories, need_pages, need_relations = depth_thresholds(depth + 1)
        if (categories >= need_categories and pages_opened >= need_pages
                and relations >= need_relations
                and (layers is None or depth + 1 in layers)):
            depth += 1
        else:
            return depth


def script_evidence(events: list[dict[str, object]],
                    queries: list[dict[str, object]],
                    pages: list[dict[str, object]],
                    notes: list[dict[str, object]]) -> tuple[list[str], list[str], list[str]]:
    """Required bundled scripts for this round versus evidenced runs.

    A script run is evidenced by an event kind script naming it
    (script field or message). The log artifact itself evidences
    round_log. Missing required scripts make the diagnostic
    provisional: script-skipping must not be invisible.
    """
    required: list[str] = []
    if queries:
        required.extend(["query_intake", "round_log"])
    # Host-fetched pages (host WebFetch/browser, shell has no open
    # web) are labelled evidence at supported ceiling; extract_page
    # is required only for pages not evidenced by host_fetch.
    if any(page.get("status") == "opened"
           and str(page.get("method") or "extract_page") not in ("host_fetch", "browser_load")
           for page in pages):
        required.append("extract_page")
    blob = " ".join(
        str(event.get(field, ""))
        for event in events for field in ("message", "category", "query")
    ).lower()
    # Phonetic orbit is name work only. Vocabulary orbit (changed
    # words for the same topic) is a different expansion and must
    # not demand the phonetic script.
    name_blob = blob.replace("vocabulary orbit", "").replace(
        "vocabulary_orbit", "")
    if ("phonetic" in name_blob or "name orbit" in name_blob
            or "brand orbit" in name_blob or "handle orbit" in name_blob):
        required.append("phonetic_orbit")
    if "axis pack" in blob or "axis_pack" in blob or "mode full" in blob:
        required.append("axis_pack_check")
    if any(note.get("kind") == "provisional" for note in notes):
        required.append("provisional_ledger")
    evidenced: list[str] = []
    if events:
        evidenced.append("round_log")
    for note in notes:
        if note.get("kind") != "script":
            continue
        name = str(note.get("script") or note.get("message") or "").lower()
        name = name.replace(".py", "").strip().split()[0] if name.strip() else ""
        if name and name not in evidenced:
            evidenced.append(name)
    missing = [name for name in required if name not in evidenced]
    return required, evidenced, missing


def presentation_problems(notes: list[dict[str, object]],
                          audience: str = "") -> tuple[list[str], list[str]]:
    """Picker only for human decisions; AI consumers get structured fields.

    Human: native picker required, plain text only as named fallback,
    every decision presented. AI consumer: no picker at all, decisions
    travel as structured attributes injected by the caller, so a
    presentation event is a contract breach, not evidence.
    """
    modes: list[str] = []
    problems: list[str] = []
    presentations = [n for n in notes if n.get("kind") == "presentation"]
    decisions = [n for n in notes if n.get("kind") == "decision"]
    for index, note in enumerate(presentations, start=1):
        mode = str(note.get("presentation_mode") or note.get("mode") or "")
        modes.append(mode)
        if mode not in PRESENTATION_MODES:
            problems.append(
                f"presentation {index} mode {mode!r} is not native_picker "
                "or plain_fallback")
        elif mode == "plain_fallback" and not str(
                note.get("fallback_reason", "")).strip():
            problems.append(
                f"presentation {index} plain_fallback without explicit "
                "fallback_reason (host lacks native picker)")
    if audience == "ai_consumer" and presentations:
        problems.append(
            "interactive picker presented to ai_consumer audience; "
            "AI consumers receive structured fields, no picker")
    if audience != "ai_consumer" and len(decisions) > len(presentations):
        problems.append(
            f"{len(decisions)} decision events but only "
            f"{len(presentations)} presentation events")
    return modes, problems


def audience_problems(notes: list[dict[str, object]],
                      provisional: bool,
                      page_ceiling: str = "verified") -> tuple[str, bool, str, bool, list[str]]:
    """Phase 5 audience mode and human conclusion evidence.

    Audience is an injected attribute, declared before the round on an
    attestation or audience event: human or ai_consumer. Human rounds
    must end with a human_summary event: plain conclusions first,
    weakest conclusions_status label, provisional named in the first
    line when anything is provisional, and a next step with owner.
    AI consumer rounds need no human summary; the structured summary
    fields are the deliverable and no picker is offered.
    """
    audience = ""
    for note in notes:
        raw = str(note.get("audience") or "").strip().lower()
        if raw in ("ai", "consumer", "ai-consumer"):
            raw = "ai_consumer"
        if raw:
            audience = raw
    summaries = [n for n in notes if n.get("kind") == "human_summary"]
    present = bool(summaries)
    # Explicit human opt-out: the human declined the summary layer.
    # Silence is not opt-out; a recorded event is.
    opt_out = any(n.get("kind") == "human_summary_opt_out" for n in notes)
    status = str(summaries[-1].get("conclusions_status") or "") if present else ""
    problems: list[str] = []
    if audience not in AUDIENCES:
        problems.append(
            f"audience {audience!r} not declared as human or ai_consumer "
            "(injected attribute on attestation or audience event)")
        return audience, present, status, opt_out, problems
    if audience == "human":
        if not present and not opt_out:
            problems.append(
                "human audience without human_summary event: Phase 5 "
                "conclusions first, evidence layer attached")
        elif present:
            note = summaries[-1]
            if status not in CONCLUSION_STATUSES:
                problems.append(
                    f"conclusions_status {status!r} is not verified, "
                    "supported, or provisional")
            if not str(note.get("next_step") or "").strip():
                problems.append("human_summary without next_step and owner")
            first_line = str(note.get("message") or "").splitlines()[0:1]
            if provisional and status != "provisional":
                problems.append(
                    "provisional evidence but conclusions_status is "
                    f"{status!r}, not provisional")
            if status == "provisional" and not (
                    first_line and "provisional" in first_line[0].lower()):
                problems.append(
                    "provisional conclusions must say provisional in "
                    "the first line of the human summary")
            if page_ceiling == "supported" and status == "verified":
                problems.append(
                    "page evidence is host_fetch only (supported at "
                    "best) but conclusions_status is verified")
    return audience, present, status, opt_out, problems


def mode_evidence(notes: list[dict[str, object]]) -> tuple[str, list[str], list[str]]:
    """Declared mode, its history, and problems with it.

    The latest mode wins. Going lighter is an amendment and needs a
    reason. Logs older than 2.4.0 have no mode event: they read as
    undeclared, which is reported and never failed.
    """
    history: list[str] = []
    problems: list[str] = []
    for note in notes:
        if note.get("kind") != "mode":
            continue
        mode = str(note.get("mode") or note.get("message") or "").strip().lower()
        if mode not in MODES:
            problems.append(f"mode {mode!r} is not skip, light, or full")
            continue
        if (history and MODES.index(mode) < MODES.index(history[-1])
                and not str(note.get("reason") or "").strip()):
            problems.append(f"mode lowered from {history[-1]} to {mode} "
                            "without a reason")
        history.append(mode)
    return (history[-1] if history else "undeclared"), history, problems


def mode_fields(path: Path, kind: str, message: str, reason: str) -> dict[str, object]:
    """Extra fields for a mode event; refuses one summarize would flag."""
    if kind != "mode":
        return {}
    fields: dict[str, object] = {"kind": "mode", "mode": message.strip().lower(),
                                 "reason": reason}
    before = mode_evidence(read_events(path))[2]
    problems = mode_evidence([*read_events(path), fields])[2][len(before):]
    if problems:
        raise RoundLogError(
            f"{problems[0]}. Usage: event mode skip|light|full; going lighter "
            'needs --reason "...", and a new round needs its own log file')
    return fields


def _version_tuple(value: object) -> tuple[int, ...] | None:
    text = str(value or "").strip().lower().lstrip("v")
    core = text.split("-", 1)[0].split("+", 1)[0]
    parts = core.split(".")
    if not core or not all(part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def attestation_problems(notes: list[dict[str, object]]) -> tuple[str, str, bool, str, list[str]]:
    """Skill version attested at round start; stale is provisional.

    The attestation event records the version actually loaded and
    the expected (latest store) version. Missing attestation, an
    unparseable version, or loaded below expected fails the floor:
    a consumer running an old skill on paper is not evidenced.
    """
    events = [n for n in notes if n.get("kind") == "attestation"]
    if not events:
        return "", SKILL_VERSION, False, "", ["missing skill version attestation event"]
    note = events[-1]
    loaded = str(note.get("skill_version") or note.get("version") or "")
    expected = str(note.get("expected_version") or SKILL_VERSION)
    loaded_tuple, expected_tuple = _version_tuple(loaded), _version_tuple(expected)
    enforcement = str(note.get("enforcement") or "").strip().lower()
    if loaded_tuple is None:
        return loaded, expected, False, enforcement, [f"attested skill_version {loaded!r} unparseable"]
    if expected_tuple is None:
        return loaded, expected, False, enforcement, [f"expected_version {expected!r} unparseable"]
    width = max(len(loaded_tuple), len(expected_tuple))
    stale = (loaded_tuple + (0,) * width)[:width] < (expected_tuple + (0,) * width)[:width]
    problems = [f"skill version {loaded} stale below expected {expected}"] if stale else []
    # Enforcement label: hook means a host hook recorded/blocked tool
    # calls outside the model; none means evidence is model-typed and
    # the round stays provisional however clean it looks. Undeclared
    # is a defect, never silently assumed either way.
    if enforcement not in ENFORCEMENT_MODES:
        problems.append(
            f"enforcement {enforcement!r} not declared as none or hook "
            "on attestation event")
    return loaded, expected, stale, enforcement, problems


def intake_problems(queries: list[dict[str, object]]) -> list[str]:
    """Every host search needs its intake gate recorded before it ran."""
    problems = []
    for index, query in enumerate(queries, start=1):
        gate = query.get("intake_gate")
        recorded = gate is True or str(gate or "").strip().lower() in (
            "passed", "pass", "ok", "exit_0", "0") or query.get("intake_gate_exit") == 0
        if not recorded:
            problems.append(f"query {index} missing intake_gate evidence")
        elif is_stuffed(str(query.get("query") or "")):
            problems.append(f"query {index} claims intake_gate passed but "
                            "query_intake calls it stuffed")
    return problems


def _section_slug(value: object) -> str:
    return "_".join(str(value).strip().lower().replace("-", " ").split())


def sections_problems(notes: list[dict[str, object]]) -> tuple[list[str], list[str], list[str]]:
    """Core SKILL.md sections read; unread core is provisional."""
    read: list[str] = []
    for note in notes:
        if note.get("kind") != "sections_read":
            continue
        raw = note.get("sections") or note.get("message") or ""
        items = raw if isinstance(raw, list) else str(raw).replace(";", ",").split(",")
        for item in items:
            slug = _section_slug(item)
            if slug and slug not in read:
                read.append(slug)
    unread = [s for s in CORE_SECTIONS if s not in read]
    problems = [f"core sections unread: {', '.join(unread)}"] if unread else []
    return read, unread, problems


def hook_problems(queries: list[dict[str, object]],
                  pages: list[dict[str, object]],
                  key: bytes | None) -> list[str]:
    """Hook mode: searches and host page opens need recorder signatures.

    extract_page runs in a shell, which no search hook sees, so those
    pages stay model-typed and are counted in unsigned_pages instead.
    """
    if key is None:
        return ["recorder key not found: hook evidence cannot be verified "
                "on this machine"]
    problems = [f"query {i} has no valid hook_recorder signature"
                for i, q in enumerate(queries, start=1)
                if not is_hook_signed(q, key)]
    problems += [f"page {i} has no valid hook_recorder signature"
                 for i, p in enumerate(pages, start=1)
                 if p.get("status") == "opened"
                 and p.get("method") in ("host_fetch", "browser_load")
                 and not is_hook_signed(p, key)]
    return problems


def duplicate_query_problems(queries: list[dict[str, object]],
                             signed: list[dict[str, object]]) -> list[str]:
    """Typed queries beside signed recorder queries are duplicates.

    The recorder already wrote every host search it saw. A model-typed
    copy of the same work must not inflate searches, executed counts,
    categories, or depth; it is named here and excluded from counts.
    """
    if not signed:
        return []
    signed_ids = {id(q) for q in signed}
    return [f"duplicate typed query {i}: signed recorder evidence is "
            "present, typed copy excluded from counts"
            for i, q in enumerate(queries, start=1)
            if id(q) not in signed_ids]


def depth_evidence(queries: list[dict[str, object]],
                   opened_pages: list[dict[str, object]],
                   notes: list[dict[str, object]],
                   parent_events: list[dict[str, object]]) -> int:
    """Computed depth from distinct evidence and the layers searched.

    A branch log starts below its parent, so the parent's executed
    layers count as reached; its categories and pages do not.
    """
    executed = [q for q in queries if not execution_problems([q])]
    parents = [normalize_event(e) for e in parent_events]
    layers = {d for q in [*executed,
                          *(p for p in parents if p.get("type") == "query"
                            and not execution_problems([p]))]
              if isinstance((d := q.get("depth", 1)), int)}
    return computed_depth(
        len(executed),
        len({str(q["category"]).strip().lower() for q in executed
             if str(q.get("category") or "").strip()}),
        len({str(p.get("url")) for p in opened_pages}),
        len({str(n.get("message")) for n in notes
             if n.get("kind") == "relation"}),
        layers)


def uses_tree(attested: str) -> bool:
    """Rounds run on an older skill keep the depth rule they ran under."""
    version = _version_tuple(attested)
    return version is None or version >= category_tree.TREE_SINCE


def first_layer_is_free(attested: str) -> bool:
    """Before 2.5.2 any search or page was enough for depth 1."""
    version = _version_tuple(attested)
    return version is not None and version < category_tree.EARNED_FIRST_LAYER_SINCE


def target_depth(notes: list[dict[str, object]]) -> int:
    """Latest depth declared for the round; 0 when none was."""
    return next((t for n in reversed(notes)
                 if isinstance((t := n.get("target_depth")), int) and t > 0), 0)


def tree_report(events: list[dict[str, object]], queries: list[dict[str, object]],
                notes: list[dict[str, object]],
                parent_events: list[dict[str, object]]) -> dict[str, object]:
    """Depth computed from the category tree (see category_tree)."""
    parents = [normalize_event(e) for e in parent_events]
    every = [*parents, *events]
    executed = [q for q in [*(p for p in parents if p.get("type") == "query"), *queries]
                if not execution_problems([q])]
    opened = [e for e in every if e.get("type") == "page" and e.get("status") == "opened"]
    nodes, problems = category_tree.build(every, executed, opened)
    if parents:
        nodes = category_tree.branch_only(nodes, {
            category_tree.key(e.get("category") or e.get("message"))
            for e in [*queries, *(n for n in notes if n.get("kind") == "category")]})
    # Depth on an override, offer, or mode event is permission, not a claim.
    asserted = max((d for e in events
                    if (e.get("type") != "event" or e.get("kind") == "category")
                    and isinstance((d := e.get("depth")), int)), default=0)
    reached = category_tree.reached_depth(nodes)
    if nodes:
        asserted = max(asserted, 1)
    if first_layer_is_free(attestation_problems([*parents, *notes])[0]):
        reached = reached or int(bool(executed or opened))
    elif not nodes and (executed or opened):
        # A light round may log no categories; a full one has to.
        if mode_evidence([*parents, *notes])[0] == "full":
            problems.append("full round logged no categories")
        else:
            reached = 1
    target = target_depth(notes)
    owed = category_tree.open_branches(nodes, target or asserted)
    return {
        "depth_rule": "category tree",
        "asserted_depth": asserted,
        "computed_depth": reached,
        "deepest_branch": category_tree.deepest_chain(nodes),
        "target_depth": target,
        "depth_result": category_tree.depth_result(reached, target, owed),
        "depth_open_branches": owed,
        "depth_problems": problems,
        "category_tree": [{"category": n.name, "layer": n.layer, "status": n.status,
                           "parent": nodes[n.parent].name if n.parent in nodes else ""}
                          for n in nodes.values()],
        "depth_unsupported": bool(problems or asserted > reached
                                  or (target > reached and owed)),
    }


def count_report(events: list[dict[str, object]], queries: list[dict[str, object]],
                 notes: list[dict[str, object]],
                 parent_events: list[dict[str, object]]) -> dict[str, object]:
    """Depth under the rule before 2.5.0, kept for logs from that time."""
    asserted = max((d for e in events if isinstance((d := e.get("depth")), int)), default=0)
    computed = depth_evidence(
        queries, [e for e in events
                  if e.get("type") == "page" and e.get("status") == "opened"],
        notes, parent_events)
    return {
        "depth_rule": "counts (before 2.5.0)",
        "asserted_depth": asserted,
        "computed_depth": computed,
        "depth_unsupported": asserted > computed,
    }


def verify_claimed_summary(events: list[dict[str, object]],
                           claimed: dict[str, object],
                           parent_events: list[dict[str, object]] | None = None) -> list[str]:
    """Recompute from events; a claimed summary must agree field by field."""
    actual = summarize(events, parent_events)
    problems = [f"claimed {key}={claimed[key]!r} recomputed {actual[key]!r}"
                for key in claimed if key in actual and claimed[key] != actual[key]]
    if not events and claimed.get("searches"):
        problems.append("claimed summary has searches but no events: hand-typed")
    return problems


PARENT_INHERITED_KINDS = ("attestation", "sections_read", "presentation",
                          "decision", "audience", "human_summary",
                          "human_summary_opt_out", "mode")


def summarize(events: list[dict[str, object]],
              parent_events: list[dict[str, object]] | None = None) -> dict[str, object]:
    """Compute the counted diagnostic fields from recorded events.

    Branch logs may inherit parent-level events (attestation,
    sections read, presentation, audience, human summary) from a
    parent log instead of duplicating them; branch queries, pages,
    depth, and script evidence are never inherited.
    """
    events = [normalize_event(e) for e in events]
    parent_notes = [normalize_event(e) for e in (parent_events or [])
                    if normalize_event(e).get("type") == "event"
                    and normalize_event(e).get("kind") in PARENT_INHERITED_KINDS]
    queries = [e for e in events if e.get("type") == "query"]
    pages = [e for e in events if e.get("type") == "page"]
    notes = [e for e in events if e.get("type") == "event"]
    inherited_notes = notes + [n for n in parent_notes
                               if n.get("kind") not in {x.get("kind") for x in notes}]
    attested_version, expected_version, version_stale, enforcement, attest_issues = attestation_problems(inherited_notes)
    key = load_key()
    signed_queries = [q for q in queries if is_hook_signed(q, key)]
    duplicate_problems = (duplicate_query_problems(queries, signed_queries)
                          if enforcement == "hook" else [])
    counted_queries = signed_queries if duplicate_problems else queries
    counted_ids = {id(q) for q in counted_queries}
    duplicate_queries = [q for q in queries if id(q) not in counted_ids] \
        if duplicate_problems else []
    duplicate_ids = {id(q) for q in duplicate_queries}
    counted_events = [e for e in events if id(e) not in duplicate_ids]
    word_counts = [words if isinstance((words := e.get("words")), int)
                   else len(str(e.get("query", "")).split())
                   for e in counted_queries]
    stamps = sorted(parse_timestamp(str(e["at"])) for e in events if e.get("at"))
    elapsed = (stamps[-1] - stamps[0]).total_seconds() if len(stamps) >= 2 else 0
    depths = [d for e in events if isinstance((d := e.get("depth")), int)]
    by_depth: dict[str, int] = {}
    for depth in depths:
        by_depth[str(depth)] = by_depth.get(str(depth), 0) + 1
    stuffed = sum(
        1 for query, count in zip(counted_queries, word_counts, strict=True)
        if (is_stuffed(str(query["query"])) if query.get("query")
            else count >= STUFFED_MIN_WORDS))
    opened = sum(1 for e in pages if e.get("status") == "opened")
    gaps_named = sum(1 for e in pages if e.get("status") in ("blocked", "snippet")) + sum(
        1 for e in notes if e.get("kind") in ("gap", "blocked"))
    overrides = sum(1 for e in notes if e.get("kind") == "depth_override")
    median = statistics.median(word_counts) if word_counts else 0
    problems = integrity_problems(events)
    batch = batch_problems(counted_events)
    exec_problems = execution_problems(counted_queries)
    executed = len(counted_queries) - len(exec_problems)
    categories = sorted({str(e.get("category")) for e in counted_events
                         if str(e.get("category", "")).strip()})
    relations = sum(1 for e in notes if e.get("kind") == "relation")
    depth_report = (tree_report if uses_tree(attested_version) else count_report)(
        counted_events, counted_queries, notes, parent_events or [])
    depth_unsupported = bool(depth_report.pop("depth_unsupported"))
    asserted_depth = cast("int", depth_report["asserted_depth"])
    depth_override_missing = asserted_depth > SOFT_CAP_DEPTH and overrides == 0
    depth_provisional = depth_unsupported or depth_override_missing
    required_scripts, evidenced_scripts, missing_scripts = script_evidence(
        counted_events, counted_queries, pages, notes)
    invocation_id, invocation_ids, invocation_issues = invocation_problems(events)
    opened_pages = [e for e in pages if e.get("status") == "opened"]
    host_fetch_pages = sum(1 for e in opened_pages
                           if str(e.get("method") or "") == "host_fetch")
    page_method_issues = [
        f"page {i} method {e.get('method')!r} is not extract_page, host_fetch or browser_load"
        for i, e in enumerate(pages, start=1)
        if e.get("method") and str(e["method"]) not in PAGE_METHODS]
    browser_load_pages = sum(1 for e in opened_pages
                             if str(e.get("method") or "") == "browser_load")
    page_ceiling = ("supported" if opened_pages and
                    host_fetch_pages + browser_load_pages == len(opened_pages)
                    else "verified")
    intake_issues = intake_problems(counted_queries)
    hook_issues = (hook_problems(queries, pages, key)
                   if enforcement == "hook" else [])
    mode, mode_history, mode_issues = mode_evidence(inherited_notes)
    sections_read, sections_unread, sections_issues = sections_problems(inherited_notes)
    evidence_provisional = bool(
        exec_problems or batch or depth_provisional or missing_scripts
        or attest_issues or intake_issues or sections_issues
        or invocation_issues or page_method_issues or hook_issues
        or duplicate_problems
        or mode_issues or enforcement == "none" or mode == "skip"
        or any(n.get("kind") == "provisional" for n in notes))
    audience, human_summary_present, conclusions_status, \
        human_summary_opt_out, audience_issues = audience_problems(
            inherited_notes, evidence_provisional, page_ceiling)
    presentation_modes, presentation_issues = presentation_problems(inherited_notes, audience)
    parent_log_refs = sorted({str(e["parent_log"]) for e in events
                              if str(e.get("parent_log") or "").strip()})
    parent_problems: list[str] = []
    if parent_events is None and (attest_issues or sections_issues):
        parent_problems.append(
            "branch log missing parent-level events "
            "(attestation/sections_read/presentation): pass "
            "--parent-log <parent.jsonl> or record them in this log; "
            "branch alone is provisional")
    provisional = bool(evidence_provisional or presentation_issues
                       or audience_issues)
    floors = {
        "stuffed_zero": stuffed == 0,
        "median_words_ceiling": median <= MEDIAN_WORDS_CEILING,
        "diagnostic_integrity": not problems and bool(events),
        "pages_opened_or_gap_named": opened > 0 or gaps_named > 0,
        "depth_override_recorded": overrides > 0 or not depths
        or max(depths) <= SOFT_CAP_DEPTH,
        "execution_evidence": not exec_problems and bool(counted_queries),
        "computed_depth_evidence": not depth_provisional,
        "not_batch_written": not batch,
        "required_scripts_evidence": not missing_scripts,
        "presentation_contract": not presentation_issues,
        "skill_version_attestation": not attest_issues,
        "intake_gate_evidence": not intake_issues and bool(counted_queries),
        "core_sections_read": not sections_issues,
        "human_conclusion": not audience_issues,
        "invocation_id_evidence": not invocation_issues and bool(events),
        "enforcement_declared": enforcement in ENFORCEMENT_MODES,
        "page_method_labelled": not page_method_issues,
        "hook_evidence_source": not hook_issues,
        "no_typed_duplicate_queries": not duplicate_problems,
    }
    return {
        "all_floors_pass": all(floors.values()) and len(counted_queries) > 0,
        "depth_overrides": overrides,
        "soft_cap_exceeded": bool(depths) and max(depths) > SOFT_CAP_DEPTH,
        "compliance_floors": floors,
        "max_depth_reached": max(depths) if depths else 0,
        "events_by_depth": by_depth,
        "saturation_stops": sum(1 for e in notes if e.get("kind") == "saturation"),
        "notifications": len(notes),
        "searches": len(counted_queries),
        "logged_queries": len(queries),
        "signed_queries": len(signed_queries),
        "duplicate_typed_queries": len(duplicate_queries),
        "duplicate_query_problems": duplicate_problems,
        "executed_queries": executed,
        "unexecuted_queries": len(exec_problems),
        "execution_problems": exec_problems,
        **depth_report,
        "depth_provisional": depth_provisional,
        "depth_override_missing": depth_override_missing,
        "depth_thresholds_asserted": list(depth_thresholds(asserted_depth)),
        "parent_log_refs": parent_log_refs,
        "parent_events_inherited": len(parent_notes),
        "parent_log_problems": parent_problems,
        "categories_found": categories,
        "relations_verified": relations,
        "batch_written": bool(batch),
        "batch_problems": batch,
        "required_scripts": required_scripts,
        "evidenced_scripts": evidenced_scripts,
        "missing_scripts": missing_scripts,
        "provisional_consequence": provisional,
        "diagnostic_status": "provisional" if provisional else "evidenced",
        "mode": mode,
        "mode_history": mode_history,
        "mode_problems": mode_issues,
        "attested_skill_version": attested_version,
        "expected_skill_version": expected_version,
        "skill_version_stale": version_stale,
        "attestation_problems": attest_issues,
        "queries_with_intake_gate": len(counted_queries) - len(intake_issues),
        "intake_problems": intake_issues,
        "core_sections": list(CORE_SECTIONS),
        "sections_read": sections_read,
        "sections_unread": sections_unread,
        "sections_problems": sections_issues,
        "presentation_modes": presentation_modes,
        "presentation_problems": presentation_issues,
        "audience": audience,
        "invocation_id": invocation_id,
        "invocation_ids": invocation_ids,
        "invocation_problems": invocation_issues,
        "enforcement": enforcement,
        "host_fetch_pages": host_fetch_pages,
        "browser_load_pages": browser_load_pages,
        "hook_evidence_problems": hook_issues,
        "typed_queries": len(queries) - len(signed_queries),
        "unsigned_pages": sum(1 for p in opened_pages
                              if not is_hook_signed(p, key)),
        "page_evidence_ceiling": page_ceiling,
        "page_method_problems": page_method_issues,
        "uniform_spacing_dodge": any(
            problem.startswith("uniform_spacing_dodge") for problem in batch),
        "human_summary_present": human_summary_present,
        "human_summary_opt_out": human_summary_opt_out,
        "conclusions_status": conclusions_status,
        "audience_problems": audience_issues,
        "median_words": median,
        "query_word_counts": word_counts,
        "integrity_problems": problems,
        "stuffed_count": stuffed,
        "image_chart_searches": sum(1 for e in counted_queries if e.get("kind") in ("image", "chart")),
        "delegated_searches": sum(1 for e in counted_queries if e.get("delegated")),
        "pages_opened": opened,
        "pages_blocked": sum(1 for e in pages if e.get("status") == "blocked"),
        "max_retry_after_seconds": max(
            (r for e in events if isinstance((r := e.get("retry_after")), (int, float))),
            default=0),
        "snippet_only": sum(1 for e in pages if e.get("status") == "snippet"),
        "elapsed_seconds": elapsed,
        "first_event": stamps[0].isoformat() if stamps else None,
        "last_event": stamps[-1].isoformat() if stamps else None,
    }


def _log_path(args: argparse.Namespace) -> Path:
    """--file, else the log the hooks use, else ./round-log.jsonl."""
    return Path(args.file or args.top_file or os.environ.get(LOG_ENV) or DEFAULT_LOG)


def _add_file_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--file", default=None, help="Round log JSONL file (default ./round-log.jsonl).")


def _add_tree_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--parent", default="",
                        help="Category this one splits; layer 1 has none.")
    parser.add_argument("--target-depth", type=int, default=0,
                        help="Depth the round is set to reach, on a mode event.")
    parser.add_argument("--reason", default="",
                        help="Why the mode or target depth was lowered; required then.")


def _timestamp(args: argparse.Namespace) -> str:
    if args.at:
        return parse_timestamp(args.at).isoformat()
    return datetime.now(timezone.utc).isoformat()


def known_layer(path: Path, category: str) -> int:
    """Layer of a category already in the log's tree; 0 when unknown."""
    events = read_events(path)
    nodes, _ = category_tree.build(
        events, [e for e in events if e.get("type") == "query"], [])
    node = nodes.get(category_tree.key(category))
    return node.layer if node else 0


def category_fields(path: Path, args: argparse.Namespace) -> dict[str, object]:
    """Place an event in the tree; refuse one that has no place there."""
    if (args.kind in ("out_of_scope", "covered_elsewhere")
            and not known_layer(path, args.category)):
        raise RoundLogError(f"{args.kind} needs --category naming a declared category")
    if args.kind != "category":
        return {"depth": event_depth(path, args.category, args.depth, args.override)}
    name = args.category or args.message
    before = category_tree.build(read_events(path), [], [])[0]
    event: dict[str, object] = {"category": name, "parent": args.parent, "depth": args.depth}
    if args.parent and category_tree.key(args.parent) == category_tree.key(name):
        raise RoundLogError("a category cannot be its own parent")
    problem = category_tree.declare(before, event)
    if problem:
        raise RoundLogError(
            f"{problem}. A subcategory names the category it splits: event "
            'category "<sub>" --parent "<category>"')
    layer = before[category_tree.key(name)].layer
    if args.depth not in (1, layer):
        raise RoundLogError(f"category {name!r} is layer {layer}, not {args.depth}")
    return {**event, "depth": event_depth(path, name, layer, args.override, layer)}


def event_depth(path: Path, category: str, depth: int, override: bool = False,
                layer: int = 0) -> int:
    """Depth of one event; the depth the user accepted is not warned about again."""
    actual = layer or known_layer(path, category) or depth
    return check_depth(actual, override or actual <= target_depth(read_events(path)))


def target_fields(path: Path, args: argparse.Namespace) -> dict[str, object]:
    """Declared depth on a mode event; lowering it needs the user's reason."""
    if not args.target_depth:
        return {}
    before = target_depth(read_events(path))
    if args.target_depth < before and not args.reason.strip():
        raise RoundLogError(
            f"target depth {before} was already set; lowering it to "
            f"{args.target_depth} needs --reason with what the user said")
    return {"target_depth": check_depth(args.target_depth, args.override)}


def warn_if_hooks_watch_elsewhere(path: Path, kind: str) -> None:
    """A mode written to the wrong file leaves search denied."""
    watched = [log for log in waiting_logs() if log != path.absolute()]
    if kind == "mode" and watched and path.absolute() not in waiting_logs():
        print("NOTE: mode written to " + path.absolute().as_posix() + ". If web "
              "search is still denied, the hooks are watching another file; pass "
              "it with --file on every call: "
              + ", ".join(log.as_posix() for log in watched), file=sys.stderr)


def check_depth(depth: int, override: bool = False) -> int:
    """Soft cap at 4: deeper needs the user go-ahead, then it is their call.

    Depth above the soft cap is never silently run and never hard
    refused. The warning names the cost (saturation, rate limits,
    diminishing returns); when the user explicitly says go ahead,
    pass override=True, record a depth_override event, and the round
    proceeds to the requested depth in one run. Saturation stop,
    per-layer caps, and sequential opens still apply.
    """
    if depth < 1:
        raise RoundLogError(f"depth must be at least 1, got {depth}")
    if depth > SOFT_CAP_DEPTH and not override:
        raise RoundLogError(
            f"WARNING soft cap: depth {depth} exceeds {SOFT_CAP_DEPTH}. "
            f"If 3 main categories each keep splitting in 2, it takes about "
            f"{3 * (2 ** depth - 1):,} searches and as many pages; branches "
            "with nothing left to split end sooner. "
            "Saturation, rate limits, and diminishing returns apply, and "
            "deeper layers return fewer new named types with weaker "
            "sources. If the user explicitly said go ahead, re-run with "
            "--override and record a depth_override event; the choice "
            "and its cost are then the user responsibility. Without "
            "that go-ahead, depth above the soft cap does not run."
        )
    return depth


def tail_events(path: Path, lines: int = 20, follow: bool = False,
                interval: float = 0.5, timeout: float = 0.0) -> list[dict[str, object]]:
    """Return last events; with follow, poll and print new events as appended."""
    seen = read_events(path)
    shown = seen[-lines:] if lines > 0 else []
    for event in shown:
        print(json.dumps(event, ensure_ascii=False), flush=True)
    if not follow:
        return shown
    deadline = time.monotonic() + timeout if timeout > 0 else None
    count = len(seen)
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        current = read_events(path)
        for event in current[count:]:
            print(json.dumps(event, ensure_ascii=False), flush=True)
            shown.append(event)
        count = len(current)
    return shown


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser: query, page, summary."""
    parser = argparse.ArgumentParser(description="Append round events and summarize the diagnostic.")
    parser.add_argument(
        "--file",
        dest="top_file",
        default=None,
        help="Round log JSONL file (default ./round-log.jsonl).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    query = subparsers.add_parser("query", help="Record one search query as it runs.")
    _add_file_argument(query)
    query.add_argument("query", help="The exact query text searched.")
    query.add_argument("--kind", choices=QUERY_KINDS, default="text", help="Search kind (default text).")
    query.add_argument("--delegated", action="store_true", help="A delegated worker ran this search.")
    query.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    query.add_argument("--override", action="store_true",
                       help="User explicitly approved depth above the soft cap 4.")
    query.add_argument("--results", type=int, default=None,
                       help="Result count returned by the executed search; "
                            "required execution evidence for check.")
    query.add_argument("--executed-at", default="",
                       help="When the search executed (ISO 8601); defaults "
                            "to the event timestamp when --results is given.")
    query.add_argument("--category", default="", help="Category this query belongs to.")
    query.add_argument("--intake-gate", choices=("passed",), default=None,
                       help="Record query_intake --gate passed before this search.")
    query.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    page = subparsers.add_parser("page", help="Record one page opened, blocked, or snippet-only.")
    _add_file_argument(page)
    page.add_argument("url", help="The page URL.")
    page.add_argument("--status", choices=PAGE_STATUSES, default="opened", help="Outcome (default opened).")
    page.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    page.add_argument("--override", action="store_true",
                      help="User explicitly approved depth above the soft cap 4.")
    page.add_argument("--method", choices=PAGE_METHODS, default="extract_page",
                      help="How page evidence was obtained: extract_page "
                           "(default), host_fetch (host WebFetch) or browser_load (browser page load; "
                           "supported ceiling, extract_page not required).")
    page.add_argument("--category", default="",
                      help="Category this page was opened for.")
    page.add_argument("--retry-after", type=float, default=0.0,
                      help="Retry-After seconds when blocked (429 recovery).")
    page.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    event = subparsers.add_parser("event", help="Record an immediate backbone notification event.")
    _add_file_argument(event)
    event.add_argument("kind", choices=EVENT_KINDS, help="Notification kind.")
    event.add_argument("message", help="Plain-words event message; for mode: skip, light, or full.")
    _add_tree_arguments(event)
    event.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    event.add_argument("--category", default="", help="Category the event belongs to.")
    event.add_argument("--override", action="store_true",
                       help="User explicitly approved depth above the soft cap 4.")
    event.add_argument("--retry-after", type=float, default=0.0,
                       help="Retry-After seconds for blocked events.")
    event.add_argument("--script", default="",
                       help="Bundled script evidenced by a script event.")
    event.add_argument("--presentation-mode", choices=PRESENTATION_MODES,
                       default=None,
                       help="How a decision was presented to the user.")
    event.add_argument("--skill-version", default="",
                       help="Loaded skill version for an attestation event.")
    event.add_argument("--enforcement", choices=ENFORCEMENT_MODES, default="",
                       help="Attestation enforcement label: hook when a "
                            "host hook records/blocks tool calls, none "
                            "when evidence is model-typed (provisional).")
    event.add_argument("--expected-version", default="",
                       help="Expected latest version for an attestation event.")
    event.add_argument("--sections", default="",
                       help="Comma-separated core sections for sections_read.")
    event.add_argument("--fallback-reason", default="",
                       help="Why plain_fallback was used; required then.")
    event.add_argument("--audience", choices=AUDIENCES, default="",
                       help="Injected audience attribute: human or "
                            "ai_consumer, on attestation/audience event.")
    event.add_argument("--conclusions-status", choices=CONCLUSION_STATUSES,
                       default="",
                       help="Weakest conclusion label on human_summary.")
    event.add_argument("--next-step", default="",
                       help="Next step and owner on human_summary.")
    event.add_argument("--parent-log", default="",
                       help="Parent round log this branch inherits "
                            "attestation/sections/presentation from.")
    event.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    tail = subparsers.add_parser("tail", help="Print recent events; --follow prints new ones as appended.")
    _add_file_argument(tail)
    tail.add_argument("--lines", type=int, default=20, help="Recent events to print first.")
    tail.add_argument("--follow", action="store_true", help="Keep polling and print new events.")
    tail.add_argument("--interval", type=float, default=0.5, help="Poll interval seconds.")
    tail.add_argument("--timeout", type=float, default=0.0, help="Stop following after N seconds (0 = until interrupted).")

    summary = subparsers.add_parser("summary", help="Print the counted diagnostic as JSON.")
    _add_file_argument(summary)
    summary.add_argument("--parent-log", default="",
                         help="Parent log to inherit attestation, "
                              "sections, presentation, audience from.")

    check = subparsers.add_parser(
        "check", help="Exit 2 unless every compliance floor passes.")
    _add_file_argument(check)
    check.add_argument("--summary", default="",
                       help="Claimed summary JSON file to verify against events.")
    check.add_argument("--parent-log", default="",
                       help="Parent log to inherit attestation, "
                            "sections, presentation, audience from.")

    return parser


def warn_if_provisional(command: str, result: dict[str, object]) -> None:
    """Exit 0 means the floors passed, not that the round is evidenced."""
    if command == "check" and result["provisional_consequence"]:
        print("FLOORS PASS, ROUND STILL PROVISIONAL: the evidence is typed by "
              "the model or carries provisional claims", file=sys.stderr)


def guard_typed_query_append(path: Path) -> None:
    """Refuse a typed query once signed recorder evidence exists."""
    if not path.exists():
        return
    key = load_key()
    if any(e.get("type") == "query" and is_hook_signed(e, key)
           for e in read_events(path)):
        raise RoundLogError(
            "typed query refused: signed hook_recorder queries already "
            "record this round; a typed copy would duplicate searches")


def main(argv: list[str] | None = None) -> int:
    """Run the round log CLI."""
    args = build_parser().parse_args(argv)
    path = _log_path(args)
    try:
        if args.command == "query":
            guard_typed_query_append(path)
            if args.results is not None and args.results < 0:
                raise RoundLogError("results count cannot be negative")
            stamp = _timestamp(args)
            event: dict[str, object] = {
                "type": "query",
                "query": args.query,
                "words": len(args.query.split()),
                "kind": args.kind,
                "delegated": bool(args.delegated),
                "category": args.category,
                "depth": event_depth(path, args.category, args.depth, args.override),
                "at": stamp,
                "intake_gate": args.intake_gate or "",
            }
            if args.results is not None:
                event["results"] = args.results
                event["executed_at"] = (parse_timestamp(args.executed_at).isoformat()
                                        if args.executed_at else stamp)
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "page":
            event = {"type": "page", "url": args.url, "status": args.status,
                     "method": args.method,
                     "retry_after": args.retry_after, "category": args.category,
                     "depth": event_depth(path, args.category, args.depth, args.override),
                     "at": _timestamp(args)}
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "event":
            event = {"type": "event", "kind": args.kind, "message": args.message,
                     "category": args.category, "retry_after": args.retry_after,
                     "script": args.script,
                     "presentation_mode": args.presentation_mode or "",
                     "fallback_reason": args.fallback_reason,
                     "skill_version": args.skill_version,
                     "enforcement": args.enforcement,
                     "expected_version": args.expected_version,
                     "sections": [s.strip() for s in args.sections.split(",") if s.strip()],
                     "audience": args.audience,
                     "conclusions_status": args.conclusions_status,
                     "next_step": args.next_step,
                     "parent_log": args.parent_log,
                     **mode_fields(path, args.kind, args.message, args.reason),
                     **category_fields(path, args),
                     **target_fields(path, args),
                     "at": _timestamp(args)}
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            warn_if_hooks_watch_elsewhere(path, args.kind)
            return 0
        if args.command == "tail":
            tail_events(path, lines=args.lines, follow=args.follow,
                        interval=args.interval, timeout=args.timeout)
            return 0
        events = read_events(path)
        parent_ref = getattr(args, "parent_log", "") or next(
            (str(e["parent_log"]) for e in events
             if str(e.get("parent_log") or "").strip()), "")
        parent_events = None
        if parent_ref:
            parent_path = Path(parent_ref)
            if not parent_path.is_absolute() and not parent_path.exists():
                parent_path = path.parent / parent_ref
            if not parent_path.exists():
                raise RoundLogError(
                    f"parent log {parent_ref} not found; branch log "
                    "cannot inherit attestation/sections/presentation")
            parent_events = read_events(parent_path)
        result = summarize(events, parent_events)
        print(json.dumps(result, indent=2))
        if args.command == "check" and args.summary:
            claimed = json.loads(Path(args.summary).read_text(encoding="utf-8"))
            if not isinstance(claimed, dict):
                raise RoundLogError("claimed summary must be a JSON object")
            problems = verify_claimed_summary(events, claimed, parent_events)
            if problems:
                print("SUMMARY INTEGRITY FAILED: " + "; ".join(problems),
                      file=sys.stderr)
                return 2
        if args.command == "check" and not result["all_floors_pass"]:
            print("COMPLIANCE FLOORS FAILED: round is provisional until "
                  "floors pass or gaps are named", file=sys.stderr)
            return 2
        warn_if_provisional(args.command, result)
        return 0
    except RoundLogError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
