from fastapi import Header, HTTPException, Request


def block_reviewer_writes(
    request: Request, x_actor_role: str = Header(default="worker")
):
    """Reviewers may read sessions but not change them.

    The header is only what the app says about itself. It is not a login.
    """
    if x_actor_role.lower() == "reviewer" and request.method != "GET":
        raise HTTPException(
            status_code=403,
            detail={
                "code": "forbidden_role",
                "message": "A reviewer cannot change a session.",
                "details": {},
            },
        )
