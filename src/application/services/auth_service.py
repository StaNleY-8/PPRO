from typing import Optional
from sqlalchemy.orm import Session
from src.domain.repositories.user_repository import UserRepository
from src.domain.models.user import User
from src.application.security import verify_password, get_password_hash, create_access_token
from src.application.dtos import AuthTokenDTO, UserLoginInput
from src.infrastructure.config import get_settings

settings = get_settings()


class AuthService:
    def __init__(self, db: Session):
        self.user_repo = UserRepository(db)

    def authenticate_user(self, login_data: UserLoginInput) -> Optional[AuthTokenDTO]:
        user = self.user_repo.get_by_username(login_data.username)
        if not user or not user.is_active:
            return None
        if not verify_password(login_data.password, user.hashed_password):
            return None

        token = create_access_token(
            data={"sub": user.username, "user_id": user.id, "role": user.role}
        )
        return AuthTokenDTO(
            access_token=token,
            token_type="bearer",
            expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
            role=user.role,
        )

    def get_current_user_by_username(self, username: str) -> Optional[User]:
        return self.user_repo.get_by_username(username)

    def ensure_default_admin(self) -> User:
        """Inicializuje výchozího syntetického administrátora pro demo účely."""
        existing = self.user_repo.get_by_username("admin")
        if existing:
            return existing
        admin_user = User(
            username="admin",
            email="admin@horyavoda.cz",
            hashed_password=get_password_hash("qwertz78*"),
            full_name="Martin Řehák (Správce)",
            role="admin",
            is_active=True,
        )
        return self.user_repo.create(admin_user)
