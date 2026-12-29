"""Board and ticket-source API filters (shorter include vs exclude list)."""

from __future__ import annotations

from shared.report_utils import is_board_excluded


def numeric_ids(ids: list[str]) -> list[str]:
    return [i for i in ids if i.isdigit()]


def board_api_filter(boards: list[dict], excluded_tokens: set[str]) -> dict:
    if not excluded_tokens:
        return {}
    excluded_ids: list[str] = []
    included_ids: list[str] = []
    for b in boards:
        bid = str(b.get("id", ""))
        name = b.get("name")
        if is_board_excluded(b.get("id"), name, excluded_tokens):
            excluded_ids.append(bid)
        else:
            included_ids.append(bid)
    if not excluded_ids:
        return {}
    if len(included_ids) <= len(excluded_ids):
        return {"include_board_ids": numeric_ids(included_ids)}
    return {"exclude_board_ids": numeric_ids(excluded_ids)}


def source_api_filter(sources: list[dict], excluded_source_ids: set[str]) -> dict:
    if not excluded_source_ids:
        return {}
    all_ids = [str(s["id"]) for s in sources if str(s.get("id", "")).isdigit()]
    ex = [i for i in all_ids if i in excluded_source_ids]
    inc = [i for i in all_ids if i not in excluded_source_ids]
    if not ex:
        return {}
    if inc and len(inc) * 4 <= len(ex):
        return {"include_source_ids": inc}
    return {"exclude_source_ids": ex}