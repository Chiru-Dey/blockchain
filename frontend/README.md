# ChainTrace Frontend

Independent Next.js frontend for the existing FastAPI blockchain supply chain API.

## Requirements

- Node.js 20 or newer
- npm
- Running FastAPI backend

## Local setup

```bash
npm install
cp .env.example .env.local
npm run dev
```

Set `BACKEND_API_BASE_URL` to the FastAPI origin. The browser uses the same-origin
`/api/backend` proxy, avoiding backend CORS requirements and keeping the FastAPI
origin server-side.

## Commands

```bash
npm run dev
npm run lint
npm run typecheck
npm run build
npm start
```

## Vercel deployment

1. Import the repository in Vercel.
2. Set the project root directory to `blockchain/frontend`.
3. Add `BACKEND_API_BASE_URL` as a server-side environment variable.
4. Set `NEXT_PUBLIC_API_BASE_URL=/api/backend`.
5. Deploy.

The backend must allow the frontend server runtime to reach it. The browser never
receives the FastAPI origin or JWT.

## Backend limitations

The current FastAPI API does not expose product editing/deletion, profile editing,
password management, verification history, fraud-alert history, or dashboard
analytics. The frontend only presents supported API data and explicitly notes
where those capabilities are unavailable.
