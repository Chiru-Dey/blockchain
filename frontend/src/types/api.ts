export type UserRole = "manufacturer" | "distributor" | "retailer";

export type TxStatus = "pending" | "confirmed" | "failed";

export type CustodyAction = "MANUFACTURED" | "SHIPPED" | "RECEIVED";

export interface User {
  id: string;
  username: string;
  role: UserRole;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
}

export interface Product {
  id: string;
  product_id_hash: string;
  name: string;
  brand: string;
  attributes: Record<string, unknown>;
  owner_id: string;
  data_hash: string;
  tx_hash: string | null;
  tx_status: TxStatus;
  created_at: string;
}

export interface Integrity {
  product_id: string;
  stored_data_hash: string;
  recomputed_hash: string;
  matches: boolean;
}

export interface CustodyEvent {
  id: string;
  product_id: string;
  action: CustodyAction;
  actor_id: string;
  actor_role: string;
  location: string | null;
  notes: string | null;
  event_hash: string;
  tx_hash: string | null;
  tx_status: TxStatus;
  created_at: string;
}

export interface VerificationResult {
  status: "GENUINE" | "UNKNOWN" | "TAMPERED" | "SUSPICIOUS";
  product: {
    id: string;
    name: string;
    brand: string;
    attributes: Record<string, unknown>;
  };
  flags: string[];
  chain_verified: boolean;
  scan_count_last_hour: number;
}

export interface Health {
  status: "ok" | "degraded";
  database: boolean;
}
