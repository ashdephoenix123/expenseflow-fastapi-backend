from database import get_db
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

router = APIRouter(
    prefix='/health',
    tags=["Health"]
)

@router.get('/')
def health():
    return {"status": 'ok'}

@router.get('/db')
def db_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from exc
    
    return {"status": "ok", "database": "connected"}

