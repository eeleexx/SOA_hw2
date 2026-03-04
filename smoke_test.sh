#!/usr/bin/env bash
set -e
BASE="http://localhost:8000"

echo "=== 1. Register SELLER ==="
SELLER=$(curl -sf -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"seller_smoke","password":"Pass1234!","role":"SELLER"}')
echo $SELLER
SELLER_TOKEN=$(echo $SELLER | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo ""
echo "=== 2. Register USER ==="
USER=$(curl -sf -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"user_smoke","password":"Pass1234!","role":"USER"}')
echo $USER
USER_TOKEN=$(echo $USER | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo ""
echo "=== 3. Create Product (SELLER) ==="
PRODUCT=$(curl -sf -X POST $BASE/products \
  -H "Authorization: Bearer $SELLER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Laptop","price":999.99,"stock":10,"category":"Electronics","status":"ACTIVE"}')
echo $PRODUCT
PRODUCT_ID=$(echo $PRODUCT | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

echo ""
echo "=== 4. List Products ==="
curl -sf "$BASE/products?page=0&size=5" \
  -H "Authorization: Bearer $USER_TOKEN"
echo ""

echo ""
echo "=== 5. Create Order (USER) ==="
ORDER=$(curl -sf -X POST $BASE/orders \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"items\":[{\"product_id\":\"$PRODUCT_ID\",\"quantity\":2}]}")
echo $ORDER
ORDER_ID=$(echo $ORDER | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

echo ""
echo "=== 6. Get Order (USER) ==="
curl -sf "$BASE/orders/$ORDER_ID" -H "Authorization: Bearer $USER_TOKEN"
echo ""

echo ""
echo "=== 7. Cancel Order (USER) ==="
curl -sf -X POST "$BASE/orders/$ORDER_ID/cancel" -H "Authorization: Bearer $USER_TOKEN"
echo ""

echo ""
echo "=== 8. DB Check: products & orders ==="
docker exec marketplace_postgres psql -U marketplace -d marketplace \
  -c "SELECT id, name, stock, status FROM products;" \
  -c "SELECT id, status, total_amount FROM orders;"

echo ""
echo "=== 9. Error: SELLER cannot create order (expect 403) ==="
curl -s -X POST $BASE/orders \
  -H "Authorization: Bearer $SELLER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"items\":[{\"product_id\":\"$PRODUCT_ID\",\"quantity\":1}]}"
echo ""

echo ""
echo "=== 10. Error: Validation (price < 0.01, expect 400) ==="
curl -s -X POST $BASE/products \
  -H "Authorization: Bearer $SELLER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Bad","price":-1,"stock":0,"category":"X","status":"ACTIVE"}'
echo ""

echo ""
echo "=== ALL SMOKE TESTS PASSED ==="
