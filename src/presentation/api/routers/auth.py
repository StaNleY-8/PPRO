from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.application.dtos import UserLoginInput
from src.application.services.auth_service import AuthService
from src.presentation.schemas.auth import UserLoginRequest, TokenResponse, UserResponse
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User

router = APIRouter(prefix="/api/v1/auth", tags=["Autentizace"])


@router.post("/login", response_model=TokenResponse, summary="Přihlášení uživatele (JSON)")
def login_json(
    credentials: UserLoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Ověří uživatele a vrátí JWT Bearer token pro autorizaci požadavků."""
    auth_service = AuthService(db)
    token_dto = auth_service.authenticate_user(
        UserLoginInput(username=credentials.username, password=credentials.password)
    )
    if not token_dto:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nesprávné uživatelské jméno nebo heslo.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(**token_dto.__dict__)


@router.post("/token", response_model=TokenResponse, summary="OAuth2 kompatibilní přihlášení (pro Swagger UI)")
def login_oauth2(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Session = Depends(get_db),
) -> TokenResponse:
    """OAuth2 formulářový endpoint pro vestavěný Swagger UI /docs."""
    credentials = UserLoginRequest(username=form_data.username, password=form_data.password)
    return login_json(credentials, db)


@router.get("/me", response_model=UserResponse, summary="Profil přihlášeného uživatele")
def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Vrátí identitu aktuálně přihlášeného uživatele."""
    return current_user
