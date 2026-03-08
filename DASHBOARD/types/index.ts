export interface KolProfile {
  wallet: string
  display_name: string | null
  twitter_link: string | null
  twitter_handle: string | null
  twitter_id: string | null
  farmer_risk_score: number | null
  farmer_evidence: FarmerEvidence[] | null
  farmer_scanned_at: string | null
}

export interface FarmerEvidence {
  keyword: string
  points: number
  category: 'strong' | 'bot' | 'soft'
}

export interface KolInCluster {
  name: string
  wallet: string
  rank: number
  farmerRiskScore: number
  farmerRiskLevel: 'low' | 'medium' | 'high'
}

export interface HotToken {
  address: string
  symbol?: string
  clusterSize: number
  latestBuy: string
  activeSince: string
  kols: string[]
  kolDetails: KolInCluster[]
  avgRank: number
  totalPnl?: number
}

export interface LeaderboardEntry {
  scrape_time: string
  rank: number
  wallet: string
  display_name: string | null
  pnl_sol: number | null
  pnl_usd: number | null
  buys: number | null
  sells: number | null
}

export interface Trade {
  id: string
  created_at?: string
  timestamp: string | null
  wallet_address: string
  spl_direction: string | null
  dex: string | null
  out_token_symbol: string | null
  out_token_address: string | null
  out_amount: number | null
  out_token_image: string | null
  in_token_symbol: string | null
  in_token_address: string | null
  in_amount: number | null
  in_token_image: string | null
  sol_change: number | null
  signature: string | null
}
