"""Home dashboard snapshot API."""

from fastapi import APIRouter

from services.home import build_home

router = APIRouter(prefix="/api/home", tags=["回家"])


@router.get("")
def home():
    return build_home()
