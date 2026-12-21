# 🛡️ Blockchain Supply Chain Anti-Counterfeit API

A tamper-evident REST API that detects counterfeit products by anchoring supply chain events on the Ethereum blockchain. 

**Live Demo:** [https://blockchain-api-pgiv.onrender.com/docs](https://blockchain-api-pgiv.onrender.com/docs)  
**Sepolia Explorer:** [View Contract](https://sepolia.etherscan.io/address/0x77785347dC840c98ABcce3595e621e0FfEBc7F6c)

## 🚀 The Problem
In traditional supply chains, a hacker or rogue admin with database access can silently alter product records (e.g., changing expiry dates, batch numbers, or ownership). Standard databases cannot prove that data hasn't been modified after the fact.

## 💡 The Solution
This API uses a **Hybrid Architecture** to solve the "rogue admin" problem:
1. **MongoDB (Off-Chain):** Stores detailed product data, user profiles, and telemetry for fast, complex queries.
2. **Ethereum Sepolia (On-Chain):** Stores only the cryptographic SHA-256 hash of the product data. 

**The "Tamper-Evident" Guarantee:** If a hacker alters the MongoDB record, the API recomputes the hash and compares it to the immutable blockchain record. A mismatch instantly flags the product as **TAMPERED**.

## 🏗️ Architecture & Tech Stack

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| **API Framework** | FastAPI (Python 3.12) | High-performance async REST API with auto-generated Swagger docs |
| **Database** | MongoDB Atlas (Free Tier) | Off-chain data storage for complex queries and telemetry |
| **ODM** | Beanie + PyMongo Async | Type-safe, async-first database driver replacing deprecated Motor |
| **Blockchain** | Ethereum Sepolia Testnet | Immutable proof of authenticity and tamper detection |
| **Smart Contract** | Solidity 0.8.20 | On-chain hash registry for products and custody events |
| **Auth** | PyJWT + pwdlib (Argon2) | Secure authentication with timing-attack protection |
| **Hosting** | Render (Free Tier) | Cloud deployment with automatic HTTPS |

### 🔑 Key Engineering Decisions

*   **Async-First Design:** Used `AsyncWeb3` and `AsyncMongoClient` throughout the stack. Blockchain calls never block the FastAPI event loop, ensuring high concurrency even when waiting for Sepolia blocks (~12s).
*   **Idempotent Reconciliation:** A background reconciler (`reconcile_pending_products`) runs on every server startup. It checks all `PENDING` transactions against the blockchain and updates their status. This ensures no data is lost if the Render free-tier instance goes to sleep or restarts.
*   **Dynamic Gas Pricing:** Implemented EIP-1559 fee estimation instead of hardcoded gas prices. Sepolia base fees fluctuate; dynamic estimation prevents "Out of Gas" reverts while avoiding overpaying.
*   **Canonical Hashing:** Uses deterministic JSON serialization (`sort_keys=True`, fixed separators) to ensure the hash computed at creation time is byte-identical to the hash recomputed during verification, surviving MongoDB round-trips.

## 🕵️ Fraud Detection & Consumer Verification

The core value of this platform is the public `/verify/{product_id}` endpoint. It allows anyone (consumers, auditors, or third-party apps) to scan a product's QR code and instantly verify its authenticity without needing an account.

The API runs four heuristic checks against the blockchain and telemetry data to detect fraud:

1. **HASH_MISMATCH (Tamper Detection):** 
   The API recomputes the SHA-256 hash of the current MongoDB record and compares it to the immutable hash anchored on Ethereum. If a hacker or rogue admin altered the database (e.g., changed the expiry date), the hashes won't match, and the product is flagged as **TAMPERED**.
2. **PREMATURE_SCAN (Supply Chain Logic):** 
   Checks the custody history. If a consumer scans a product that is still marked as "Shipped" or "In Transit" (and hasn't reached the "Sold" stage), it flags it as suspicious.
3. **CLONED_QR (Mass Scanning):** 
   Analyzes scan telemetry. If a single QR code is scanned more than 5 times within an hour from multiple distinct IP addresses, it indicates the physical label has been photocopied and distributed.
4. **IMPOSSIBLE_GEO_JUMP (Telemetry Analysis):** 
   If the last two scans occurred in geographically distant locations within an impossible timeframe (e.g., 10 minutes), it flags the QR code as cloned.

## 🛠️ Local Development Setup

### Prerequisites
*   Python 3.12+
*   [uv](https://docs.astral.sh/uv/) (Fast Python package manager)
*   MongoDB Atlas Account (Free Tier M0)
*   Anvil (Local Ethereum node) OR Sepolia Testnet ETH

### Installation & Run

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/Chirantan-Dey/blockchain-api.git
    cd blockchain-api
    ```

2.  **Install dependencies:**
    ```bash
    uv sync
    ```

3.  **Configure Environment:**
    Create a `.env` file in the root directory:
    ```env
    # Database
    MONGO_URI=mongodb+srv://<user>:<pass>@cluster...
    DB_NAME=supply_chain
    
    # Auth
    JWT_SECRET=your_secret_key
    QR_HMAC_SECRET=your_hmac_key
    
    # Blockchain (For Local Testing with Anvil)
    RPC_URL=http://127.0.0.1:8545
    CHAIN_ID=31337
    CONTRACT_ADDRESS=0x...
    PRIVATE_KEY=0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
    ```

4.  **Start Local Chain (Anvil):**
    ```bash
    anvil --allow-origin "*"
    ```
    *Deploy the contract via Remix using the "External HTTP Provider" at `http://127.0.0.1:8545` and update `CONTRACT_ADDRESS` in `.env`.*

5.  **Run the Server:**
    ```bash
    uv run uvicorn blockchain.main:app --reload --port 8080
    ```
    *Open Swagger UI at `http://127.0.0.1:8080/docs`*

## 🧪 Testing
The project includes a comprehensive test suite using `pytest` and `httpx`. Tests cover auth flows, role-based access control, canonical hashing invariants, and tamper detection logic.

```bash
uv run pytest -v
```
## 📜 API Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Register a new user (Manufacturer, Distributor, or Retailer) |
| `POST` | `/auth/login` | Public | Authenticate and receive a JWT token |
| `GET` | `/auth/me` | Any User | Get current user profile |
| `GET` | `/users?q=&limit=` | Any User | List all users (for shipping recipient dropdown). Optional `q` filters by username substring (case-insensitive). Optional `limit` caps results (1–100) for type-ahead dropdowns. |
| `POST` | `/products` | Manufacturer | Create a product and anchor its hash on-chain |
| `GET` | `/products` | Any User | List products owned by the current user |
| `GET` | `/products/{id}` | Any User | Get product details and current blockchain status |
| `GET` | `/products/{id}/qr` | Owner | Generate and download a scannable PNG QR code |
| `GET` | `/products/{id}/integrity` | Any User | Off-chain self-check (compares DB hash vs recomputed hash) |
| `POST` | `/custody/transfer` | Owner | Transfer product ownership (records event on-chain) |
| `GET` | `/custody/{id}/history` | Any User | Get the full custody transfer history for a product |
| `GET` | `/verify/{id}` | **Public** | Consumer verification endpoint (runs fraud detection rules) |

## 📄 License

This project is open source and available under the [MIT License](https://choosealicense.com/licenses/mit/).

---
*Built with FastAPI, MongoDB, and Ethereum Sepolia.*