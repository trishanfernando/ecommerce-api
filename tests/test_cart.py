import pytest


def add(client, customer, product, quantity=None):
    body = {"customer_id": customer["customer_id"], "product_id": product["product_id"]}
    if quantity is not None:
        body["quantity"] = quantity
    return client.post("/cart", json=body)


def test_add_creates_then_increases(client, customer, product):
    first = add(client, customer, product, 2)
    assert first.status_code == 201
    assert first.json()["quantity"] == 2

    second = add(client, customer, product, 2)
    assert second.status_code == 200
    assert second.json()["quantity"] == 4

    rows = client.get("/cart", params={"customer_id": customer["customer_id"]}).json()
    assert len(rows) == 1  # increased, not duplicated


def test_missing_customer_or_product(client, customer, product):
    assert client.post("/cart", json={"customer_id": 99999999, "product_id": product["product_id"]}).status_code == 404
    assert client.post("/cart", json={"customer_id": customer["customer_id"], "product_id": 99999999}).status_code == 404


@pytest.mark.parametrize("qty", [0, 100, -1])
def test_quantity_limits(client, customer, product, qty):
    assert add(client, customer, product, qty).status_code == 422


def test_total_quantity_cannot_pass_99(client, customer, product):
    add(client, customer, product, 50)
    assert add(client, customer, product, 50).status_code == 422
    assert add(client, customer, product, 49).status_code == 200


def test_read_cart_in_different_ways(client, customer, product):
    cid, pid = customer["customer_id"], product["product_id"]
    add(client, customer, product, 3)
    assert len(client.get(f"/cart/{cid}").json()) == 1
    assert client.get(f"/cart/{cid}/{pid}").json()["quantity"] == 3
    assert client.get(f"/cart/{cid}/99999999").status_code == 404
    assert client.get("/cart/99999999").status_code == 404
    assert any(i["customer_id"] == cid for i in client.get("/cart", params={"product_id": pid}).json())


def test_put_sets_exact_quantity(client, customer, product):
    cid, pid = customer["customer_id"], product["product_id"]
    add(client, customer, product, 5)
    assert client.put(f"/cart/{cid}/{pid}", json={"quantity": 1}).json()["quantity"] == 1
    assert client.put(f"/cart/{cid}/{pid}", json={"quantity": 0}).status_code == 422
    assert client.put(f"/cart/{cid}/99999999", json={"quantity": 3}).status_code == 404


def test_remove_one_item_and_clear_cart(client, customer, product):
    cid, pid = customer["customer_id"], product["product_id"]
    add(client, customer, product)
    assert client.delete(f"/cart/{cid}/{pid}").status_code == 204
    assert client.delete(f"/cart/{cid}/{pid}").status_code == 404

    add(client, customer, product, 3)
    assert client.delete(f"/cart/{cid}").status_code == 204
    assert client.get(f"/cart/{cid}").json() == []
    assert client.delete(f"/cart/{cid}").status_code == 204  # clearing an empty cart is fine


def test_cart_view_shows_names_and_exact_totals(client, customer, product):
    add(client, customer, product, 4)
    view = client.get(f"/cart/{customer['customer_id']}/view").json()
    assert view["customer_name"] == "Asha"
    assert view["items"][0]["product_name"] == "Test Shoes"
    assert view["items"][0]["line_total"] == "800.00"
    assert view["cart_total"] == "800.00"
    assert view["item_count"] == 4


def test_empty_cart_view_and_missing_customer(client, customer):
    view = client.get(f"/cart/{customer['customer_id']}/view").json()
    assert view["items"] == []
    assert float(view["cart_total"]) == 0
    assert client.get("/cart/99999999/view").status_code == 404


def test_view_reflects_product_rename(client, customer, product):
    add(client, customer, product)
    client.patch(f"/products/{product['product_id']}", json={"name": "Renamed Shoes"})
    view = client.get(f"/cart/{customer['customer_id']}/view").json()
    assert view["items"][0]["product_name"] == "Renamed Shoes"


def test_deleting_product_removes_its_cart_rows(client, customer, product):
    cid, pid = customer["customer_id"], product["product_id"]
    add(client, customer, product)
    client.delete(f"/products/{pid}")
    assert client.get(f"/cart/{cid}/{pid}").status_code == 404


def test_deleting_customer_removes_their_cart_rows(client, customer, product):
    add(client, customer, product)
    client.delete(f"/customers/{customer['customer_id']}")
    rows = client.get("/cart", params={"product_id": product["product_id"]}).json()
    assert rows == []