"""Small helpers for driving and reading the MiniCase review page."""
import re

from playwright.sync_api import Page, expect

ROOT_TOKEN_NOTE = "A fresh browser context has empty localStorage, so the page starts as Reviewer."


def open_case(page: Page, case_id: str) -> None:
    """Loads the page from scratch and opens one case from the list (what a reviewer does after a reload)."""
    page.goto("/")
    page.locator(f'tr[data-case-id="{case_id}"]').click()
    expect(page.get_by_test_id("case-id")).to_have_text(case_id)


def reload_and_reopen(page: Page, case_id: str) -> None:
    page.reload()
    page.locator(f'tr[data-case-id="{case_id}"]').click()
    expect(page.get_by_test_id("case-id")).to_have_text(case_id)


def event_row(page: Page, record_id: int):
    """An event row, identified by its stored record_id (never by position)."""
    return page.locator(f'#events tbody tr[data-record-id="{record_id}"]')


def save(page: Page) -> None:
    """Clicks Save and waits for the confirmation. A 'Saved.' message alone does NOT prove persistence."""
    page.get_by_role("button", name="Save").click()
    expect(page.locator("#message")).to_have_text("Saved.")


def ui_state(page: Page) -> dict:
    """What the editor currently displays."""
    return page.evaluate("""() => ({
      receipt_date: document.getElementById('receipt_date').value,
      reporter_type: document.getElementById('reporter_type').value,
      patient_age: document.getElementById('patient_age').value,
      events: [...document.querySelectorAll('#events tbody tr')].map(tr => ({
        record_id: Number(tr.dataset.recordId),
        term: tr.querySelector('[aria-label="Reported Term"]').value,
        serious: tr.querySelector('[aria-label="Serious"]').checked,
        onset_date: tr.querySelector('[aria-label="Onset Date"]').value || null,
      })),
    })""")


def assert_ui_matches_api(page: Page, case: dict) -> None:
    """The displayed values must equal an independent API read of the same case."""
    ui = ui_state(page)
    assert ui["receipt_date"] == (case["receipt_date"] or "")
    assert ui["reporter_type"] == ("" if case["reporter_type"] is None else str(case["reporter_type"]))
    assert ui["patient_age"] == ("" if case["patient_age"] is None else str(case["patient_age"]))
    assert ui["events"] == [
        {"record_id": e["record_id"], "term": e["term"] or "", "serious": bool(e["serious"]),
         "onset_date": e["onset_date"]}
        for e in case["events"]
    ]


def created_case_id(page: Page) -> str:
    text = page.get_by_test_id("extract-result").inner_text()
    match = re.search(r"Created (MC-\d{4})", text)
    assert match, f"no 'Created MC-xxxx' message in: {text!r}"
    return match.group(1)