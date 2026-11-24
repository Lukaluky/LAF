from tests.conftest import register


def test_register_login_and_me(client):
    headers = register(client, "220107143", "secret-pass")
    me = client.get("/auth/me", headers=headers).json()
    assert me == {"student_id": "220107143", "full_name": "Test Student", "role": "student",
                  "email": "220107143@stu.sdu.edu.kz"}

    r = client.post("/auth/login", json={"student_id": "220107143", "password": "secret-pass"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "student"


def test_wrong_password_and_duplicate_and_bad_id(client):
    register(client, "220107143", "secret-pass")
    assert client.post("/auth/login", json={"student_id": "220107143",
                                            "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"student_id": "999999999",
                                            "password": "nope"}).status_code == 401
    dup = {"student_id": "220107143", "full_name": "X Y", "password": "another-pass"}
    assert client.post("/auth/register", json=dup).status_code == 409
    bad = {"student_id": "12ab", "full_name": "X Y", "password": "another-pass"}
    assert client.post("/auth/register", json=bad).status_code == 422


def test_staff_is_seeded_and_students_cannot_become_staff(client):
    r = client.post("/auth/login", json={"student_id": "staff", "password": "staff12345"})
    assert r.json()["user"]["role"] == "staff"
    r = client.post("/auth/register", json={"student_id": "220107143", "full_name": "X Y",
                                            "password": "password123", "role": "staff"})
    assert r.json()["user"]["role"] == "student"
