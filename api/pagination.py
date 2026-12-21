"""API-02: return an ordered page and the count before slicing."""

from typing import Annotated

from fastapi import Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

PageNumber = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]


class Pagination:
    def __init__(
        self, response: Response, page: PageNumber = 1, page_size: PageSize = 20
    ):
        self.response = response
        self.page = page
        self.size = page_size

    def bounds(self, total: int) -> tuple[int, int]:
        self.response.headers["X-Total-Count"] = str(total)
        offset = min(total, (self.page - 1) * self.size)
        return offset, offset + self.size

    def query(self, db: Session, statement):
        count = select(func.count()).select_from(statement.order_by(None).subquery())
        offset, _ = self.bounds(db.scalar(count))
        return statement.offset(offset).limit(self.size)


Page = Annotated[Pagination, Depends()]
