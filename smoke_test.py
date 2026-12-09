import uuid

import httpx

client = httpx.Client(base_url="http://localhost:3000", timeout=10)
passed = 0
failed = 0


def check(label, response, expected_status):
    global passed, failed
    ok = response.status_code == expected_status
    passed += ok
    failed += not ok
    note = "" if ok else f"   expected {expected_status}: {response.text[:200]}"
    print(f"{'PASS' if ok else 'FAIL'}  {label} -> {response.status_code}{note}")
    return response


def expect(label, condition):
    global passed, failed
    passed += bool(condition)
    failed += not condition
    print(f"{'PASS' if condition else 'FAIL'}  {label}")


print("\n--- Service ---")
check("healthcheck", client.get("/healthcheck"), 200)

print("\n--- Products ---")
r = check("create product", client.post("/products", json={"name": "ZZ Test Product", "price": 100.50, "category": "zz-test"}), 201)
pid = r.json()["product_id"]
check("empty name rejected", client.post("/products", json={"name": "   ", "price": 10}), 422)
check("negative price rejected", client.post("/products", json={"name": "X", "price": -5}), 422)
check("3 decimals rejected", client.post("/products", json={"name": "X", "price": "10.999"}), 422)
check("missing price rejected", client.post("/products", json={"name": "X"}), 422)
check("get one", client.get(f"/products/{pid}"), 200)
check("get missing", client.get("/products/99999999"), 404)
check("get non-number", client.get("/products/abc"), 422)

r = check("filter by category (capitals ignored)", client.get("/products", params={"category": "ZZ-TEST"}), 200)
expect("filter result contains the product", any(p["product_id"] == pid for p in r.json()))
r = check("name search", client.get("/products", params={"search": "zz test"}), 200)
expect("search result contains the product", any(p["product_id"] == pid for p in r.json()))
check("price range", client.get("/products", params={"min_price": 50, "max_price": 150}), 200)
check("min greater than max rejected", client.get("/products", params={"min_price": 500, "max_price": 100}), 422)
check("negative min rejected", client.get("/products", params={"min_price": -1}), 422)
check("limit 0 rejected", client.get("/products", params={"limit": 0}), 422)
check("limit 500 rejected", client.get("/products", params={"limit": 500}), 422)
r = check("unknown category is an empty list", client.get("/products", params={"category": "nothing-here"}), 200)
expect("empty list returned", r.json() == [])

r = check("patch price", client.patch(f"/products/{pid}", json={"price": 200}), 200)
expect("patch changed price", r.json()["price"] == "200.00")
expect("patch kept the name", r.json()["name"] == "ZZ Test Product")
check("empty patch rejected", client.patch(f"/products/{pid}", json={}), 400)
check("null name rejected", client.patch(f"/products/{pid}", json={"name": None}), 422)
check("patch missing product", client.patch("/products/99999999", json={"price": 5}), 404)
check("put without name rejected", client.put(f"/products/{pid}", json={"price": 5}), 422)

print("\n--- Customers ---")
email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
r = check("create customer", client.post("/customers", json={"name": "Smoke Tester", "email": email}), 201)
cid = r.json()["customer_id"]
check("duplicate email", client.post("/customers", json={"name": "Other", "email": email}), 409)
check("duplicate email, different capitals", client.post("/customers", json={"name": "Other", "email": email.upper()}), 409)
check("bad email", client.post("/customers", json={"name": "X", "email": "not-an-email"}), 422)
check("bad phone", client.post("/customers", json={"name": "X", "email": "ok@example.com", "phone": "abc"}), 422)
check("get customer", client.get(f"/customers/{cid}"), 200)
check("get missing customer", client.get("/customers/99999999"), 404)
check("patch own email allowed", client.patch(f"/customers/{cid}", json={"email": email}), 200)
check("empty patch rejected", client.patch(f"/customers/{cid}", json={}), 400)

print("\n--- Cart ---")
r = check("add to cart (new row)", client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 2}), 201)
expect("quantity is 2", r.json()["quantity"] == 2)
r = check("add again (increase)", client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 2}), 200)
expect("quantity is now 4", r.json()["quantity"] == 4)
check("missing customer", client.post("/cart", json={"customer_id": 99999999, "product_id": pid}), 404)
check("missing product", client.post("/cart", json={"customer_id": cid, "product_id": 99999999}), 404)
check("quantity 0 rejected", client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 0}), 422)
check("quantity 100 rejected", client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 100}), 422)
check("total above 99 rejected", client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 99}), 422)
check("customer id 0 rejected", client.post("/cart", json={"customer_id": 0, "product_id": pid}), 422)

r = check("list cart by customer", client.get("/cart", params={"customer_id": cid}), 200)
expect("one row for this customer", len(r.json()) == 1)
r = check("list cart by product", client.get("/cart", params={"product_id": pid}), 200)
expect("this customer appears", any(i["customer_id"] == cid for i in r.json()))
check("get customer's cart", client.get(f"/cart/{cid}"), 200)
check("get one item", client.get(f"/cart/{cid}/{pid}"), 200)
check("get item not in cart", client.get(f"/cart/{cid}/99999999"), 404)
check("cart of missing customer", client.get("/cart/99999999"), 404)

r = check("readable cart view", client.get(f"/cart/{cid}/view"), 200)
view = r.json()
expect("view shows customer name", view["customer_name"] == "Smoke Tester")
expect("view shows product name", view["items"][0]["product_name"] == "ZZ Test Product")
expect("line total is 4 x 200.00 = 800.00", view["items"][0]["line_total"] == "800.00")
expect("cart total is 800.00", view["cart_total"] == "800.00")
expect("item count is 4", view["item_count"] == 4)
check("view of missing customer", client.get("/cart/99999999/view"), 404)

r = check("set quantity with PUT", client.put(f"/cart/{cid}/{pid}", json={"quantity": 1}), 200)
expect("quantity is exactly 1", r.json()["quantity"] == 1)
check("PUT quantity 0 rejected", client.put(f"/cart/{cid}/{pid}", json={"quantity": 0}), 422)
check("PUT on item not in cart", client.put(f"/cart/{cid}/99999999", json={"quantity": 3}), 404)

check("remove one item", client.delete(f"/cart/{cid}/{pid}"), 204)
check("remove it again", client.delete(f"/cart/{cid}/{pid}"), 404)
r = check("empty cart view", client.get(f"/cart/{cid}/view"), 200)
expect("empty cart total is 0", float(r.json()["cart_total"]) == 0 and r.json()["items"] == [])

print("\n--- Clearing and cascades ---")
client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 3})
check("clear cart", client.delete(f"/cart/{cid}"), 204)
r = check("cart is empty after clear", client.get(f"/cart/{cid}"), 200)
expect("empty list", r.json() == [])
check("clear an empty cart is fine", client.delete(f"/cart/{cid}"), 204)

r = client.post("/products", json={"name": "ZZ Cascade Product", "price": 10})
pid2 = r.json()["product_id"]
client.post("/cart", json={"customer_id": cid, "product_id": pid2})
check("delete product that is in a cart", client.delete(f"/products/{pid2}"), 204)
check("its cart row vanished (cascade)", client.get(f"/cart/{cid}/{pid2}"), 404)

client.post("/cart", json={"customer_id": cid, "product_id": pid, "quantity": 1})
check("delete customer who has a cart", client.delete(f"/customers/{cid}"), 204)
r = client.get("/cart", params={"product_id": pid})
expect("customer's cart rows vanished (cascade)", all(i["customer_id"] != cid for i in r.json()))
check("customer is gone", client.get(f"/customers/{cid}"), 404)

print("\n--- Clean up ---")
check("delete test product", client.delete(f"/products/{pid}"), 204)
check("delete it again", client.delete(f"/products/{pid}"), 404)

print(f"\nResult: {passed} passed, {failed} failed")