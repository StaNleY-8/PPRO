from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.application.services.report_service import ReportService

router = APIRouter(prefix="/api/v1/reports", tags=["Manažerské přehledy"])


@router.get("/summary", summary="Souhrn všech přehledů půjčovny")
def get_reports_summary(db: Session = Depends(get_db)) -> Dict[str, Any]:
    service = ReportService(db)
    return service.get_summary()


@router.get("/currently-out", summary="Co je právě venku")
def get_currently_out(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    service = ReportService(db)
    return service.get_currently_out()


@router.get("/overdue", summary="Co mělo být vráceno a není (opožděné)")
def get_overdue(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    service = ReportService(db)
    return service.get_overdue()


@router.get("/utilization", summary="Jak často se který kus půjčuje (podklad pro nákup)")
def get_utilization(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    service = ReportService(db)
    return service.get_equipment_utilization()
