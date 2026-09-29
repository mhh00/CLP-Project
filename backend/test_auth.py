from getpass import getpass

from app import app


print()
print("========================================")
print("AUTHENTICATION TEST")
print("========================================")
print()


username = input(
    "Username or email: "
).strip()


password = getpass(
    "Password: "
)


with app.test_client() as client:

    # =====================================================
    # LOGIN
    # =====================================================

    print()
    print("Testing login...")


    response = client.post(
        "/api/auth/login",
        json={
            "username": username,
            "password": password
        }
    )


    print(
        f"Status: {response.status_code}"
    )


    print(
        "Response:",
        response.get_json()
    )


    if response.status_code != 200:

        print()
        print(
            "[FAILED] Login test failed."
        )

        raise SystemExit(1)


    print(
        "[OK] Login successful."
    )


    # =====================================================
    # CURRENT USER
    # =====================================================

    print()
    print("Testing authenticated session...")


    response = client.get(
        "/api/auth/me"
    )


    print(
        f"Status: {response.status_code}"
    )


    print(
        "Response:",
        response.get_json()
    )


    if response.status_code != 200:

        print()
        print(
            "[FAILED] Session test failed."
        )

        raise SystemExit(1)


    print(
        "[OK] Session is working."
    )


    # =====================================================
    # LOGOUT
    # =====================================================

    print()
    print("Testing logout...")


    response = client.post(
        "/api/auth/logout"
    )


    print(
        f"Status: {response.status_code}"
    )


    print(
        "Response:",
        response.get_json()
    )


    if response.status_code != 200:

        print()
        print(
            "[FAILED] Logout test failed."
        )

        raise SystemExit(1)


    print(
        "[OK] Logout successful."
    )


    # =====================================================
    # VERIFY SESSION IS GONE
    # =====================================================

    print()
    print(
        "Checking that session was removed..."
    )


    response = client.get(
        "/api/auth/me"
    )


    print(
        f"Status: {response.status_code}"
    )


    print(
        "Response:",
        response.get_json()
    )


    if response.status_code != 401:

        print()
        print(
            "[FAILED] Session still exists."
        )

        raise SystemExit(1)


    print(
        "[OK] Session was removed."
    )


print()
print("========================================")
print("AUTHENTICATION TEST PASSED")
print("========================================")