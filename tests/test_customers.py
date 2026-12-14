def test_create_customer_normalises_email(client):
    r = client.post("/customers", json={"name": "Ravi", "email": "  RAVI@Example.com "})
    assert r.status_code == 201
    assert r.json()["email"] == "ravi@example.com"


def test_duplicate_email_gives_409(client, customer):
    same = {"name": "Other", "email": "asha@example.com"}
    assert client.post("/customers", json=same).status_code == 409
    same["email"] = "ASHA@EXAMPLE.COM"
    assert client.post("/customers", json=same).status_code == 409


def test_invalid_customer_data(client):
    assert client.post("/customers", json={"name": "X", "email": "nope"}).status_code == 422
    assert client.post("/customers", json={"name": "X", "email": "a@x.com", "phone": "abc"}).status_code == 422
    assert client.post("/customers", json={"name": "  ", "email": "a@x.com"}).status_code == 422


def test_patch_own_email_allowed_but_not_someone_elses(client, customer):
    cid = customer["customer_id"]
    other = client.post("/customers", json={"name": "Ravi", "email": "ravi@example.com"}).json()

    assert client.patch(f"/customers/{cid}", json={"email": "asha@example.com"}).status_code == 200
    assert client.patch(f"/customers/{other['customer_id']}", json={"email": "asha@example.com"}).status_code == 409
    assert client.patch(f"/customers/{cid}", json={}).status_code == 400


def test_get_and_delete_customer(client, customer):
    cid = customer["customer_id"]
    assert client.get(f"/customers/{cid}").status_code == 200
    assert client.get("/customers/99999999").status_code == 404
    assert client.delete(f"/customers/{cid}").status_code == 204
    assert client.delete(f"/customers/{cid}").status_code == 404