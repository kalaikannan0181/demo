from fastapi import APIRouter

router = APIRouter()


@router.get("/health", summary="Service health")
def health() -> dict[str, str]:
    return {"status": "ok"}
