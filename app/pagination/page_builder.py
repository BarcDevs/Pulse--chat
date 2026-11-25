from collections.abc import Callable, Sequence

from app.errors import error_factory
from app.pagination.cursor import Cursor, decode_cursor, encode_cursor
from app.schemas.chat.page_schema import Page


def parse_cursor(value: str | None) -> Cursor | None:
    if value is None:
        return None
    try:
        return decode_cursor(value)
    except ValueError as error:
        raise error_factory.validation('Invalid cursor') from error


def build_page[RowT, ItemT](
    rows: Sequence[RowT],
    limit: int,
    to_item: Callable[[RowT], ItemT],
    to_cursor: Callable[[RowT], Cursor],
) -> Page[ItemT]:
    visible = rows[:limit]
    has_more = len(rows) > limit
    next_cursor = encode_cursor(to_cursor(visible[-1])) if has_more else None
    return Page[ItemT](items=[to_item(row) for row in visible], next_cursor=next_cursor)
