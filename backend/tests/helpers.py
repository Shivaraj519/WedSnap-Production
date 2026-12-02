def auth_headers(client, create_admin):
    """Create an admin, log in, and return the Authorization header."""
    create_admin()
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@wedsnap.app", "password": "correct-horse-battery"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}