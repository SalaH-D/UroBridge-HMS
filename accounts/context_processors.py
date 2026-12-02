from .permissions import PERMISSIONS


def ub_permissions(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    return {"can": {name: user.can(name) for name in PERMISSIONS}}