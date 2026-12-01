from fastapi import APIRouter, Depends, Request

from app.dependencies import get_identity_service
from app.modules.identity.api.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.modules.identity.application.service import IdentityService
from app.shared.auth import CurrentUser, get_current_user
from app.shared.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


def _token(user, token) -> TokenOut:
    return TokenOut(access_token=token, user=UserOut.build(user, get_settings().email_domain))


@router.post("/register", status_code=201, response_model=TokenOut)
def register(body: RegisterIn, identity: IdentityService = Depends(get_identity_service)):
    return _token(*identity.register(body.student_id, body.full_name, body.password))


@router.post("/login", response_model=TokenOut,
             responses={401: {"description": "Wrong credentials"}, 429: {"description": "Too many failed attempts"}})
def login(body: LoginIn, request: Request, identity: IdentityService = Depends(get_identity_service)):
    client = request.client.host if request.client else "-"
    return _token(*identity.login(body.student_id, body.password, client))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user),
       identity: IdentityService = Depends(get_identity_service)):
    return UserOut.build(identity.profile(user.id), get_settings().email_domain)
