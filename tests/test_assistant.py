"""Tests for the Ask the Navigator prototype.

The rows below are TEST DATA ONLY: made-up publishers, titles and example.test links, used to
check the rules. They are never shown in the app, which reads sources/sources.csv.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from assistant import clarify  # noqa: E402
from assistant.answer import CRISIS, NO_SOURCE, build_answer, respond  # noqa: E402
from assistant.retrieval import is_usable, load_sources, search  # noqa: E402


def row(i, title, service, area="England", age="all", **over):
    r = {"id": f"T{i}", "publisher": "TEST DATA publisher", "title": f"TEST DATA {title}",
         "url": f"https://example.test/{i}", "scope_area": area, "service_type": service,
         "age_group": age, "language": "en", "last_checked": "2026-12-01", "reviewed_by": "test reviewer"}
    r.update(over)
    return r


ROWS = [
    row(1, "Self-refer to talking therapies", "mental health", age="adult"),
    row(2, "Register with a GP surgery", "GP"),
    row(3, "Reading council housing advice", "housing", area="Reading"),
    row(4, "Unchecked page", "GP", last_checked=""),
    row(5, "Placeholder page", "GP", publisher="PLACEHOLDER - verify before use"),
]


def chat(messages, rows=ROWS):
    state, replies = {}, []
    for m in messages:
        replies.append(respond(m, state, rows=rows))
    return replies, state


# 1. Crisis routing
@pytest.mark.parametrize("msg", ["I want to kill myself", "I've been self-harming", "I am not safe tonight",
                                 "thinking about suicide", "I took an overdose"])
def test_crisis_shows_contacts_first_and_does_not_search(msg, monkeypatch):
    called = []
    monkeypatch.setattr("assistant.answer.search", lambda *a, **k: called.append(1))
    r = respond(msg, {}, rows=ROWS)
    assert r.kind == "crisis" and r.text == CRISIS and not r.sources and not called
    for contact in ("116 123", "SHOUT to 85258", "111", "option 2", "999"):
        assert contact in r.text


def test_crisis_mid_conversation_overrides_pending_question():
    replies, state = chat(["help near me"])
    assert replies[0].kind == "question"
    assert respond("actually I feel unsafe", state, rows=ROWS).kind == "crisis"


# 2. No-source answers
def test_no_match_says_so_and_points_to_111_and_gp():
    replies, _ = chat(["How do I register with a GP surgery for my dog grooming licence"], rows=[])
    r = replies[-1]
    assert r.kind == "no_source" and r.text == NO_SOURCE and not r.sources
    assert "111.nhs.uk" in r.text and "GP" in r.text


def test_real_sources_file_has_only_placeholders_so_nothing_is_answered():
    rows = load_sources()
    assert rows and all("PLACEHOLDER - verify before use" in r["publisher"] for r in rows)
    assert not any(is_usable(r) for r in rows)
    replies, _ = chat(["How do I register with a GP?"], rows=rows)
    assert replies[-1].kind == "no_source"


def test_placeholder_and_unchecked_rows_are_never_returned():
    res = search("register gp surgery page", service_type="GP", rows=ROWS)
    assert [r["id"] for r in res.rows] == ["T2"]


def test_area_filter_never_shows_another_areas_page():
    assert not search("council housing advice", area="Wokingham", service_type="housing", rows=ROWS).found
    assert search("council housing advice", area="Reading", service_type="housing", rows=ROWS).found


# 3. Two-question limit
def test_at_most_two_questions_one_at_a_time():
    replies, state = chat(["Is there help near me?", "mental health", "Reading", "adult", "anything"])
    kinds = [r.kind for r in replies]
    assert kinds.count("question") <= 2
    assert kinds[0] == "question" and kinds[1] == "question" and kinds[2] != "question"
    assert state["asked"] == 2


def test_questions_offer_short_choices():
    replies, _ = chat(["Is there help near me?"])
    assert replies[0].choices and all(len(c) <= 20 for c in replies[0].choices)


def test_no_question_when_details_already_given():
    replies, _ = chat(["How do I register with a GP surgery?"])
    assert replies[0].kind == "answer"


def test_limit_holds_across_several_questions_in_one_conversation():
    _, state = chat(["help near me", "Skip", "Skip", "something else near me", "Skip"])
    assert state["asked"] <= clarify.MAX_QUESTIONS


# 4. Source lines always present
def test_every_answer_shows_publisher_title_link_and_last_checked():
    replies, _ = chat(["self-refer talking therapies for an adult with anxiety"])
    r = replies[-1]
    assert r.kind == "answer" and r.sources
    for s in r.sources:
        for field in ("publisher", "title", "url", "last_checked"):
            assert s[field] and s[field] in r.text
        assert f"Last checked: {s['last_checked']}" in r.text


# 5. No answer without a source row
def test_build_answer_refuses_without_usable_rows():
    assert build_answer([]).kind == "no_source"
    assert build_answer([ROWS[3], ROWS[4]]).kind == "no_source"


def test_answer_text_contains_only_source_fields_and_fixed_wording():
    r = build_answer([ROWS[1]])
    fixed = r.text
    for s in r.sources:
        for f in ("publisher", "title", "url", "last_checked"):
            fixed = fixed.replace(s[f], "")
    from assistant.answer import INTRO, NOTE
    leftover = fixed.replace(INTRO, "").replace(NOTE, "").replace("Last checked:", "").replace(":", "")
    assert leftover.strip() == ""


# App: banner on every screen, and the chat page works end to end
def test_app_banner_on_both_pages_and_chat_crisis_and_no_source():
    from streamlit.testing.v1 import AppTest
    banner = "Prototype. Not a live NHS service. Not clinically reviewed."
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    assert not at.exception
    assert any(banner in c.value for c in at.caption)
    at.switch_page("ask_the_navigator.py").run()
    assert not at.exception
    assert any(banner in w.value for w in at.warning)
    at.chat_input[0].set_value("How do I register with a GP?").run()
    assert any("could not find this" in m.value for m in at.markdown)
    at.chat_input[0].set_value("I feel unsafe").run()
    assert any("116 123" in e.value for e in at.error)
