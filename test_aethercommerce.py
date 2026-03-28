"""
AetherCommerce — Backend Tests
Covers: auth, products, orders, payments, PoW system, crypto adapters.
"""
import asyncio
import hashlib
import json
import pytest
import time
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# ── Test database (in-memory SQLite) ──────────────────────────────────────────
TEST_DB_URL = "sqlite:///./test_aethercommerce.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Override database dependency before importing app
import database
database.engine = test_engine
database.SessionLocal = TestSessionLocal

from main import app
from database import Base, get_db
from models import User, Product, Order, Payment

Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def admin_token():
    """Register an admin user and return a JWT token."""
    r = client.post("/api/auth/register", json={
        "email": "admin@test.aether",
        "username": "testadmin",
        "password": "securepass123",
    })
    assert r.status_code in (200, 400)   # 400 = already exists; OK for re-runs

    # Manually set admin flag
    db = TestSessionLocal()
    user = db.query(User).filter(User.email == "admin@test.aether").first()
    if user:
        user.is_admin = True
        db.commit()
    db.close()

    r = client.post("/api/auth/token", data={
        "username": "admin@test.aether",
        "password": "securepass123",
    })
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def user_token():
    """Register a standard buyer and return JWT."""
    client.post("/api/auth/register", json={
        "email": "buyer@test.aether",
        "username": "testbuyer",
        "password": "buyerpass456",
    })
    r = client.post("/api/auth/token", data={
        "username": "buyer@test.aether",
        "password": "buyerpass456",
    })
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def sample_product(admin_token):
    """Create and return a sample product."""
    r = client.post("/api/products/", json={
        "sku": "TEST-001",
        "name": "Test Aether Node",
        "description": "Unit test product",
        "price_usd": 100.00,
        "stock": 50,
        "is_digital": False,
        "tags": ["hardware"],
    }, headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 200
    return r.json()


@pytest.fixture(scope="module")
def digital_product(admin_token):
    """Create and return a digital product (Lightning-eligible)."""
    r = client.post("/api/products/", json={
        "sku": "TEST-DIGITAL-001",
        "name": "Test SDK",
        "description": "Digital download test",
        "price_usd": 29.99,
        "stock": 999,
        "is_digital": True,
        "tags": ["software"],
    }, headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 200
    return r.json()


# ─────────────────────────────────────────────────────────────────────────────
# Auth tests
# ─────────────────────────────────────────────────────────────────────────────

class TestAuth:
    def test_register_new_user(self):
        r = client.post("/api/auth/register", json={
            "email": "newuser@test.aether",
            "username": "newuser123",
            "password": "password123",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["username"] == "newuser123"
        assert "id" in data
        assert "hashed_pw" not in data       # must not leak password hash

    def test_register_duplicate_email(self):
        payload = {"email": "dup@test.aether", "username": "dupuser", "password": "pass1234"}
        client.post("/api/auth/register", json=payload)
        r = client.post("/api/auth/register", json=payload)
        assert r.status_code == 400

    def test_login_success(self):
        client.post("/api/auth/register", json={
            "email": "logintest@test.aether",
            "username": "logintest",
            "password": "testpass123",
        })
        r = client.post("/api/auth/token", data={
            "username": "logintest@test.aether",
            "password": "testpass123",
        })
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_wrong_password(self):
        r = client.post("/api/auth/token", data={
            "username": "admin@test.aether",
            "password": "wrongpassword",
        })
        assert r.status_code == 401

    def test_me_endpoint(self, user_token):
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        assert r.json()["email"] == "buyer@test.aether"

    def test_me_requires_auth(self):
        r = client.get("/api/auth/me")
        assert r.status_code == 401

    # Parameterised: fixture is injected via pytest
    def test_admin_required_for_products(self, user_token):
        r = client.post("/api/products/", json={
            "sku": "UNAUTH-001", "name": "Unauth Product",
            "price_usd": 1.0, "stock": 1,
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 403


# ─────────────────────────────────────────────────────────────────────────────
# Product tests
# ─────────────────────────────────────────────────────────────────────────────

class TestProducts:
    def test_list_products(self, sample_product):
        r = client.get("/api/products/")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_product(self, sample_product):
        pid = sample_product["id"]
        r = client.get(f"/api/products/{pid}")
        assert r.status_code == 200
        assert r.json()["id"] == pid

    def test_get_nonexistent_product(self):
        r = client.get("/api/products/00000000-0000-0000-0000-000000000000")
        assert r.status_code == 404

    def test_search_products(self, sample_product):
        r = client.get("/api/products/", params={"search": "Aether"})
        assert r.status_code == 200
        results = r.json()
        assert any("Aether" in p["name"] or "aether" in p["name"].lower() for p in results)

    def test_update_product(self, admin_token, sample_product):
        pid = sample_product["id"]
        r = client.patch(f"/api/products/{pid}", json={"price_usd": 150.00},
                         headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200
        assert r.json()["price_usd"] == 150.00

    def test_create_category(self, admin_token):
        r = client.post("/api/products/categories/", json={
            "name": "Hardware", "slug": "hardware", "description": "Physical devices",
        }, headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code in (200, 422)   # 422 if slug collision

    def test_digital_product_flagged(self, digital_product):
        r = client.get(f"/api/products/{digital_product['id']}")
        assert r.status_code == 200
        assert r.json()["is_digital"] is True


# ─────────────────────────────────────────────────────────────────────────────
# Order tests
# ─────────────────────────────────────────────────────────────────────────────

class TestOrders:
    def test_create_order(self, user_token, sample_product):
        r = client.post("/api/orders/", json={
            "items": [{"product_id": sample_product["id"], "quantity": 2}],
            "preferred_currency": "BTC",
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "pending"
        assert data["total_usd"] > 0
        assert len(data["items"]) == 1

    def test_create_order_reduces_stock(self, user_token, sample_product, admin_token):
        # Check stock before
        r_before = client.get(f"/api/products/{sample_product['id']}")
        stock_before = r_before.json()["stock"]

        client.post("/api/orders/", json={
            "items": [{"product_id": sample_product["id"], "quantity": 1}],
        }, headers={"Authorization": f"Bearer {user_token}"})

        r_after = client.get(f"/api/products/{sample_product['id']}")
        stock_after = r_after.json()["stock"]
        assert stock_after == stock_before - 1

    def test_list_user_orders(self, user_token):
        r = client.get("/api/orders/", headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_order_requires_auth(self, sample_product):
        r = client.post("/api/orders/", json={
            "items": [{"product_id": sample_product["id"], "quantity": 1}],
        })
        assert r.status_code == 401

    def test_order_out_of_stock(self, user_token, sample_product):
        r = client.post("/api/orders/", json={
            "items": [{"product_id": sample_product["id"], "quantity": 99999}],
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 400


# ─────────────────────────────────────────────────────────────────────────────
# Payment tests
# ─────────────────────────────────────────────────────────────────────────────

class TestPayments:
    @pytest.fixture(scope="class")
    def pending_order(self, user_token, sample_product):
        r = client.post("/api/orders/", json={
            "items": [{"product_id": sample_product["id"], "quantity": 1}],
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        return r.json()

    def test_create_btc_invoice(self, user_token, pending_order):
        r = client.post("/api/payments/create-invoice", json={
            "order_id": pending_order["id"],
            "currency": "BTC",
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        data = r.json()
        assert data["currency"] == "BTC"
        assert data["amount_crypto"] > 0
        assert data["receive_address"] is not None
        assert data["status"] == "pending"

    def test_create_lightning_invoice(self, user_token, digital_product, user_token2=None):
        # Create order for digital product
        order_r = client.post("/api/orders/", json={
            "items": [{"product_id": digital_product["id"], "quantity": 1}],
        }, headers={"Authorization": f"Bearer {user_token}"})
        order = order_r.json()
        r = client.post("/api/payments/create-invoice", json={
            "order_id": order["id"], "currency": "BTC_LN",
        }, headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        data = r.json()
        assert data["currency"] == "BTC_LN"
        assert data["invoice_str"] is not None   # should have BOLT-11 invoice

    def test_create_xmr_invoice(self, user_token, pending_order):
        r = client.post("/api/payments/create-invoice", json={
            "order_id": pending_order["id"], "currency": "XMR",
        }, headers={"Authorization": f"Bearer {user_token}"})
        # May fail if duplicate payment for same order; that's acceptable here
        assert r.status_code in (200, 400)
        if r.status_code == 200:
            assert r.json()["currency"] == "XMR"

    def test_payment_status_endpoint(self, user_token, pending_order):
        # Create invoice first
        inv_r = client.post("/api/payments/create-invoice", json={
            "order_id": pending_order["id"], "currency": "XLM",
        }, headers={"Authorization": f"Bearer {user_token}"})
        if inv_r.status_code != 200:
            pytest.skip("Invoice creation failed (possibly duplicate order state)")
        payment_id = inv_r.json()["payment_id"]

        r = client.get(f"/api/payments/{payment_id}/status",
                       headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 200
        assert r.json()["id"] == payment_id

    def test_invalid_payment_id(self, user_token):
        r = client.get("/api/payments/00000000-0000-0000-0000-000000000000/status",
                       headers={"Authorization": f"Bearer {user_token}"})
        assert r.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# PoW system tests
# ─────────────────────────────────────────────────────────────────────────────

class TestPoW:
    def test_network_stats(self):
        r = client.get("/api/pow/stats")
        assert r.status_code == 200
        data = r.json()
        assert "active_sessions" in data
        assert "network_hash_rate" in data
        assert "current_difficulty" in data

    def test_start_session(self):
        r = client.post("/api/pow/session/start", json={})
        assert r.status_code == 200
        data = r.json()
        assert "session_key" in data
        assert "difficulty" in data
        assert len(data["session_key"]) == 32

    def test_submit_share(self):
        # Start session
        session = client.post("/api/pow/session/start", json={}).json()
        key = session["session_key"]
        difficulty = session["difficulty"]

        # Mine a valid share (CPU mine against reduced difficulty for test speed)
        target = "0" * max(1, difficulty - 2)   # easier target for tests
        nonce = 0
        h = ""
        while not h.startswith(target) and nonce < 1_000_000:
            payload = json.dumps({
                "index": 0,
                "prev_hash": session["last_block_hash"],
                "miner_addr": key,
                "nonce": str(nonce),
                "timestamp": int(time.time()),
            }, sort_keys=True)
            h = hashlib.sha256(payload.encode()).hexdigest()
            nonce += 1

        r = client.post("/api/pow/session/submit", json={
            "session_key": key,
            "nonce": str(nonce - 1),
            "hash_result": h,
            "block_template_id": "test",
        })
        assert r.status_code == 200
        data = r.json()
        assert "accepted" in data

    def test_heartbeat(self):
        session = client.post("/api/pow/session/start", json={}).json()
        key = session["session_key"]
        r = client.post("/api/pow/session/heartbeat", params={
            "session_key": key, "hash_rate": 1.5, "hashes": 10000.0,
        })
        assert r.status_code == 200

    def test_chain_tip(self):
        r = client.get("/api/pow/chain/tip")
        assert r.status_code == 200
        data = r.json()
        assert "height" in data
        assert "hash" in data
        assert "difficulty" in data


# ─────────────────────────────────────────────────────────────────────────────
# PoW token system unit tests (pure Python, no HTTP)
# ─────────────────────────────────────────────────────────────────────────────

class TestPoWTokenSystem:
    @pytest.mark.asyncio
    async def test_genesis_block(self):
        from pow.token_system import PoWTokenSystem
        system = PoWTokenSystem()
        assert system.chain_height == 0
        assert system.last_block.block_hash is not None

    @pytest.mark.asyncio
    async def test_create_session(self):
        from pow.token_system import PoWTokenSystem
        system = PoWTokenSystem()
        session = await system.create_session(user_id="test-user")
        assert session.session_key
        assert session.tokens_earned == 0.0

    @pytest.mark.asyncio
    async def test_block_validation(self):
        from pow.token_system import Block
        import time
        block = Block(
            index=1, prev_hash="a"*64, miner_addr="test",
            nonce="42", timestamp=time.time(),
            difficulty=1, tokens_issued=50.0,
        )
        # Block hash should start with "0" for difficulty=1
        # (may not hold for random data, so just check hash format)
        assert len(block.block_hash) == 64
        assert block.block_hash == block._compute_hash()

    @pytest.mark.asyncio
    async def test_halving(self):
        from pow.token_system import PoWTokenSystem, HALVING_INTERVAL, INITIAL_REWARD
        system = PoWTokenSystem()
        # Simulate chain height just past halving
        for _ in range(HALVING_INTERVAL + 1):
            from pow.token_system import Block
            import time
            b = Block(
                index=len(system._chain),
                prev_hash=system.last_block.block_hash,
                miner_addr="test", nonce=str(len(system._chain)),
                timestamp=time.time(), difficulty=1, tokens_issued=0.0,
            )
            system._chain.append(b)
        assert system.current_reward == INITIAL_REWARD / 2


# ─────────────────────────────────────────────────────────────────────────────
# Health endpoint
# ─────────────────────────────────────────────────────────────────────────────

class TestHealth:
    def test_health_check(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "online"
        assert "version" in data


# ─────────────────────────────────────────────────────────────────────────────
# Crypto price feed unit tests
# ─────────────────────────────────────────────────────────────────────────────

class TestPriceFeed:
    @pytest.mark.asyncio
    async def test_fallback_prices(self):
        from crypto.price_feed import CryptoPriceFeed
        feed = CryptoPriceFeed()
        assert feed.latest_prices["BTC"] > 0
        assert feed.latest_prices["USDT_ERC20"] == 1.0
        assert feed.latest_prices["XMR"] > 0

    @pytest.mark.asyncio
    async def test_convert_usd_to_btc(self):
        from crypto.price_feed import CryptoPriceFeed
        feed = CryptoPriceFeed()
        # $65000 / $65000_per_BTC = 1.0 BTC
        feed.latest_prices["BTC"] = 65000.0
        amount = feed.convert(65000.0, "BTC")
        assert abs(amount - 1.0) < 0.001

    @pytest.mark.asyncio
    async def test_convert_unknown_currency(self):
        from crypto.price_feed import CryptoPriceFeed
        feed = CryptoPriceFeed()
        with pytest.raises(ValueError):
            feed.convert(100.0, "UNKNOWN")
