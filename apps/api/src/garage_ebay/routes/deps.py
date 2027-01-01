from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from garage_ebay.db import get_session

SessionDep = Annotated[Session, Depends(get_session, scope="function")]
