"""Admin changes to accounts: role and blocking. An admin cannot change or block their own account, so at least one
admin always remains."""
from app.api.admin_schemas import UserPatch, UserRow
from app.api.admin_store import AdminStore
from app.api.errors import ApiError


def update(store: AdminStore, actor_id: str, user_id: str, patch: UserPatch) -> UserRow:
    user = store.user(user_id)
    if user is None:
        raise ApiError(404, "not_found", "Пользователь не найден")
    if user_id == actor_id:
        raise ApiError(403, "forbidden", "Свою роль и доступ изменить нельзя")
    if patch.role is not None and patch.role != user.role:
        store.set_role(user_id, patch.role)
        store.add_audit(actor_id, "role_changed", user.email, f"{user.role} → {patch.role}")
    if patch.blocked is not None and patch.blocked != user.blocked:
        store.set_blocked(user_id, patch.blocked)
        store.add_audit(actor_id, "blocked" if patch.blocked else "unblocked", user.email)
    return store.user(user_id)
