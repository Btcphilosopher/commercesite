import { useState, useEffect, useRef, useCallback } from "react";
import { motion, AnimatePresence, useMotionValue, useSpring } from "framer-motion";

/* ═══════════════════════════════════════════════════════════════════════════
   AetherCommerce — Anglo-Futurist SPA
   Typography: Orbitron (display) + Share Tech Mono (mono) + Barlow (body)
   Palette: Obsidian, Aether Blue, Electric Cyan, Bone White, Blood Gold
═══════════════════════════════════════════════════════════════════════════ */

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

// ── Fonts injected via <style> ──────────────────────────────────────────────
const FONTS = `
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;600;700;900&family=Share+Tech+Mono&family=Barlow:wght@300;400;500;600&family=Barlow+Condensed:wght@400;600;700&display=swap');

:root {
  --obsidian:    #080c14;
  --abyss:       #050810;
  --aether:      #0d6efd;
  --cyan:        #00f5ff;
  --cyan-dim:    #00d4df40;
  --gold:        #c8940a;
  --gold-bright: #f0b429;
  --bone:        #e8e4d9;
  --steel:       #8899aa;
  --grid:        #ffffff08;
  --border:      #ffffff12;
  --glow-cyan:   0 0 20px #00f5ff44, 0 0 40px #00f5ff22;
  --glow-gold:   0 0 20px #f0b42944, 0 0 40px #f0b42922;
}

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

html { scroll-behavior: smooth; }

body {
  background: var(--obsidian);
  color: var(--bone);
  font-family: 'Barlow', sans-serif;
  font-weight: 300;
  overflow-x: hidden;
  cursor: none;
}

/* Custom scrollbar */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: var(--abyss); }
::-webkit-scrollbar-thumb { background: var(--aether); border-radius: 2px; }

/* Global grid overlay */
body::before {
  content: '';
  position: fixed; inset: 0;
  background-image:
    linear-gradient(var(--grid) 1px, transparent 1px),
    linear-gradient(90deg, var(--grid) 1px, transparent 1px);
  background-size: 60px 60px;
  pointer-events: none;
  z-index: 0;
}

.font-display { font-family: 'Orbitron', monospace; }
.font-mono    { font-family: 'Share Tech Mono', monospace; }
.font-condensed { font-family: 'Barlow Condensed', sans-serif; }
`;

// ─────────────────────────────────────────────────────────────────────────────
// Mock data (replace with API calls in production)
// ─────────────────────────────────────────────────────────────────────────────

const MOCK_PRODUCTS = [
  { id: "1", name: "AETHER NODE UNIT", price_usd: 299.00, stock: 12, is_digital: false,
    description: "Dedicated mining node. ARM64 quad-core, 8GB RAM, pre-flashed with AetherOS.",
    tags: ["hardware", "mining"], images: ["#"] },
  { id: "2", name: "CRYPTOGRAPHIC VAULT", price_usd: 149.50, stock: 30, is_digital: false,
    description: "Air-gapped hardware wallet. Supports BTC, XMR, XLM, USDT. Military-grade.",
    tags: ["hardware", "security"], images: ["#"] },
  { id: "3", name: "SHADOW PROTOCOL v2", price_usd: 49.00, stock: 999, is_digital: true,
    description: "Privacy-focused OS image. Tor-native routing, Monero daemon pre-configured.",
    tags: ["software", "privacy"], images: ["#"] },
  { id: "4", name: "LIGHTNING MESH KIT", price_usd: 189.00, stock: 8, is_digital: false,
    description: "DIY Lightning Network node + mesh antenna array. Deploy anywhere.",
    tags: ["hardware", "lightning"], images: ["#"] },
  { id: "5", name: "AETHER SDK PRO", price_usd: 99.00, stock: 999, is_digital: true,
    description: "Developer toolkit for AetherCommerce integrations. Full API + CLI.",
    tags: ["software", "dev"], images: ["#"] },
  { id: "6", name: "STELLAR GATEWAY BOX", price_usd: 220.00, stock: 5, is_digital: false,
    description: "Stellar anchor hardware. Accepts XLM + USDC, bridges to legacy banking.",
    tags: ["hardware", "stellar"], images: ["#"] },
];

const MOCK_PRICES = { BTC: 64850, XMR: 162.4, XLM: 0.112, USDT: 1.00 };

const CRYPTOS = [
  { id: "BTC",    label: "Bitcoin",         symbol: "₿",  color: "#f7931a" },
  { id: "BTC_LN", label: "Lightning",       symbol: "⚡", color: "#8b5cf6" },
  { id: "XMR",    label: "Monero",          symbol: "ɱ",  color: "#ff6600" },
  { id: "XLM",    label: "Stellar",         symbol: "✦",  color: "#00b4d8" },
  { id: "USDT",   label: "Tether",          symbol: "₮",  color: "#26a17b" },
  { id: "AETHER", label: "Aether Token",    symbol: "Æ",  color: "#00f5ff" },
];

// ─────────────────────────────────────────────────────────────────────────────
// Utility hooks
// ─────────────────────────────────────────────────────────────────────────────

function useMousePosition() {
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const sx = useSpring(x, { stiffness: 500, damping: 50 });
  const sy = useSpring(y, { stiffness: 500, damping: 50 });
  useEffect(() => {
    const h = (e) => { x.set(e.clientX); y.set(e.clientY); };
    window.addEventListener("mousemove", h);
    return () => window.removeEventListener("mousemove", h);
  }, [x, y]);
  return { x: sx, y: sy };
}

function useLivePrices() {
  const [prices, setPrices] = useState(MOCK_PRICES);
  useEffect(() => {
    const tick = () => {
      setPrices(p => ({
        BTC:  p.BTC  + (Math.random() - 0.5) * 200,
        XMR:  p.XMR  + (Math.random() - 0.5) * 2,
        XLM:  p.XLM  + (Math.random() - 0.5) * 0.002,
        USDT: 1.00,
      }));
    };
    const id = setInterval(tick, 3000);
    return () => clearInterval(id);
  }, []);
  return prices;
}

function usePowStats() {
  const [stats, setStats] = useState({
    active_sessions: 0, network_hash_rate_mhs: 0,
    total_tokens_issued: 0, current_difficulty: 4,
    hosting_uptime_pct: 0, chain_height: 0,
  });
  useEffect(() => {
    const animate = () => {
      setStats(s => ({
        active_sessions:     Math.max(0, s.active_sessions + Math.round((Math.random() - 0.4) * 2)),
        network_hash_rate_mhs: Math.max(0, s.network_hash_rate_mhs + (Math.random() - 0.3) * 5),
        total_tokens_issued: s.total_tokens_issued + Math.random() * 0.02,
        current_difficulty:  s.current_difficulty,
        hosting_uptime_pct:  Math.min(100, Math.max(70, s.hosting_uptime_pct + (Math.random()-0.5)*2)),
        chain_height:        s.chain_height + (Math.random() > 0.97 ? 1 : 0),
      }));
    };
    const id = setInterval(animate, 1200);
    return () => clearInterval(id);
  }, []);
  return stats;
}

// ─────────────────────────────────────────────────────────────────────────────
// Custom cursor
// ─────────────────────────────────────────────────────────────────────────────

function Cursor() {
  const { x, y } = useMousePosition();
  return (
    <>
      <motion.div
        style={{ x, y, translateX: "-50%", translateY: "-50%" }}
        className="cursor-dot"
      />
      <motion.div
        style={{
          x, y,
          translateX: "-50%", translateY: "-50%",
          position: "fixed", width: 32, height: 32,
          border: "1px solid var(--cyan)", borderRadius: "50%",
          pointerEvents: "none", zIndex: 9999, opacity: 0.6,
          mixBlendMode: "screen",
        }}
        transition={{ type: "spring", stiffness: 150, damping: 15, mass: 0.5 }}
      />
    </>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Particle Canvas background
// ─────────────────────────────────────────────────────────────────────────────

function ParticleField() {
  const canvasRef = useRef(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    let raf;
    const resize = () => {
      canvas.width  = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);
    const N = 80;
    const particles = Array.from({ length: N }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.3,
      vy: (Math.random() - 0.5) * 0.3,
      r: Math.random() * 1.5 + 0.5,
    }));
    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      particles.forEach(p => {
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0) p.x = canvas.width;
        if (p.x > canvas.width) p.x = 0;
        if (p.y < 0) p.y = canvas.height;
        if (p.y > canvas.height) p.y = 0;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(0,245,255,0.25)";
        ctx.fill();
      });
      // Connect nearby particles
      for (let i = 0; i < N; i++) {
        for (let j = i + 1; j < N; j++) {
          const dx = particles[i].x - particles[j].x;
          const dy = particles[i].y - particles[j].y;
          const d = Math.sqrt(dx * dx + dy * dy);
          if (d < 120) {
            ctx.beginPath();
            ctx.moveTo(particles[i].x, particles[i].y);
            ctx.lineTo(particles[j].x, particles[j].y);
            ctx.strokeStyle = `rgba(0,245,255,${0.06 * (1 - d / 120)})`;
            ctx.lineWidth = 0.5;
            ctx.stroke();
          }
        }
      }
      raf = requestAnimationFrame(draw);
    };
    draw();
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", resize); };
  }, []);
  return (
    <canvas
      ref={canvasRef}
      style={{ position: "fixed", inset: 0, zIndex: 0, pointerEvents: "none", opacity: 0.4 }}
    />
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Animated number
// ─────────────────────────────────────────────────────────────────────────────

function AnimNum({ value, decimals = 0, prefix = "", suffix = "" }) {
  const [disp, setDisp] = useState(0);
  useEffect(() => {
    const target = Number(value);
    let start = disp;
    const step = (target - start) / 20;
    let count = 0;
    const id = setInterval(() => {
      start += step;
      count++;
      setDisp(start);
      if (count >= 20) { clearInterval(id); setDisp(target); }
    }, 20);
    return () => clearInterval(id);
  }, [value]);
  return <>{prefix}{disp.toFixed(decimals)}{suffix}</>;
}

// ─────────────────────────────────────────────────────────────────────────────
// Glitch text effect
// ─────────────────────────────────────────────────────────────────────────────

function GlitchText({ text, className = "" }) {
  return (
    <span className={`glitch ${className}`} data-text={text}>
      {text}
    </span>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Ticker bar
// ─────────────────────────────────────────────────────────────────────────────

function PriceTicker({ prices }) {
  const items = [
    { label: "BTC/USD",  val: `$${prices.BTC?.toFixed(0)}`,  up: true  },
    { label: "XMR/USD",  val: `$${prices.XMR?.toFixed(2)}`,  up: false },
    { label: "XLM/USD",  val: `$${prices.XLM?.toFixed(4)}`,  up: true  },
    { label: "USDT/USD", val: `$${(1).toFixed(2)}`,          up: true  },
    { label: "AETHER",   val: `$0.0100`,                      up: true  },
  ];
  return (
    <div style={{
      position: "fixed", top: 0, left: 0, right: 0, zIndex: 100,
      background: "rgba(5,8,16,0.95)",
      borderBottom: "1px solid var(--border)",
      backdropFilter: "blur(10px)",
      height: 36, overflow: "hidden",
      display: "flex", alignItems: "center",
    }}>
      <motion.div
        style={{ display: "flex", gap: 48, paddingLeft: "100vw" }}
        animate={{ x: "-100%" }}
        transition={{ duration: 30, repeat: Infinity, ease: "linear" }}
      >
        {[...items, ...items].map((item, i) => (
          <span key={i} style={{
            fontFamily: "'Share Tech Mono', monospace",
            fontSize: 11,
            letterSpacing: "0.1em",
            whiteSpace: "nowrap",
          }}>
            <span style={{ color: "var(--steel)" }}>{item.label} </span>
            <span style={{ color: item.up ? "var(--cyan)" : "#ff4444" }}>
              {item.val} {item.up ? "▲" : "▼"}
            </span>
          </span>
        ))}
      </motion.div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Navigation
// ─────────────────────────────────────────────────────────────────────────────

function Nav({ page, setPage, cartCount }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const h = () => setScrolled(window.scrollY > 40);
    window.addEventListener("scroll", h);
    return () => window.removeEventListener("scroll", h);
  }, []);

  const links = ["STORE", "NETWORK", "MINING", "ABOUT"];

  return (
    <motion.nav
      style={{
        position: "fixed", top: 36, left: 0, right: 0, zIndex: 99,
        padding: "0 40px",
        height: 64,
        display: "flex", alignItems: "center", justifyContent: "space-between",
        background: scrolled ? "rgba(5,8,16,0.92)" : "transparent",
        borderBottom: scrolled ? "1px solid var(--border)" : "none",
        backdropFilter: scrolled ? "blur(16px)" : "none",
        transition: "all 0.4s ease",
      }}
      initial={{ y: -80 }}
      animate={{ y: 0 }}
      transition={{ delay: 0.3, duration: 0.6 }}
    >
      {/* Logo */}
      <button
        onClick={() => setPage("home")}
        style={{ background: "none", border: "none", cursor: "none" }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{
            width: 32, height: 32,
            border: "2px solid var(--cyan)",
            transform: "rotate(45deg)",
            display: "flex", alignItems: "center", justifyContent: "center",
            boxShadow: "var(--glow-cyan)",
          }}>
            <span style={{
              fontFamily: "Orbitron", fontSize: 12, color: "var(--cyan)",
              transform: "rotate(-45deg)",
            }}>Æ</span>
          </div>
          <span style={{
            fontFamily: "Orbitron", fontWeight: 700, fontSize: 14,
            letterSpacing: "0.3em", color: "var(--bone)",
          }}>AETHER<span style={{ color: "var(--cyan)" }}>COMMERCE</span></span>
        </div>
      </button>

      {/* Links */}
      <div style={{ display: "flex", gap: 40, alignItems: "center" }}>
        {links.map(l => (
          <button
            key={l}
            onClick={() => setPage(l.toLowerCase())}
            style={{
              background: "none", border: "none", cursor: "none",
              fontFamily: "Barlow Condensed", fontWeight: 600,
              fontSize: 11, letterSpacing: "0.2em",
              color: page === l.toLowerCase() ? "var(--cyan)" : "var(--steel)",
              transition: "color 0.2s",
              position: "relative",
            }}
          >
            {l}
            {page === l.toLowerCase() && (
              <motion.div layoutId="nav-indicator" style={{
                position: "absolute", bottom: -4, left: 0, right: 0,
                height: 1, background: "var(--cyan)",
                boxShadow: "var(--glow-cyan)",
              }} />
            )}
          </button>
        ))}

        {/* Cart */}
        <button
          onClick={() => setPage("cart")}
          style={{
            background: "none", border: "1px solid var(--border)",
            cursor: "none", padding: "6px 14px",
            fontFamily: "Barlow Condensed", fontSize: 11, letterSpacing: "0.2em",
            color: "var(--bone)",
            display: "flex", alignItems: "center", gap: 8,
            transition: "border-color 0.2s, color 0.2s",
          }}
        >
          ⬡ CART
          {cartCount > 0 && (
            <motion.span
              key={cartCount}
              initial={{ scale: 1.5 }}
              animate={{ scale: 1 }}
              style={{
                background: "var(--cyan)", color: "var(--obsidian)",
                borderRadius: "50%", width: 18, height: 18,
                display: "flex", alignItems: "center", justifyContent: "center",
                fontFamily: "Orbitron", fontSize: 9, fontWeight: 900,
              }}
            >
              {cartCount}
            </motion.span>
          )}
        </button>
      </div>
    </motion.nav>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Hero Section
// ─────────────────────────────────────────────────────────────────────────────

function Hero({ setPage, powStats }) {
  return (
    <section style={{
      minHeight: "100vh", display: "flex", alignItems: "center",
      padding: "120px 40px 60px",
      position: "relative", overflow: "hidden",
    }}>
      {/* Diagonal accent lines */}
      <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.15 }} aria-hidden>
        <line x1="0" y1="100%" x2="60%" y2="0" stroke="#00f5ff" strokeWidth="1"/>
        <line x1="100%" y1="0" x2="40%" y2="100%" stroke="#00f5ff" strokeWidth="0.5"/>
        <line x1="0" y1="60%" x2="30%" y2="0" stroke="#0d6efd" strokeWidth="0.5"/>
      </svg>

      {/* Right side hex decoration */}
      <svg
        style={{ position: "absolute", right: 80, top: "50%", transform: "translateY(-50%)", opacity: 0.06 }}
        width="400" height="400" viewBox="0 0 400 400" aria-hidden
      >
        {[0,60,120,180].map(r => (
          <polygon key={r}
            points="200,40 340,120 340,280 200,360 60,280 60,120"
            fill="none" stroke="#00f5ff" strokeWidth="1"
            transform={`rotate(${r} 200 200)`}
          />
        ))}
      </svg>

      <div style={{ maxWidth: 800, position: "relative", zIndex: 1 }}>
        <motion.div
          initial={{ opacity: 0, x: -40 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.8 }}
        >
          <p style={{
            fontFamily: "Share Tech Mono", fontSize: 11, letterSpacing: "0.4em",
            color: "var(--cyan)", marginBottom: 24,
          }}>
            ∷ DECENTRALISED COMMERCE PROTOCOL v1.0 ∷
          </p>
          <h1 style={{
            fontFamily: "Orbitron", fontWeight: 900,
            fontSize: "clamp(42px, 7vw, 88px)",
            lineHeight: 0.95, letterSpacing: "-0.02em",
            color: "var(--bone)", marginBottom: 12,
          }}>
            AETHER
          </h1>
          <h1 style={{
            fontFamily: "Orbitron", fontWeight: 400,
            fontSize: "clamp(42px, 7vw, 88px)",
            lineHeight: 0.95, letterSpacing: "-0.02em",
            color: "transparent",
            WebkitTextStroke: "1px var(--cyan)",
            textShadow: "var(--glow-cyan)",
            marginBottom: 40,
          }}>
            COMMERCE
          </h1>
          <p style={{
            fontFamily: "Barlow", fontWeight: 300, fontSize: 18,
            color: "var(--steel)", maxWidth: 540, lineHeight: 1.7,
            marginBottom: 48,
          }}>
            A sovereign multi-crypto e-commerce platform with proof-of-work
            hosting, Lightning micropayments, and zero-knowledge privacy.
            Trade in BTC, XMR, XLM, USDT — or mine your own AETHER tokens.
          </p>

          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            <motion.button
              whileHover={{ scale: 1.02, boxShadow: "var(--glow-cyan)" }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setPage("store")}
              style={{
                padding: "14px 36px",
                background: "var(--cyan)", color: "var(--obsidian)",
                border: "none", cursor: "none",
                fontFamily: "Orbitron", fontWeight: 700,
                fontSize: 11, letterSpacing: "0.3em",
              }}
            >
              ENTER STORE →
            </motion.button>
            <motion.button
              whileHover={{ scale: 1.02, borderColor: "var(--gold-bright)", color: "var(--gold-bright)" }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setPage("mining")}
              style={{
                padding: "14px 36px",
                background: "transparent",
                border: "1px solid var(--gold)", color: "var(--gold)",
                cursor: "none",
                fontFamily: "Orbitron", fontWeight: 700,
                fontSize: 11, letterSpacing: "0.3em",
                transition: "all 0.2s",
              }}
            >
              ⛏ START MINING
            </motion.button>
          </div>
        </motion.div>

        {/* Stats row */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6, duration: 0.6 }}
          style={{
            marginTop: 80, display: "grid",
            gridTemplateColumns: "repeat(4, 1fr)",
            gap: 1, borderTop: "1px solid var(--border)",
          }}
        >
          {[
            { label: "ACTIVE MINERS", val: powStats.active_sessions, dec: 0, suffix: "" },
            { label: "NETWORK H/s",   val: powStats.network_hash_rate_mhs, dec: 1, suffix: " MH/s" },
            { label: "TOKENS ISSUED", val: powStats.total_tokens_issued, dec: 2, suffix: " Æ" },
            { label: "UPTIME",        val: powStats.hosting_uptime_pct, dec: 1, suffix: "%" },
          ].map(s => (
            <div key={s.label} style={{
              padding: "24px 0", borderRight: "1px solid var(--border)",
              paddingRight: 24, marginRight: -1,
            }}>
              <div style={{
                fontFamily: "Share Tech Mono", fontSize: 22,
                color: "var(--cyan)", marginBottom: 4,
              }}>
                <AnimNum value={s.val} decimals={s.dec} suffix={s.suffix} />
              </div>
              <div style={{
                fontFamily: "Barlow Condensed", fontSize: 10,
                letterSpacing: "0.2em", color: "var(--steel)",
              }}>
                {s.label}
              </div>
            </div>
          ))}
        </motion.div>
      </div>
    </section>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Product Card
// ─────────────────────────────────────────────────────────────────────────────

function ProductCard({ product, onAddToCart, prices }) {
  const [hovered, setHovered] = useState(false);
  const btcPrice = (product.price_usd / prices.BTC).toFixed(6);
  const isLow = product.stock <= 5;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      onHoverStart={() => setHovered(true)}
      onHoverEnd={() => setHovered(false)}
      style={{
        background: hovered ? "rgba(0,245,255,0.03)" : "rgba(255,255,255,0.02)",
        border: `1px solid ${hovered ? "rgba(0,245,255,0.3)" : "var(--border)"}`,
        transition: "all 0.3s ease",
        position: "relative", overflow: "hidden",
        cursor: "none",
      }}
    >
      {/* Corner accents */}
      {hovered && <>
        <div style={{ position:"absolute",top:0,left:0,width:20,height:1,background:"var(--cyan)" }} />
        <div style={{ position:"absolute",top:0,left:0,width:1,height:20,background:"var(--cyan)" }} />
        <div style={{ position:"absolute",bottom:0,right:0,width:20,height:1,background:"var(--cyan)" }} />
        <div style={{ position:"absolute",bottom:0,right:0,width:1,height:20,background:"var(--cyan)" }} />
      </>}

      {/* Image placeholder */}
      <div style={{
        height: 180, background: "var(--abyss)",
        display: "flex", alignItems: "center", justifyContent: "center",
        position: "relative", overflow: "hidden",
      }}>
        {/* Abstract product visualiser */}
        <svg width="100" height="100" viewBox="0 0 100 100">
          <polygon points="50,10 90,30 90,70 50,90 10,70 10,30"
            fill="none" stroke="var(--cyan)" strokeWidth="1" opacity="0.4" />
          <polygon points="50,25 75,37 75,63 50,75 25,63 25,37"
            fill="none" stroke="var(--cyan)" strokeWidth="1" opacity="0.6" />
          <circle cx="50" cy="50" r="8" fill="var(--cyan)" opacity="0.8" />
        </svg>
        {product.is_digital && (
          <span style={{
            position: "absolute", top: 10, right: 10,
            fontFamily: "Share Tech Mono", fontSize: 9, letterSpacing: "0.2em",
            background: "rgba(139,92,246,0.2)", color: "#a78bfa",
            border: "1px solid rgba(139,92,246,0.4)", padding: "2px 8px",
          }}>
            DIGITAL
          </span>
        )}
      </div>

      <div style={{ padding: "20px 24px 24px" }}>
        <div style={{
          fontFamily: "Barlow Condensed", fontSize: 9, letterSpacing: "0.3em",
          color: "var(--steel)", marginBottom: 8,
        }}>
          {product.tags.join(" · ")}
        </div>
        <h3 style={{
          fontFamily: "Orbitron", fontWeight: 700,
          fontSize: 14, letterSpacing: "0.1em",
          color: "var(--bone)", marginBottom: 8,
        }}>
          {product.name}
        </h3>
        <p style={{
          fontFamily: "Barlow", fontSize: 12,
          color: "var(--steel)", lineHeight: 1.6, marginBottom: 16,
        }}>
          {product.description}
        </p>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
          <div>
            <div style={{
              fontFamily: "Orbitron", fontWeight: 700, fontSize: 20,
              color: "var(--bone)",
            }}>
              ${product.price_usd.toFixed(2)}
            </div>
            <div style={{
              fontFamily: "Share Tech Mono", fontSize: 10, color: "var(--steel)",
            }}>
              ≈ {btcPrice} BTC
            </div>
          </div>

          <div style={{ textAlign: "right" }}>
            {!product.is_digital && (
              <div style={{
                fontFamily: "Share Tech Mono", fontSize: 9,
                color: isLow ? "var(--gold)" : "var(--steel)",
                marginBottom: 8,
              }}>
                {isLow ? `⚠ ${product.stock} REMAIN` : `${product.stock} IN STOCK`}
              </div>
            )}
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => onAddToCart(product)}
              style={{
                background: "transparent", border: "1px solid var(--cyan)",
                color: "var(--cyan)", cursor: "none",
                fontFamily: "Orbitron", fontSize: 9, fontWeight: 700,
                letterSpacing: "0.2em", padding: "8px 18px",
                transition: "background 0.2s",
              }}
            >
              + ADD
            </motion.button>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Store Page
// ─────────────────────────────────────────────────────────────────────────────

function StorePage({ cart, setCart, prices }) {
  const [filter, setFilter] = useState("all");

  const addToCart = (product) => {
    setCart(c => {
      const existing = c.find(i => i.id === product.id);
      if (existing) return c.map(i => i.id === product.id ? {...i, qty: i.qty+1} : i);
      return [...c, {...product, qty: 1}];
    });
  };

  const filters = ["all", "hardware", "software", "mining", "security"];
  const shown = filter === "all" ? MOCK_PRODUCTS
    : MOCK_PRODUCTS.filter(p => p.tags.includes(filter));

  return (
    <div style={{ padding: "140px 40px 80px" }}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
        <div style={{ marginBottom: 48 }}>
          <p style={{
            fontFamily: "Share Tech Mono", fontSize: 10, letterSpacing: "0.4em",
            color: "var(--cyan)", marginBottom: 8,
          }}>
            ∷ PRODUCT CATALOGUE ∷
          </p>
          <h2 style={{
            fontFamily: "Orbitron", fontWeight: 900, fontSize: 36,
            color: "var(--bone)", letterSpacing: "-0.02em",
          }}>
            SOVEREIGN HARDWARE &amp; SOFTWARE
          </h2>
        </div>

        {/* Filters */}
        <div style={{ display: "flex", gap: 8, marginBottom: 40 }}>
          {filters.map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              style={{
                background: filter === f ? "var(--cyan)" : "transparent",
                border: "1px solid",
                borderColor: filter === f ? "var(--cyan)" : "var(--border)",
                color: filter === f ? "var(--obsidian)" : "var(--steel)",
                cursor: "none",
                fontFamily: "Barlow Condensed", fontWeight: 600,
                fontSize: 10, letterSpacing: "0.2em",
                padding: "6px 16px",
                transition: "all 0.2s",
              }}
            >
              {f.toUpperCase()}
            </button>
          ))}
        </div>

        {/* Grid */}
        <motion.div
          layout
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
            gap: 1,
          }}
        >
          <AnimatePresence>
            {shown.map(p => (
              <ProductCard key={p.id} product={p} onAddToCart={addToCart} prices={prices} />
            ))}
          </AnimatePresence>
        </motion.div>
      </motion.div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Checkout / Cart Page
// ─────────────────────────────────────────────────────────────────────────────

function CartPage({ cart, setCart, prices }) {
  const [selectedCrypto, setSelectedCrypto] = useState("BTC");
  const [step, setStep] = useState("cart"); // cart → checkout → invoice → done
  const [invoiceData, setInvoiceData] = useState(null);

  const total = cart.reduce((s, i) => s + i.price_usd * i.qty, 0);
  const cryptoRate = selectedCrypto === "BTC" ? prices.BTC
    : selectedCrypto === "XMR" ? prices.XMR
    : selectedCrypto === "XLM" ? prices.XLM : 1;
  const cryptoAmount = (total / cryptoRate).toFixed(
    selectedCrypto === "BTC" ? 6 : selectedCrypto === "XLM" ? 2 : 4
  );

  const generateInvoice = () => {
    const addr = selectedCrypto === "BTC"
      ? "bc1qfakeaethercommerceaddressxyz123abc"
      : selectedCrypto === "XMR"
      ? "47fakeMoneroAddress0000AetherCommerce999"
      : selectedCrypto === "XLM"
      ? "GXXXAETHERCOMMERCESTELLARADDRESS"
      : "0xFakeEthereumTetherAddress0000AetherCom";

    setInvoiceData({
      address: addr,
      amount: cryptoAmount,
      currency: selectedCrypto,
      expires: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
      ref: "AE" + Math.random().toString(36).slice(2, 8).toUpperCase(),
    });
    setStep("invoice");
  };

  if (cart.length === 0 && step === "cart") {
    return (
      <div style={{
        padding: "160px 40px",
        display: "flex", flexDirection: "column", alignItems: "center",
        justifyContent: "center", minHeight: "60vh",
      }}>
        <div style={{
          fontFamily: "Orbitron", fontSize: 48, color: "var(--border)",
          marginBottom: 24,
        }}>⬡</div>
        <p style={{ fontFamily: "Barlow Condensed", fontSize: 16, color: "var(--steel)", letterSpacing: "0.2em" }}>
          CART IS EMPTY
        </p>
      </div>
    );
  }

  return (
    <div style={{ padding: "140px 40px 80px", maxWidth: 900, margin: "0 auto" }}>
      {step === "cart" && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <h2 style={{
            fontFamily: "Orbitron", fontWeight: 900, fontSize: 28,
            color: "var(--bone)", marginBottom: 40,
          }}>
            PURCHASE MANIFEST
          </h2>

          {/* Cart items */}
          <div style={{ marginBottom: 40 }}>
            {cart.map(item => (
              <div key={item.id} style={{
                display: "flex", justifyContent: "space-between",
                alignItems: "center",
                padding: "20px 0",
                borderBottom: "1px solid var(--border)",
              }}>
                <div>
                  <div style={{ fontFamily: "Orbitron", fontSize: 13, color: "var(--bone)", marginBottom: 4 }}>
                    {item.name}
                  </div>
                  <div style={{ fontFamily: "Share Tech Mono", fontSize: 11, color: "var(--steel)" }}>
                    ${item.price_usd.toFixed(2)} × {item.qty}
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
                  <span style={{ fontFamily: "Orbitron", fontSize: 16, color: "var(--bone)" }}>
                    ${(item.price_usd * item.qty).toFixed(2)}
                  </span>
                  <button
                    onClick={() => setCart(c => c.filter(i => i.id !== item.id))}
                    style={{ background: "none", border: "none", color: "var(--steel)", cursor: "none", fontSize: 14 }}
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Totals */}
          <div style={{
            display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40,
            marginBottom: 40,
          }}>
            <div>
              <p style={{ fontFamily: "Barlow Condensed", fontSize: 10, letterSpacing: "0.3em", color: "var(--steel)", marginBottom: 16 }}>
                SELECT PAYMENT CURRENCY
              </p>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
                {CRYPTOS.map(c => (
                  <button
                    key={c.id}
                    onClick={() => setSelectedCrypto(c.id)}
                    style={{
                      padding: "12px 8px",
                      background: selectedCrypto === c.id ? `${c.color}20` : "transparent",
                      border: `1px solid ${selectedCrypto === c.id ? c.color : "var(--border)"}`,
                      cursor: "none", textAlign: "center",
                      transition: "all 0.2s",
                    }}
                  >
                    <div style={{ fontSize: 18, marginBottom: 4 }}>{c.symbol}</div>
                    <div style={{
                      fontFamily: "Share Tech Mono", fontSize: 9,
                      color: selectedCrypto === c.id ? c.color : "var(--steel)",
                    }}>{c.label}</div>
                  </button>
                ))}
              </div>
            </div>
            <div style={{
              borderLeft: "1px solid var(--border)", paddingLeft: 40,
              display: "flex", flexDirection: "column", justifyContent: "flex-end",
            }}>
              <div style={{ marginBottom: 8 }}>
                <span style={{ fontFamily: "Barlow Condensed", fontSize: 11, letterSpacing: "0.2em", color: "var(--steel)" }}>
                  TOTAL (USD)
                </span>
                <div style={{ fontFamily: "Orbitron", fontSize: 32, color: "var(--bone)" }}>
                  ${total.toFixed(2)}
                </div>
              </div>
              <div style={{ marginBottom: 32 }}>
                <span style={{ fontFamily: "Barlow Condensed", fontSize: 11, letterSpacing: "0.2em", color: "var(--steel)" }}>
                  TOTAL ({selectedCrypto})
                </span>
                <div style={{ fontFamily: "Share Tech Mono", fontSize: 20, color: "var(--cyan)" }}>
                  {cryptoAmount} {selectedCrypto}
                </div>
              </div>
              <motion.button
                whileHover={{ scale: 1.02, boxShadow: "var(--glow-cyan)" }}
                whileTap={{ scale: 0.98 }}
                onClick={generateInvoice}
                style={{
                  padding: "16px", background: "var(--cyan)",
                  color: "var(--obsidian)", border: "none", cursor: "none",
                  fontFamily: "Orbitron", fontWeight: 700,
                  fontSize: 12, letterSpacing: "0.3em",
                }}
              >
                GENERATE INVOICE →
              </motion.button>
            </div>
          </div>
        </motion.div>
      )}

      {step === "invoice" && invoiceData && (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
          <h2 style={{
            fontFamily: "Orbitron", fontWeight: 900, fontSize: 24,
            color: "var(--bone)", marginBottom: 8,
          }}>
            PAYMENT INVOICE
          </h2>
          <p style={{
            fontFamily: "Share Tech Mono", fontSize: 11, color: "var(--steel)", marginBottom: 40,
          }}>
            REF: {invoiceData.ref} · EXPIRES: {new Date(invoiceData.expires).toLocaleTimeString()}
          </p>

          <div style={{
            display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40,
            background: "rgba(0,245,255,0.03)", border: "1px solid var(--border)",
            padding: 40,
          }}>
            {/* QR placeholder */}
            <div style={{
              aspectRatio: "1", background: "white",
              display: "flex", alignItems: "center", justifyContent: "center",
              maxWidth: 240,
            }}>
              <div style={{
                fontFamily: "Share Tech Mono", fontSize: 9,
                color: "#333", textAlign: "center", padding: 20,
              }}>
                [QR CODE]<br/>{invoiceData.currency}<br/>{invoiceData.amount}
              </div>
            </div>

            <div>
              <div style={{ marginBottom: 24 }}>
                <p style={{ fontFamily: "Barlow Condensed", fontSize: 10, letterSpacing: "0.3em", color: "var(--steel)", marginBottom: 4 }}>
                  SEND EXACTLY
                </p>
                <p style={{ fontFamily: "Orbitron", fontWeight: 700, fontSize: 24, color: "var(--cyan)" }}>
                  {invoiceData.amount} {invoiceData.currency}
                </p>
              </div>
              <div style={{ marginBottom: 24 }}>
                <p style={{ fontFamily: "Barlow Condensed", fontSize: 10, letterSpacing: "0.3em", color: "var(--steel)", marginBottom: 4 }}>
                  TO ADDRESS
                </p>
                <p style={{
                  fontFamily: "Share Tech Mono", fontSize: 11,
                  color: "var(--bone)", wordBreak: "break-all",
                  background: "rgba(255,255,255,0.04)", padding: "12px 16px",
                  border: "1px solid var(--border)",
                }}>
                  {invoiceData.address}
                </p>
              </div>
              <div style={{
                padding: "12px 16px",
                background: "rgba(0,245,255,0.05)",
                border: "1px solid var(--cyan)",
                fontFamily: "Share Tech Mono", fontSize: 10,
                color: "var(--cyan)",
              }}>
                ⟳ AWAITING BLOCKCHAIN CONFIRMATION…
              </div>
              <button
                onClick={() => { setCart([]); setStep("done"); }}
                style={{
                  marginTop: 24, width: "100%",
                  padding: "12px", background: "transparent",
                  border: "1px solid var(--border)", color: "var(--steel)",
                  cursor: "none", fontFamily: "Share Tech Mono", fontSize: 10,
                  letterSpacing: "0.2em",
                }}
              >
                SIMULATE PAYMENT CONFIRMED
              </button>
            </div>
          </div>
        </motion.div>
      )}

      {step === "done" && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          style={{ textAlign: "center", padding: "80px 40px" }}
        >
          <div style={{
            fontFamily: "Orbitron", fontSize: 64, color: "var(--cyan)",
            marginBottom: 24, textShadow: "var(--glow-cyan)",
          }}>✓</div>
          <h2 style={{
            fontFamily: "Orbitron", fontWeight: 900, fontSize: 28,
            color: "var(--bone)", marginBottom: 16,
          }}>
            ORDER CONFIRMED
          </h2>
          <p style={{ fontFamily: "Share Tech Mono", fontSize: 12, color: "var(--steel)" }}>
            Transaction anchored to blockchain. Order processing initiated.
          </p>
        </motion.div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Mining Page
// ─────────────────────────────────────────────────────────────────────────────

function MiningPage({ powStats }) {
  const [mining, setMining] = useState(false);
  const [sessionKey] = useState("sess_" + Math.random().toString(36).slice(2, 10));
  const [localStats, setLocalStats] = useState({ hashes: 0, hr: 0, earned: 0 });
  const workerRef = useRef(null);

  // Simulate browser mining
  useEffect(() => {
    if (!mining) return;
    let count = 0;
    const id = setInterval(() => {
      count++;
      setLocalStats(s => ({
        hashes: s.hashes + Math.floor(Math.random() * 5000 + 1000),
        hr: Math.random() * 2 + 0.5,
        earned: s.earned + Math.random() * 0.001,
      }));
    }, 500);
    return () => clearInterval(id);
  }, [mining]);

  const uptime = powStats.hosting_uptime_pct;
  const mode   = uptime > 80 ? "PoW" : "Standard";

  return (
    <div style={{ padding: "140px 40px 80px", maxWidth: 1100, margin: "0 auto" }}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
        <p style={{ fontFamily: "Share Tech Mono", fontSize: 10, letterSpacing: "0.4em", color: "var(--cyan)", marginBottom: 8 }}>
          ∷ PROOF-OF-WORK NODE ∷
        </p>
        <h2 style={{ fontFamily: "Orbitron", fontWeight: 900, fontSize: 36, color: "var(--bone)", marginBottom: 48 }}>
          MINING TERMINAL
        </h2>

        {/* Network status grid */}
        <div style={{
          display: "grid", gridTemplateColumns: "repeat(3, 1fr)",
          gap: 1, marginBottom: 2, border: "1px solid var(--border)",
        }}>
          {[
            { label: "HOSTING MODE",   val: mode, color: mode === "PoW" ? "var(--cyan)" : "var(--gold)" },
            { label: "CHAIN HEIGHT",   val: powStats.chain_height.toString().padStart(6, "0"), color: "var(--bone)" },
            { label: "DIFFICULTY",     val: powStats.current_difficulty + " ZEROS", color: "var(--bone)" },
            { label: "ACTIVE MINERS",  val: powStats.active_sessions, color: "var(--cyan)" },
            { label: "NETWORK H/s",    val: `${powStats.network_hash_rate_mhs.toFixed(2)} MH/s`, color: "var(--bone)" },
            { label: "UPTIME",         val: `${powStats.hosting_uptime_pct.toFixed(1)}%`, color: "var(--cyan)" },
          ].map(s => (
            <div key={s.label} style={{
              padding: "24px 28px",
              background: "rgba(255,255,255,0.02)",
              borderRight: "1px solid var(--border)",
            }}>
              <div style={{ fontFamily: "Barlow Condensed", fontSize: 9, letterSpacing: "0.3em", color: "var(--steel)", marginBottom: 8 }}>
                {s.label}
              </div>
              <div style={{ fontFamily: "Share Tech Mono", fontSize: 22, color: s.color }}>
                {s.val}
              </div>
            </div>
          ))}
        </div>

        {/* Mining control */}
        <div style={{
          border: "1px solid var(--border)", marginBottom: 40,
          background: "rgba(0,245,255,0.01)",
        }}>
          <div style={{
            padding: "16px 28px",
            borderBottom: "1px solid var(--border)",
            display: "flex", justifyContent: "space-between", alignItems: "center",
          }}>
            <span style={{ fontFamily: "Share Tech Mono", fontSize: 11, color: "var(--steel)", letterSpacing: "0.2em" }}>
              SESSION: {sessionKey}
            </span>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setMining(m => !m)}
              style={{
                padding: "10px 28px",
                background: mining ? "rgba(255,68,68,0.15)" : "rgba(0,245,255,0.15)",
                border: `1px solid ${mining ? "#ff4444" : "var(--cyan)"}`,
                color: mining ? "#ff4444" : "var(--cyan)",
                cursor: "none",
                fontFamily: "Orbitron", fontWeight: 700, fontSize: 10, letterSpacing: "0.3em",
              }}
            >
              {mining ? "■ STOP MINING" : "▶ START MINING"}
            </motion.button>
          </div>

          <div style={{ padding: "28px", display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 40 }}>
            {[
              { label: "LOCAL HASH RATE", val: localStats.hr.toFixed(2), unit: "MH/s" },
              { label: "TOTAL HASHES",    val: localStats.hashes.toLocaleString(), unit: "" },
              { label: "TOKENS EARNED",   val: localStats.earned.toFixed(4), unit: "Æ" },
            ].map(s => (
              <div key={s.label}>
                <div style={{ fontFamily: "Barlow Condensed", fontSize: 9, letterSpacing: "0.3em", color: "var(--steel)", marginBottom: 8 }}>
                  {s.label}
                </div>
                <div style={{ fontFamily: "Orbitron", fontSize: 24, color: "var(--cyan)" }}>
                  {s.val} <span style={{ fontSize: 12, color: "var(--steel)" }}>{s.unit}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Hash visualiser */}
          {mining && (
            <div style={{
              padding: "0 28px 28px",
              fontFamily: "Share Tech Mono", fontSize: 10,
              color: "rgba(0,245,255,0.4)",
              lineHeight: 1.8, overflowX: "hidden",
            }}>
              <HashStream />
            </div>
          )}
        </div>

        {/* Info panel */}
        <div style={{
          padding: 32, border: "1px solid var(--border)",
          background: "rgba(200,148,10,0.03)",
        }}>
          <h3 style={{ fontFamily: "Orbitron", fontSize: 14, color: "var(--gold)", marginBottom: 16, letterSpacing: "0.2em" }}>
            HOW PoW HOSTING WORKS
          </h3>
          <p style={{ fontFamily: "Barlow", fontWeight: 300, fontSize: 13, color: "var(--steel)", lineHeight: 1.8, maxWidth: 700 }}>
            When ≥{3} active miners are contributing hash power, AetherCommerce switches to
            decentralised PoW hosting mode — validated uptime replaces traditional server costs.
            Miners earn <strong style={{ color: "var(--bone)" }}>AETHER tokens</strong> which can
            be spent at checkout or traded. Below the threshold, the platform falls back to
            standard server hosting automatically.
          </p>
        </div>
      </motion.div>
    </div>
  );
}

function HashStream() {
  const [lines, setLines] = useState([]);
  useEffect(() => {
    const id = setInterval(() => {
      const h = Array.from({ length: 64 }, () => Math.floor(Math.random() * 16).toString(16)).join("");
      const winning = h.startsWith("0000");
      setLines(l => [
        { hash: h, winning, t: Date.now() },
        ...l.slice(0, 8),
      ]);
    }, 200);
    return () => clearInterval(id);
  }, []);
  return (
    <div>
      {lines.map(l => (
        <div key={l.t} style={{ color: l.winning ? "var(--gold)" : undefined }}>
          {l.winning ? "★ " : "  "}{l.hash}
        </div>
      ))}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Network Stats Page
// ─────────────────────────────────────────────────────────────────────────────

function NetworkPage({ prices, powStats }) {
  return (
    <div style={{ padding: "140px 40px 80px" }}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
        <p style={{ fontFamily: "Share Tech Mono", fontSize: 10, letterSpacing: "0.4em", color: "var(--cyan)", marginBottom: 8 }}>
          ∷ LIVE NETWORK DATA ∷
        </p>
        <h2 style={{ fontFamily: "Orbitron", fontWeight: 900, fontSize: 36, color: "var(--bone)", marginBottom: 48 }}>
          CRYPTO NETWORK STATUS
        </h2>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 1 }}>
          {CRYPTOS.map(c => (
            <CryptoCard key={c.id} crypto={c} prices={prices} />
          ))}
        </div>

        <div style={{ marginTop: 48, border: "1px solid var(--border)", padding: 32 }}>
          <h3 style={{ fontFamily: "Orbitron", fontSize: 14, color: "var(--bone)", marginBottom: 24, letterSpacing: "0.2em" }}>
            ACCEPTED PAYMENT METHODS
          </h3>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 16 }}>
            {[
              { name: "Bitcoin On-Chain", detail: "1–3 confirmations req.", icon: "₿", color: "#f7931a" },
              { name: "Lightning Network", detail: "Instant settlement", icon: "⚡", color: "#8b5cf6" },
              { name: "Monero (XMR)", detail: "10 confirmations req.", icon: "ɱ", color: "#ff6600" },
              { name: "Stellar (XLM)", detail: "~5s finality", icon: "✦", color: "#00b4d8" },
              { name: "USDT ERC-20", detail: "Ethereum network", icon: "₮", color: "#26a17b" },
              { name: "USDT TRC-20", detail: "Tron network", icon: "₮", color: "#1cb97d" },
              { name: "AETHER Token", detail: "Native PoW currency", icon: "Æ", color: "#00f5ff" },
            ].map(m => (
              <div key={m.name} style={{
                padding: "16px 20px",
                background: `${m.color}10`,
                border: `1px solid ${m.color}30`,
                display: "flex", gap: 12, alignItems: "center",
              }}>
                <span style={{ fontSize: 24, width: 32, textAlign: "center" }}>{m.icon}</span>
                <div>
                  <div style={{ fontFamily: "Barlow Condensed", fontWeight: 600, fontSize: 13, color: m.color }}>
                    {m.name}
                  </div>
                  <div style={{ fontFamily: "Share Tech Mono", fontSize: 9, color: "var(--steel)" }}>
                    {m.detail}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </motion.div>
    </div>
  );
}

function CryptoCard({ crypto, prices }) {
  const priceMap = { BTC: prices.BTC, XMR: prices.XMR, XLM: prices.XLM, USDT: prices.USDT, AETHER: 0.01, BTC_LN: prices.BTC };
  const price = priceMap[crypto.id] ?? 0;
  return (
    <div style={{
      padding: "28px 32px",
      background: "rgba(255,255,255,0.02)",
      border: "1px solid var(--border)",
      borderTop: `2px solid ${crypto.color}`,
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 16 }}>
        <span style={{ fontSize: 32 }}>{crypto.symbol}</span>
        <span style={{
          fontFamily: "Share Tech Mono", fontSize: 9,
          background: `${crypto.color}20`, color: crypto.color,
          border: `1px solid ${crypto.color}40`, padding: "3px 8px",
        }}>
          ACTIVE
        </span>
      </div>
      <div style={{ fontFamily: "Orbitron", fontWeight: 700, fontSize: 16, color: "var(--bone)", marginBottom: 4 }}>
        {crypto.label}
      </div>
      <div style={{ fontFamily: "Share Tech Mono", fontSize: 20, color: crypto.color }}>
        {price > 0.01 ? `$${price.toFixed(2)}` : `$${price.toFixed(4)}`}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// About / Architecture Page
// ─────────────────────────────────────────────────────────────────────────────

function AboutPage() {
  const arch = [
    { layer: "FRONTEND", tech: "React 18 + Framer Motion", detail: "Anglo-futurist SPA · Three.js visuals · Real-time feeds" },
    { layer: "API LAYER", tech: "FastAPI + Pydantic v2", detail: "JWT auth · Async endpoints · OpenAPI docs" },
    { layer: "DATABASE", tech: "SQLAlchemy + SQLite/Postgres", detail: "Alembic migrations · Full audit trail" },
    { layer: "CRYPTO ADAPTERS", tech: "Bitcoin RPC · LND · Monero RPC · Horizon", detail: "Modular adapter pattern · Webhook + polling" },
    { layer: "PoW SYSTEM", tech: "SHA-256 · Python asyncio", detail: "Browser mining · Difficulty retarget · Token issuance" },
    { layer: "INFRASTRUCTURE", tech: "Docker · Nginx · Traefik", detail: "PoW hosting fallback · TLS termination" },
  ];
  return (
    <div style={{ padding: "140px 40px 80px", maxWidth: 900, margin: "0 auto" }}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
        <p style={{ fontFamily: "Share Tech Mono", fontSize: 10, letterSpacing: "0.4em", color: "var(--cyan)", marginBottom: 8 }}>
          ∷ SYSTEM ARCHITECTURE ∷
        </p>
        <h2 style={{ fontFamily: "Orbitron", fontWeight: 900, fontSize: 36, color: "var(--bone)", marginBottom: 16 }}>
          ABOUT AETHERCOMMERCE
        </h2>
        <p style={{ fontFamily: "Barlow", fontWeight: 300, fontSize: 16, color: "var(--steel)", lineHeight: 1.8, marginBottom: 48, maxWidth: 640 }}>
          A sovereign, multi-crypto e-commerce platform built for the decentralised economy.
          Accept any major cryptocurrency, optionally power your hosting through proof-of-work,
          and maintain full cryptographic proof of every transaction.
        </p>

        <div style={{ marginBottom: 60 }}>
          {arch.map((a, i) => (
            <motion.div
              key={a.layer}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.08 }}
              style={{
                display: "grid", gridTemplateColumns: "160px 1fr 1fr",
                gap: 24, padding: "20px 0",
                borderBottom: "1px solid var(--border)",
                alignItems: "center",
              }}
            >
              <span style={{ fontFamily: "Share Tech Mono", fontSize: 9, letterSpacing: "0.2em", color: "var(--cyan)" }}>
                {a.layer}
              </span>
              <span style={{ fontFamily: "Barlow Condensed", fontWeight: 600, fontSize: 14, color: "var(--bone)" }}>
                {a.tech}
              </span>
              <span style={{ fontFamily: "Barlow", fontSize: 12, color: "var(--steel)" }}>
                {a.detail}
              </span>
            </motion.div>
          ))}
        </div>

        <div style={{
          padding: "32px", background: "rgba(0,245,255,0.02)",
          border: "1px solid var(--border)",
        }}>
          <h3 style={{ fontFamily: "Orbitron", fontSize: 13, color: "var(--cyan)", marginBottom: 16, letterSpacing: "0.2em" }}>
            QUICK START
          </h3>
          <pre style={{
            fontFamily: "Share Tech Mono", fontSize: 11,
            color: "var(--bone)", lineHeight: 2,
            overflowX: "auto",
          }}>{`# Clone & start
git clone https://github.com/aethercommerce/platform
cd platform

# Backend
cd backend && pip install -r requirements.txt
uvicorn main:app --reload

# Frontend
cd frontend && npm install && npm run dev

# Docker (full stack)
docker-compose up -d

# API docs: http://localhost:8000/api/docs`}</pre>
        </div>
      </motion.div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Root App
// ─────────────────────────────────────────────────────────────────────────────

export default function App() {
  const [page, setPage] = useState("home");
  const [cart, setCart] = useState([]);
  const prices  = useLivePrices();
  const powStats = usePowStats();

  const pageComponents = {
    home:    <Hero setPage={setPage} powStats={powStats} />,
    store:   <StorePage cart={cart} setCart={setCart} prices={prices} />,
    cart:    <CartPage cart={cart} setCart={setCart} prices={prices} />,
    network: <NetworkPage prices={prices} powStats={powStats} />,
    mining:  <MiningPage powStats={powStats} />,
    about:   <AboutPage />,
  };

  return (
    <>
      <style>{FONTS}</style>
      <style>{`
        .cursor-dot {
          position: fixed; width: 6px; height: 6px;
          background: var(--cyan); border-radius: 50%;
          pointer-events: none; z-index: 9999;
          box-shadow: var(--glow-cyan);
        }
        .glitch { position: relative; }
        .glitch::before, .glitch::after {
          content: attr(data-text);
          position: absolute; top: 0; left: 0;
        }
        .glitch::before {
          animation: glitch1 3s infinite;
          color: var(--cyan); clip-path: polygon(0 0, 100% 0, 100% 35%, 0 35%);
        }
        .glitch::after {
          animation: glitch2 3s infinite;
          color: var(--gold); clip-path: polygon(0 65%, 100% 65%, 100% 100%, 0 100%);
        }
        @keyframes glitch1 {
          0%, 90%, 100% { transform: none; opacity: 0; }
          92% { transform: translateX(-3px); opacity: 0.8; }
          96% { transform: translateX(3px); opacity: 0.8; }
          98% { transform: none; opacity: 0; }
        }
        @keyframes glitch2 {
          0%, 88%, 100% { transform: none; opacity: 0; }
          90% { transform: translateX(3px); opacity: 0.8; }
          94% { transform: translateX(-3px); opacity: 0.8; }
          97% { transform: none; opacity: 0; }
        }
        button:hover { outline: none; }
        button:focus { outline: none; }
      `}</style>

      <Cursor />
      <ParticleField />
      <PriceTicker prices={prices} />
      <Nav page={page} setPage={setPage} cartCount={cart.reduce((s, i) => s + i.qty, 0)} />

      <main style={{ position: "relative", zIndex: 1 }}>
        <AnimatePresence mode="wait">
          <motion.div
            key={page}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.25 }}
          >
            {pageComponents[page] ?? pageComponents.home}
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Footer */}
      <footer style={{
        position: "relative", zIndex: 1,
        borderTop: "1px solid var(--border)",
        padding: "32px 40px",
        display: "flex", justifyContent: "space-between", alignItems: "center",
      }}>
        <span style={{ fontFamily: "Share Tech Mono", fontSize: 9, letterSpacing: "0.3em", color: "var(--steel)" }}>
          AETHERCOMMERCE v1.0 · SOVEREIGN COMMERCE PROTOCOL
        </span>
        <span style={{ fontFamily: "Share Tech Mono", fontSize: 9, letterSpacing: "0.2em", color: "var(--steel)" }}>
          BUILT ON BTC · XMR · XLM · USDT · PoW
        </span>
      </footer>
    </>
  );
}
