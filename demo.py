#!/usr/bin/env python3
"""
AetherCommerce — Example Scripts
Demonstrates: product creation, payment processing, order tracking, PoW mining.

Usage:
    python examples/demo.py [command]

Commands:
    seed      — seed database with sample products
    order     — create a test order + invoice
    track     — poll order payment status
    mine      — run a local CPU mining demo
    prices    — show live crypto prices
"""

import asyncio
import hashlib
import json
import sys
import time
import httpx
from rich import print as rprint
from rich.table import Table
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich.text import Text

console = Console()
BASE_URL = "http://localhost:8000/api"

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

class AetherClient:
    def __init__(self):
        self.http    = httpx.AsyncClient(base_url=BASE_URL, timeout=10.0)
        self.token   = None
        self.user_id = None

    async def close(self):
        await self.http.aclose()

    async def register(self, email: str, username: str, password: str) -> dict:
        r = await self.http.post("/auth/register", json={
            "email": email, "username": username, "password": password,
        })
        r.raise_for_status()
        return r.json()

    async def login(self, email: str, password: str) -> str:
        r = await self.http.post(
            "/auth/token",
            data={"username": email, "password": password},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        r.raise_for_status()
        data = r.json()
        self.token   = data["access_token"]
        self.user_id = data["user_id"]
        self.http.headers.update({"Authorization": f"Bearer {self.token}"})
        return self.token

    async def create_product(self, **kwargs) -> dict:
        r = await self.http.post("/products/", json=kwargs)
        r.raise_for_status()
        return r.json()

    async def list_products(self) -> list:
        r = await self.http.get("/products/")
        r.raise_for_status()
        return r.json()

    async def create_order(self, items: list, currency: str = "BTC") -> dict:
        r = await self.http.post("/orders/", json={
            "items": items,
            "preferred_currency": currency,
            "shipping_addr": {
                "name": "Satoshi Nakamoto",
                "line1": "1 Blockchain Way",
                "city": "Cryptopia",
                "country": "GB",
            },
        })
        r.raise_for_status()
        return r.json()

    async def create_invoice(self, order_id: str, currency: str = "BTC") -> dict:
        r = await self.http.post("/payments/create-invoice", json={
            "order_id": order_id,
            "currency": currency,
        })
        r.raise_for_status()
        return r.json()

    async def payment_status(self, payment_id: str) -> dict:
        r = await self.http.get(f"/payments/{payment_id}/status")
        r.raise_for_status()
        return r.json()

    async def pow_stats(self) -> dict:
        r = await self.http.get("/pow/stats")
        r.raise_for_status()
        return r.json()

    async def start_mining_session(self) -> dict:
        r = await self.http.post("/pow/session/start", json={"user_id": self.user_id})
        r.raise_for_status()
        return r.json()

    async def submit_share(self, session_key: str, nonce: str,
                           hash_result: str, template_id: str) -> dict:
        r = await self.http.post("/pow/session/submit", json={
            "session_key": session_key,
            "nonce": nonce,
            "hash_result": hash_result,
            "block_template_id": template_id,
        })
        r.raise_for_status()
        return r.json()

    async def heartbeat(self, session_key: str, hr: float, hashes: float) -> dict:
        r = await self.http.post("/pow/session/heartbeat", params={
            "session_key": session_key, "hash_rate": hr, "hashes": hashes,
        })
        r.raise_for_status()
        return r.json()


# ─────────────────────────────────────────────────────────────────────────────
# Commands
# ─────────────────────────────────────────────────────────────────────────────

SAMPLE_PRODUCTS = [
    dict(
        sku="AETHER-NODE-001",
        name="AETHER NODE UNIT",
        description="Dedicated mining node. ARM64 quad-core, 8GB RAM, AetherOS pre-flashed.",
        price_usd=299.00, stock=12, is_digital=False,
        tags=["hardware", "mining"],
    ),
    dict(
        sku="CRYPTO-VAULT-002",
        name="CRYPTOGRAPHIC VAULT",
        description="Air-gapped hardware wallet. BTC, XMR, XLM, USDT. Military-grade secure element.",
        price_usd=149.50, stock=30, is_digital=False,
        tags=["hardware", "security"],
    ),
    dict(
        sku="SHADOW-OS-003",
        name="SHADOW PROTOCOL v2",
        description="Privacy OS image. Tor-native, Monero daemon pre-configured. Instant delivery.",
        price_usd=49.00, stock=999, is_digital=True,
        tags=["software", "privacy"],
    ),
    dict(
        sku="LN-MESH-004",
        name="LIGHTNING MESH KIT",
        description="LN node + mesh antenna array. DIY deployment kit.",
        price_usd=189.00, stock=8, is_digital=False,
        tags=["hardware", "lightning"],
    ),
    dict(
        sku="AETHER-SDK-005",
        name="AETHER SDK PRO",
        description="Developer toolkit. Full API + CLI. Instant delivery.",
        price_usd=99.00, stock=999, is_digital=True,
        tags=["software", "dev"],
    ),
]


async def cmd_seed():
    """Seed the database with admin account + sample products."""
    client = AetherClient()
    try:
        console.rule("[cyan]AETHERCOMMERCE SEED[/cyan]")

        # Create admin
        console.print("\n[bold]→ Creating admin account…[/bold]")
        try:
            await client.register("admin@aethercommerce.io", "admin", "aether123!")
            console.print("[green]✓ Admin registered[/green]")
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                console.print("[yellow]ℹ Admin already exists, continuing…[/yellow]")

        await client.login("admin@aethercommerce.io", "aether123!")
        console.print(f"[green]✓ Logged in as admin[/green]")

        # Seed products
        console.print("\n[bold]→ Creating products…[/bold]")
        table = Table(title="Seeded Products", style="cyan")
        table.add_column("SKU",        style="dim")
        table.add_column("Name",       style="bold")
        table.add_column("Price",      justify="right")
        table.add_column("Digital",    justify="center")
        table.add_column("Stock",      justify="right")

        for p_data in SAMPLE_PRODUCTS:
            try:
                product = await client.create_product(**p_data)
                table.add_row(
                    product["sku"],
                    product["name"],
                    f"${product['price_usd']:.2f}",
                    "✓" if product["is_digital"] else "—",
                    str(product["stock"]),
                )
            except httpx.HTTPStatusError:
                table.add_row(p_data["sku"], p_data["name"], "—", "—", "already exists")

        console.print(table)
        console.print("\n[green bold]✓ Seed complete.[/green bold]")
    finally:
        await client.close()


async def cmd_order():
    """Create an order and generate a crypto payment invoice."""
    client = AetherClient()
    try:
        console.rule("[cyan]CREATE ORDER + INVOICE[/cyan]")

        # Login / register test user
        try:
            await client.register("buyer@example.com", "testbuyer", "buyer1234!")
        except httpx.HTTPStatusError:
            pass
        await client.login("buyer@example.com", "buyer1234!")
        console.print("[green]✓ Authenticated[/green]\n")

        # Pick products
        products = await client.list_products()
        if not products:
            console.print("[red]No products found. Run `seed` first.[/red]")
            return

        items = [{"product_id": products[0]["id"], "quantity": 1}]
        if len(products) > 1:
            items.append({"product_id": products[1]["id"], "quantity": 1})

        console.print("[bold]→ Creating order…[/bold]")
        order = await client.create_order(items, currency="BTC")
        console.print(Panel(
            f"[bold]Order ID:[/bold]   [cyan]{order['id']}[/cyan]\n"
            f"[bold]Status:[/bold]     [yellow]{order['status']}[/yellow]\n"
            f"[bold]Items:[/bold]      {len(order['items'])}\n"
            f"[bold]Total:[/bold]      [green]${order['total_usd']:.2f} USD[/green]",
            title="📦 Order Created",
            border_style="cyan",
        ))

        # Generate invoice — try multiple currencies for demo
        for currency in ["BTC", "BTC_LN", "XMR", "XLM", "USDT_ERC20"]:
            console.print(f"\n[bold]→ Generating {currency} invoice…[/bold]")
            try:
                invoice = await client.create_invoice(order["id"], currency)
                _print_invoice(invoice)
                break   # show first successful only in demo
            except httpx.HTTPStatusError as e:
                console.print(f"[red]  {currency} invoice error: {e.response.text}[/red]")

    finally:
        await client.close()


def _print_invoice(inv: dict):
    addr = inv.get("receive_address") or "(see invoice string)"
    bolt = inv.get("invoice_str", "")
    console.print(Panel(
        f"[bold]Payment ID:[/bold]     [cyan]{inv['payment_id']}[/cyan]\n"
        f"[bold]Currency:[/bold]       [yellow]{inv['currency']}[/yellow]\n"
        f"[bold]Amount:[/bold]         [green]{inv['amount_crypto']:.8f} {inv['currency']}[/green]\n"
        f"[bold]USD equiv:[/bold]      [green]${inv['amount_usd']:.2f}[/green]\n"
        f"[bold]Rate:[/bold]           1 {inv['currency']} = ${inv['exchange_rate']:.4f}\n"
        f"[bold]Address:[/bold]        [dim]{addr[:48]}…[/dim]\n"
        f"[bold]Invoice:[/bold]        [dim]{bolt[:64]}{'…' if len(bolt)>64 else ''}[/dim]\n"
        f"[bold]Status:[/bold]         [yellow]{inv['status']}[/yellow]",
        title=f"⚡ {inv['currency']} Invoice",
        border_style="yellow",
    ))


async def cmd_track():
    """Poll payment status for a given payment ID."""
    if len(sys.argv) < 3:
        console.print("[red]Usage: demo.py track <payment_id>[/red]")
        return

    payment_id = sys.argv[2]
    client = AetherClient()
    try:
        await client.login("buyer@example.com", "buyer1234!")
        console.print(f"\n[bold]Polling payment [cyan]{payment_id[:16]}…[/cyan][/bold]\n")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Waiting for confirmation…", total=None)
            for attempt in range(20):
                await asyncio.sleep(5)
                try:
                    status = await client.payment_status(payment_id)
                    s = status["status"]
                    progress.update(task, description=f"Attempt {attempt+1} | Status: [bold]{s}[/bold]")
                    if s == "confirmed":
                        progress.stop()
                        console.print(Panel(
                            f"[green bold]✓ Payment Confirmed![/green bold]\n"
                            f"TX Hash: {status.get('tx_hash', 'n/a')}\n"
                            f"Confirmations: {status.get('confirmations', 0)}",
                            border_style="green",
                        ))
                        return
                    elif s == "expired":
                        progress.stop()
                        console.print("[red]✗ Invoice expired.[/red]")
                        return
                except Exception as e:
                    progress.update(task, description=f"Error: {e}")

        console.print("[yellow]Polling complete — payment still pending.[/yellow]")
    finally:
        await client.close()


async def cmd_mine():
    """
    Local CPU mining demo.
    Connects to the PoW API and mines shares using Python's hashlib.
    """
    console.rule("[cyan]PoW MINING DEMO[/cyan]")
    client = AetherClient()
    try:
        # Anonymous session
        session = await client.start_mining_session()
        session_key    = session["session_key"]
        difficulty     = session["difficulty"]
        last_hash      = session["last_block_hash"]
        target         = "0" * difficulty

        console.print(Panel(
            f"[bold]Session Key:[/bold]    [cyan]{session_key}[/cyan]\n"
            f"[bold]Difficulty:[/bold]     {difficulty} leading zeros\n"
            f"[bold]Prev Hash:[/bold]      [dim]{last_hash[:32]}…[/dim]\n"
            f"[bold]Reward:[/bold]         [yellow]{session['current_reward']:.2f} AETHER[/yellow]",
            title="⛏ Mining Session Started",
            border_style="cyan",
        ))

        total_hashes   = 0
        blocks_found   = 0
        start          = time.time()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Mining…", total=None)

            nonce = 0
            last_hb = time.time()
            while total_hashes < 200_000:       # cap demo at 200k hashes
                # Compute candidate hash
                payload = json.dumps({
                    "prev": last_hash, "nonce": str(nonce),
                    "session": session_key, "t": int(start),
                }, sort_keys=True)
                h = hashlib.sha256(payload.encode()).hexdigest()
                total_hashes += 1
                nonce += 1

                if h.startswith(target):
                    blocks_found += 1
                    console.print(f"\n[bold yellow]🏆  BLOCK FOUND! nonce={nonce} hash={h[:24]}…[/bold yellow]")
                    result = await client.submit_share(session_key, str(nonce), h, "demo")
                    if result.get("block_found"):
                        console.print(f"[green]  Server accepted! Reward: {result.get('reward', 0):.2f} Æ[/green]")
                    last_hash = h   # mine on top of found block

                elapsed = time.time() - start
                hr = total_hashes / max(elapsed, 1)
                progress.update(
                    task,
                    description=(
                        f"Hashes: [cyan]{total_hashes:,}[/cyan]  "
                        f"HR: [green]{hr/1000:.1f} kH/s[/green]  "
                        f"Blocks: [yellow]{blocks_found}[/yellow]"
                    ),
                )

                # Heartbeat every 10s
                if time.time() - last_hb > 10:
                    await client.heartbeat(session_key, hr / 1_000_000, total_hashes)
                    last_hb = time.time()

        elapsed = time.time() - start
        console.print(Panel(
            f"[bold]Total Hashes:[/bold]   [cyan]{total_hashes:,}[/cyan]\n"
            f"[bold]Blocks Found:[/bold]   [yellow]{blocks_found}[/yellow]\n"
            f"[bold]Average HR:[/bold]     [green]{total_hashes/elapsed/1000:.1f} kH/s[/green]\n"
            f"[bold]Duration:[/bold]       {elapsed:.1f}s",
            title="⛏ Mining Session Complete",
            border_style="green",
        ))

    finally:
        await client.close()


async def cmd_prices():
    """Fetch and display live crypto prices from the network stats endpoint."""
    client = AetherClient()
    try:
        r = await client.http.get("/network/stats")
        r.raise_for_status()
        data = r.json()
        prices = data.get("prices", {})
        pow    = data.get("pow", {})

        table = Table(title="🔴 Live Crypto Prices", style="cyan")
        table.add_column("Currency", style="bold")
        table.add_column("USD Price", justify="right", style="green")

        for ccy, price in prices.items():
            table.add_row(ccy, f"${float(price):,.4f}")
        console.print(table)

        console.print(Panel(
            "\n".join(f"[bold]{k}:[/bold] {v}" for k, v in pow.items()),
            title="⛏ PoW Network Stats",
            border_style="yellow",
        ))
    finally:
        await client.close()


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

COMMANDS = {
    "seed":   cmd_seed,
    "order":  cmd_order,
    "track":  cmd_track,
    "mine":   cmd_mine,
    "prices": cmd_prices,
}


async def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd not in COMMANDS:
        console.print(Panel(
            "\n".join(f"  [cyan]{c}[/cyan]" for c in COMMANDS),
            title="AetherCommerce CLI — Available Commands",
            border_style="cyan",
        ))
        return
    await COMMANDS[cmd]()


if __name__ == "__main__":
    asyncio.run(main())
