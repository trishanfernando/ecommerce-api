import pytest


def test_create_product(client):
    r = client.post("/products", json={"name": "Mug", "price": 199.5, "category": "kitchen"})
    assert r.status_code == 201
    assert r.json()["product_id"] > 0
    assert r.json()["price"] == "199.50"


@pytest.mark.parametrize("body", [
    {"name": "   ", "price": 10},
    {"name": "X", "price": -5},
    {"name": "X", "price": "10.999"},
    {"name": "X"},
])
def test_invalid_product_is_rejected(client, body):
    assert client.post("/products", json=body).status_code == 422


def test_get_one_and_missing(client, product):
    assert client.get(f"/products/{product['product_id']}").status_code == 200
    assert client.get("/products/99999999").status_code == 404
    assert client.get("/products/abc").status_code == 422


def test_filters_and_search(client):
    client.post("/products", json={"name": "Running Shoes", "price": 2500, "category": "shoes"})
    client.post("/products", json={"name": "Canvas Sneakers", "price": 1500, "category": "shoes"})
    client.post("/products", json={"name": "Water Bottle", "price": 350, "category": "accessories"})

    def names(**params):
        return sorted(p["name"] for p in client.get("/products", params=params).json())

    assert names(category="SHOES") == ["Canvas Sneakers", "Running Shoes"]
    assert names(min_price=2000) == ["Running Shoes"]
    assert names(max_price=400) == ["Water Bottle"]
    assert names(category="shoes", min_price=1000, max_price=2000) == ["Canvas Sneakers"]
    assert names(search="RUN") == ["Running Shoes"]
    assert names(category="nothing") == []


def test_invalid_filter_values(client):
    assert client.get("/products", params={"min_price": 500, "max_price": 100}).status_code == 422
    assert client.get("/products", params={"min_price": -1}).status_code == 422
    assert client.get("/products", params={"limit": 0}).status_code == 422
    assert client.get("/products", params={"limit": 500}).status_code == 422


def test_pagination(client):
    for i in range(5):
        client.post("/products", json={"name": f"Item {i}", "price": 10})
    page1 = client.get("/products", params={"limit": 2, "skip": 0}).json()
    page2 = client.get("/products", params={"limit": 2, "skip": 2}).json()
    assert len(page1) == 2 and len(page2) == 2
    assert {p["product_id"] for p in page1}.isdisjoint({p["product_id"] for p in page2})


def test_patch_changes_only_sent_fields(client, product):
    r = client.patch(f"/products/{product['product_id']}", json={"price": 300})
    assert r.status_code == 200
    assert r.json()["price"] == "300.00"
    assert r.json()["name"] == "Test Shoes"


def test_patch_errors(client, product):
    pid = product["product_id"]
    assert client.patch(f"/products/{pid}", json={}).status_code == 400
    assert client.patch(f"/products/{pid}", json={"name": None}).status_code == 422
    assert client.patch("/products/99999999", json={"price": 5}).status_code == 404


def test_put_replaces_whole_record(client, product):
    pid = product["product_id"]
    r = client.put(f"/products/{pid}", json={"name": "Road Shoes", "price": 150})
    assert r.status_code == 200
    assert r.json()["category"] is None
    assert client.put(f"/products/{pid}", json={"price": 5}).status_code == 422


def test_delete_product(client, product):
    pid = product["product_id"]
    assert client.delete(f"/products/{pid}").status_code == 204
    assert client.get(f"/products/{pid}").status_code == 404
    assert client.delete(f"/products/{pid}").status_code == 404
    